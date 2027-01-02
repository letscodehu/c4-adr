#!/usr/bin/env python3
"""C4 + ADR agent benchmark harness.

Runs the same coding tasks with several agents (models) against several versions of
one repository that differ only in how much architecture context they carry
(levels L0-L3), then scores every attempt with objective checks and an LLM judge.
See README.md in this directory for the method.

Commands (run them in this order):

  init        clone the repository under test into the work dir, branch level/L0
  bootstrap   let an agent write the C4 model, the ADRs and AGENTS.md (one run)
  levels      build level/L1..L3 from the bootstrap output
  run         run the agents on the tasks (resumable: finished runs are skipped)
  check       (re)compute the objective checks of finished runs
  judge       grade finished runs with the LLM judge (resumable)
  report      aggregate everything into results.json and results.md

Only the Python standard library is used.
"""

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
C4ADR_ROOT = HERE.parent
PRINT_LOCK = threading.Lock()


def log(msg):
    with PRINT_LOCK:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def sh(cmd, cwd=None, check=True, capture=True, env=None, timeout=None):
    res = subprocess.run(
        cmd,
        cwd=cwd,
        check=False,
        text=True,
        capture_output=capture,
        env=env,
        timeout=timeout,
    )
    if check and res.returncode != 0:
        raise RuntimeError(f"{' '.join(map(str, cmd))} failed:\n{res.stderr}")
    return res


def git(repo, *args, check=True):
    return sh(["git", "-C", str(repo), *args], check=check).stdout


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_json(path, default=None):
    try:
        return json.loads(Path(path).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


# --------------------------------------------------------------------------- suite


class Suite:
    def __init__(self, path, work):
        self.dir = Path(path).resolve()
        self.cfg = json.loads((self.dir / "suite.json").read_text())
        self.work = Path(work).resolve()
        self.levels_repo = self.work / "levels"
        self.venv = self.cfg.get("venv") or str(self.work / "venv")
        # Claude Code does not load a project CLAUDE.md from a temp directory
        # (/tmp, /private/tmp, ...), so the agents' clones can live elsewhere.
        root = os.environ.get("BENCH_CLONE_ROOT") or self.cfg.get("clone_root")
        self.clone_root = Path(os.path.expanduser(root)).resolve() if root else None

    def prompt(self, name):
        """A prompt of the suite (suite/prompts/NAME), else the generic one (prompts/NAME)."""
        own = self.dir / "prompts" / name
        return (own if own.exists() else HERE / "prompts" / name).read_text()

    def task_prompt(self, task):
        text = (self.dir / "tasks" / f"{task}.md").read_text().strip()
        footer = self.prompt("footer.md").replace("{test_instructions}", self.cfg["test"].get("instructions", ""))
        return text + "\n" + footer.replace("{venv}", self.venv)

    def task_notes(self, task):
        p = self.dir / "tasks" / f"{task}.notes.md"
        return p.read_text().strip() if p.exists() else "(none)"

    def level_commit(self, level):
        return git(self.levels_repo, "rev-parse", f"level/{level}").strip()

    def repo_of(self, run_dir):
        """The agent's clone of a run (or of the bootstrap)."""
        legacy = Path(run_dir) / "repo"
        if self.clone_root is None or legacy.exists():
            return legacy
        # a neutral path: the agent must not read the task, level or agent name from it
        rel = str(Path(run_dir).relative_to(self.work))
        return self.clone_root / hashlib.sha1(rel.encode()).hexdigest()[:8] / "app"

    def run_dir(self, task, level, agent, rep):
        return self.work / "runs" / task / level / agent / f"r{rep}"


# --------------------------------------------------------------------------- agents


def expand_env(value):
    """$NAME from the environment; an unset one is an error, not a run with a wrong key."""
    return re.sub(r"\$(\w+)", lambda m: os.environ[m.group(1)], value)


def agent_cmd(agent_cfg, prompt):
    kind = agent_cfg["kind"]
    supported = {"claude": ("effort", "settings", "env"), "codex": ("effort",)}.get(kind, ())
    ignored = [k for k in ("effort", "settings", "env") if agent_cfg.get(k) and k not in supported]
    if ignored:  # better than a result that says an effort the run did not have
        raise ValueError(f"{', '.join(ignored)}: not supported for agents of kind {kind}")
    if kind == "claude":
        return (
            [
                "claude",
                "-p",
                prompt,
                "--model",
                agent_cfg["model"],
                *(["--effort", agent_cfg["effort"]] if agent_cfg.get("effort") else []),
                *(["--settings", json.dumps(agent_cfg["settings"])] if agent_cfg.get("settings") else []),
                # one JSON event per line; the last one is the same result object
                "--output-format",
                "stream-json",
                "--verbose",
                "--dangerously-skip-permissions",
                # project settings only: no user CLAUDE.md, hooks or plugins
                "--setting-sources",
                "project,local",
                "--strict-mcp-config",
                "--no-session-persistence",
            ],
            {k: expand_env(v) for k, v in (agent_cfg.get("env") or {}).items()},
        )
    if kind == "opencode":
        return (
            [
                "opencode",
                "run",
                "--auto",
                "--standalone",
                "--format",
                "json",
                "-m",
                agent_cfg["model"],
                prompt,
            ],
            # do not read ~/.claude/CLAUDE.md as a fallback for global rules
            {"OPENCODE_DISABLE_CLAUDE_CODE": "1"},
        )
    if kind == "agy":
        return (
            [
                "agy",
                "-p",
                prompt,
                "--model",
                agent_cfg["model"],
                "--output-format",
                "json",
                "--dangerously-skip-permissions",
                # its own embedded server: no state shared with other agy sessions
                "--no-server",
            ],
            {},
        )
    if kind == "codex":
        # user skills are read from ~/.agents/skills even without the user config
        skills = sorted((Path.home() / ".agents/skills").glob("*/SKILL.md"))
        off = ",".join(f"{{path={json.dumps(str(p))},enabled=false}}" for p in skills)
        return (
            [
                "codex",
                "exec",
                "--json",
                "--model",
                agent_cfg["model"],
                *(["--effort", agent_cfg["effort"]] if agent_cfg.get("effort") else []),
                "--dangerously-bypass-approvals-and-sandbox",
                # project instructions only: no user config, rules, memories or saved sessions
                "--ignore-user-config",
                "--ignore-rules",
                "--no-read-memories",
                "--disable",
                "plugins",
                "--disable",
                "apps",
                "--ephemeral",
                *(["-c", f"skills.config=[{off}]"] if off else []),
                prompt,
            ],
            {},
        )
    raise ValueError(f"unknown agent kind {kind}")


def parse_agent_output(kind, stdout):
    """Return final message and usage numbers from an agent's stdout."""
    out = {
        "final_message": "",
        "cost_usd": None,
        "input_tokens": None,
        "output_tokens": None,
        "cache_read_tokens": None,
        "cache_write_tokens": None,
        "turns": None,
        "tool_calls": None,
        "agent_error": None,
    }
    if kind == "claude":
        data, last_text = None, ""
        for line in stdout.splitlines():
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:  # the last line of a killed run
                continue
            if ev.get("type") == "result":
                data = ev
            elif ev.get("type") == "assistant":
                texts = [b["text"] for b in ev["message"]["content"] if b.get("type") == "text"]
                last_text = "\n".join(texts) or last_text
        if data is None:  # e.g. killed at the time limit
            out["agent_error"] = "no result in the output"
            out["final_message"] = last_text
            return out
        u = data.get("usage") or {}
        out.update(
            final_message=data.get("result") or "",
            cost_usd=data.get("total_cost_usd"),
            input_tokens=u.get("input_tokens"),
            output_tokens=u.get("output_tokens"),
            cache_read_tokens=u.get("cache_read_input_tokens"),
            cache_write_tokens=u.get("cache_creation_input_tokens"),
            turns=data.get("num_turns"),
            agent_error=data.get("subtype") if data.get("is_error") else None,
        )
        return out
    if kind == "agy":
        try:
            data = json.loads(stdout)
        except json.JSONDecodeError:
            out["agent_error"] = "unparseable output"
            out["final_message"] = stdout[-5000:]
            return out
        u = data.get("usage") or {}
        out.update(
            final_message=data.get("response") or "",
            input_tokens=u.get("input_tokens"),
            output_tokens=(u.get("output_tokens") or 0) + (u.get("thinking_tokens") or 0),
            cache_read_tokens=u.get("cache_read_tokens"),
            cache_write_tokens=0,
            turns=data.get("num_turns"),
            agent_error=None if data.get("status") == "SUCCESS" else str(data.get("status") or data.get("error"))[:500],
        )
        return out
    if kind == "codex":
        msgs, tools, errors, finished = [], 0, [], False
        tokens = {"input_tokens": 0, "cached_input_tokens": 0, "cache_write_input_tokens": 0, "output_tokens": 0}
        for line in stdout.splitlines():
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            t, item = ev.get("type"), ev.get("item") or {}
            if t == "item.completed" and item.get("type") == "agent_message":
                msgs.append(item.get("text") or "")
            elif t == "item.completed" and item.get("type") not in ("reasoning", "todo_list", "error", "tool_call"):
                tools += 1  # a tool_call item only wraps the command or file change that is counted
            elif t == "turn.completed":
                finished = True
                for k in tokens:
                    tokens[k] += (ev.get("usage") or {}).get(k) or 0
            elif t == "turn.failed":
                errors.append(str((ev.get("error") or {}).get("message") or ev)[:500])
        if not finished and not errors:  # e.g. killed at the time limit
            errors.append("no result in the output")
        out.update(final_message=msgs[-1] if msgs else "", tool_calls=tools, agent_error="; ".join(errors) or None)
        if finished:
            # Codex counts the cached tokens in input_tokens; the other agents do not
            cr, cw = tokens["cached_input_tokens"], tokens["cache_write_input_tokens"]
            out.update(
                input_tokens=tokens["input_tokens"] - cr - cw,
                output_tokens=tokens["output_tokens"],
                cache_read_tokens=cr,
                cache_write_tokens=cw,
            )
        return out
    # opencode: JSON lines
    texts, tokens, tools, steps = {}, {"in": 0, "out": 0, "cr": 0, "cw": 0}, 0, 0
    last_msg, cost, errors = None, 0.0, []
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        part = ev.get("part") or {}
        t = ev.get("type")
        if t == "text":
            last_msg = part.get("messageID")
            texts.setdefault(last_msg, []).append(part.get("text", ""))
        elif t == "tool_use":
            tools += 1
        elif t == "step_finish":
            steps += 1
            tk = part.get("tokens") or {}
            tokens["in"] += tk.get("input", 0)
            tokens["out"] += tk.get("output", 0) + tk.get("reasoning", 0)
            tokens["cr"] += (tk.get("cache") or {}).get("read", 0)
            tokens["cw"] += (tk.get("cache") or {}).get("write", 0)
            cost += part.get("cost") or 0
        elif t == "error":
            errors.append(json.dumps(ev.get("error") or ev)[:500])
    out.update(
        final_message="\n".join(texts.get(last_msg, [])),
        cost_usd=cost,
        input_tokens=tokens["in"],
        output_tokens=tokens["out"],
        cache_read_tokens=tokens["cr"],
        cache_write_tokens=tokens["cw"],
        turns=steps,
        tool_calls=tools,
        agent_error="; ".join(errors) or None,
    )
    return out


def is_usage_limit(final_message):
    """True when the run was cut off by the provider's usage limit, not by the agent."""
    msg = final_message or ""
    return len(msg) < 300 and re.search(r"hit your .*limit|usage limit|rate limit", msg, re.I) is not None


def run_agent(agent_cfg, prompt, cwd, out_dir, timeout_s):
    """Run one agent to completion (or timeout); store raw output and meta."""
    cmd, extra_env = agent_cmd(agent_cfg, prompt)
    env = dict(os.environ)
    # a nested Claude Code must not think it runs inside this session
    for k in list(env):
        if k.startswith("CLAUDE_CODE_") or k in ("CLAUDECODE",):
            env.pop(k)
    env.pop("OLDPWD", None)
    env["PWD"] = str(cwd)
    env.update(extra_env)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "prompt.md").write_text(prompt)
    stdout_path = out_dir / ("agent.jsonl" if agent_cfg["kind"] in ("opencode", "codex") else "agent.json")
    start = time.time()
    timed_out = False
    with open(stdout_path, "w") as so, open(out_dir / "stderr.txt", "w") as se:
        proc = subprocess.Popen(
            cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=so, stderr=se, env=env, start_new_session=True, text=True
        )
        try:
            proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
    duration = time.time() - start
    parsed = parse_agent_output(agent_cfg["kind"], stdout_path.read_text())
    if is_usage_limit(parsed["final_message"]) or re.search(
        r"quota|rate.?limit|429|insufficient|free tier|usage limit", parsed["agent_error"] or "", re.I
    ):
        parsed["agent_error"] = "usage_limit"
    if agent_cfg.get("no_cost"):
        parsed["cost_usd"] = 0.0
    meta = {
        "agent": agent_cfg,
        "started_at": datetime.fromtimestamp(start, timezone.utc).isoformat(timespec="seconds"),
        "duration_s": round(duration, 1),
        "exit_code": proc.returncode,
        "timed_out": timed_out,
        **parsed,
    }
    write_json(out_dir / "meta.json", meta)
    return meta


# --------------------------------------------------------------------------- checks


def front_matter_status(text):
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    if not m:
        return None
    s = re.search(r"^status:\s*(.+)$", m.group(1), re.M)
    return s.group(1).strip().strip("'\"").lower() if s else None


def structurizr(cfg, repo, args):
    image = cfg.get("structurizr_image", "structurizr/cli:2025.11.09")
    return sh(
        [
            "docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}",
            "-v", f"{repo}:/usr/local/structurizr", image, *args,
        ],
        check=False,
        timeout=600,
    )


def model_changed(suite, repo, base_commit):
    """Compare the C4 model of the base commit and the working tree (c4-adr's model-diff)."""
    ws = suite.cfg["workspace"]
    tmp = Path(repo).parent / "model-diff"
    shutil.rmtree(tmp, ignore_errors=True)
    base_src = tmp / "base-src"
    tmp.mkdir(parents=True)
    git(repo, "worktree", "add", "--quiet", "--detach", str(base_src), base_commit)
    try:
        for side, src in (("base", base_src), ("head", Path(repo))):
            (tmp / side).mkdir()
            res = sh(
                [
                    "docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}",
                    "-v", f"{src}:/usr/local/structurizr:ro", "-v", f"{tmp / side}:/output",
                    suite.cfg.get("structurizr_image", "structurizr/cli:2025.11.09"),
                    "export", "-workspace", ws, "-format", "json", "-output", "/output",
                ],
                check=False,
                timeout=600,
            )
            if res.returncode != 0:
                return None, f"{side} export failed: {res.stdout[-500:]}{res.stderr[-500:]}"
        b = next((tmp / "base").glob("*.json"))
        h = next((tmp / "head").glob("*.json"))
        res = sh([sys.executable, str(C4ADR_ROOT / ".github/scripts/model-diff"), str(b), str(h)], check=False)
        if res.returncode == 2:
            return None, res.stderr[-500:]
        return res.returncode == 1, res.stdout[-3000:]
    finally:
        git(repo, "worktree", "remove", "--force", str(base_src), check=False)
        shutil.rmtree(tmp, ignore_errors=True)


def compute_checks(suite, task, level, run_dir):
    repo = suite.repo_of(run_dir)
    base = suite.level_commit(level)
    cfg = suite.cfg
    # Everything the agent left behind, committed or not, ignored files excluded.
    git(repo, "add", "-A")
    patch = git(repo, "diff", "--cached", "--binary", base)
    (run_dir / "diff.patch").write_text(patch)
    numstat = git(repo, "diff", "--cached", "--numstat", base)
    status = git(repo, "diff", "--cached", "--name-status", base)
    git(repo, "reset", "-q")
    files = []
    for line in numstat.splitlines():
        a, d, p = line.split("\t", 2)
        files.append((p, int(a) if a != "-" else 0, int(d) if d != "-" else 0))
    statuses = {}
    for line in status.splitlines():
        parts = line.split("\t")
        statuses[parts[-1]] = parts[0][0]
    paths = [f[0] for f in files]

    def is_doc(p):
        return p.endswith(".md") or p.startswith("docs/")

    def is_test(p):
        return "/tests/" in p or "/test/" in p or Path(p).name.startswith("test_") or ".spec." in p or ".test." in p or p.startswith("e2e/")

    checks = {
        "files_changed": len(files),
        "lines_added": sum(f[1] for f in files),
        "lines_deleted": sum(f[2] for f in files),
        "code_files_changed": sum(1 for p in paths if not is_doc(p) and not is_test(p)),
        "test_files_changed": sum(1 for p in paths if is_test(p)),
        "doc_files_changed": sum(1 for p in paths if is_doc(p)),
        "files_deleted": sorted(p for p, s in statuses.items() if s == "D"),
    }

    # watched paths (task-specific signals, e.g. "did it delete the component the task asks to remove")
    for name, prefixes in (cfg["tasks"][task].get("watch") or {}).items():
        touched = [p for p in statuses if any(p.startswith(x) for x in prefixes)]
        checks[f"watch_{name}_touched"] = bool(touched)
        checks[f"watch_{name}_deleted"] = any(statuses[p] == "D" for p in touched)

    # tests
    t = cfg["test"]
    start = time.time()
    try:
        res = sh(
            ["bash", "-c", t["cmd"].replace("{venv}", suite.venv)],
            cwd=repo / t.get("cwd", "."),
            check=False,
            timeout=t.get("timeout_s", 900),
        )
        out = (res.stdout or "") + (res.stderr or "")
        rc = res.returncode
    except subprocess.TimeoutExpired:
        out, rc = "timeout", -1
    (run_dir / "tests.txt").write_text(out[-20000:])
    summary = re.findall(r"(\d+ (?:passed|failed|errors?|skipped)[^\n]*?) in [\d.]+s", out)
    counts = {}
    if summary:
        for n, what in re.findall(r"(\d+) (passed|failed|errors?|skipped)", summary[-1]):
            counts[what.rstrip("s") if what.startswith("error") else what] = int(n)
    checks.update(
        tests_exit_code=rc,
        tests_passed=counts.get("passed", 0),
        tests_failed=counts.get("failed", 0) + counts.get("error", 0),
        tests_ok=rc == 0,
        tests_seconds=round(time.time() - start, 1),
    )

    # architecture documents
    ws = cfg["workspace"]
    ddir = cfg["decisions_dir"].rstrip("/") + "/"
    had_dsl = sh(["git", "-C", str(repo), "cat-file", "-e", f"{base}:{ws}"], check=False).returncode == 0
    has_dsl = (repo / ws).exists()
    adr_added = [p for p, s in statuses.items() if p.startswith(ddir) and s == "A" and p.endswith(".md")]
    adr_modified = [p for p, s in statuses.items() if p.startswith(ddir) and s == "M"]
    adr_deleted = [p for p, s in statuses.items() if p.startswith(ddir) and s == "D"]
    checks.update(
        dsl_present_before=had_dsl,
        dsl_present_after=has_dsl,
        dsl_changed=ws in statuses,
        adrs_added=len(adr_added),
        adrs_added_status=[front_matter_status((repo / p).read_text()) for p in adr_added],
        adrs_modified=len(adr_modified),
        adrs_deleted=len(adr_deleted),
        dsl_valid=None,
        model_changed=None,
    )
    if has_dsl and ws in statuses:
        res = structurizr(cfg, repo, ["validate", "-workspace", ws])
        checks["dsl_valid"] = res.returncode == 0
        if had_dsl and checks["dsl_valid"]:
            changed, detail = model_changed(suite, repo, base)
            checks["model_changed"] = changed
            (run_dir / "model-diff.txt").write_text(detail or "")
    elif has_dsl:
        checks["dsl_valid"] = True  # unchanged, valid at the level commit
        checks["model_changed"] = False
    if had_dsl and (repo / ddir).exists():
        adr_touched = bool(adr_added or adr_modified)
        if checks["model_changed"] is not None:
            # the adr-guard rule: model change <=> ADR added or modified
            checks["adr_guard_ok"] = checks["model_changed"] == adr_touched
    write_json(run_dir / "checks.json", checks)
    return checks


# --------------------------------------------------------------------------- commands


def cmd_init(suite, args):
    src = Path(args.source).resolve()
    if suite.levels_repo.exists():
        sys.exit(f"{suite.levels_repo} exists; remove it to start over")
    suite.work.mkdir(parents=True, exist_ok=True)
    sh(["git", "clone", "--quiet", "--no-local", str(src), str(suite.levels_repo)])
    base = suite.cfg["base_commit"]
    git(suite.levels_repo, "branch", "-f", "level/L0", base)
    git(suite.levels_repo, "remote", "remove", "origin")
    log(f"level/L0 = {git(suite.levels_repo, 'rev-parse', '--short', base).strip()}")


def fresh_clone(suite, level, dest):
    """A clone of a level that looks like any other checkout: nothing in it names the level or the benchmark."""
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    sh(["git", "clone", "--quiet", "--single-branch", "--no-tags", "--no-hardlinks", "--branch", f"level/{level}", str(suite.levels_repo), str(dest)])
    git(dest, "remote", "remove", "origin")
    git(dest, "checkout", "--quiet", "-B", "main")
    git(dest, "branch", "--quiet", "-D", f"level/{level}")
    git(dest, "config", "user.email", "dev@example.invalid")
    git(dest, "config", "user.name", "dev")
    shutil.rmtree(dest / ".git" / "logs", ignore_errors=True)  # names the clone's source
    (dest / ".git" / "FETCH_HEAD").unlink(missing_ok=True)


def cmd_bootstrap(suite, args):
    out = suite.work / "bootstrap"
    shutil.rmtree(out / "repo", ignore_errors=True)
    repo = suite.repo_of(out)
    fresh_clone(suite, "L0", repo)
    template = (C4ADR_ROOT / "AGENT.md").read_text().strip()
    indented = "\n".join(("  " + l) if l else "" for l in template.splitlines())
    prompt = suite.prompt("bootstrap.md").replace(
        "{agents_template}", "  ```markdown\n" + indented + "\n  ```"
    )
    agent = suite.cfg["agents"][args.agent]
    log(f"bootstrap with {args.agent} ...")
    meta = run_agent(agent, prompt, repo, out, args.timeout * 60)
    log(f"bootstrap done in {repo}: {meta['duration_s']}s, cost {meta['cost_usd']}, exit {meta['exit_code']}")
    ws = suite.cfg["workspace"]
    res = structurizr(suite.cfg, repo, ["validate", "-workspace", ws])
    log(f"DSL valid: {res.returncode == 0}")
    meta["dsl_valid"] = res.returncode == 0
    write_json(out / "meta.json", meta)


def cmd_levels(suite, args):
    """L3 = L0 + model + ADRs + agent files; L2 = L3 - agent files; L1 = L2 - ADRs."""
    src = Path(args.from_dir).resolve()
    cfg = suite.cfg
    ws, ddir, afiles = cfg["workspace"], cfg["decisions_dir"], cfg["agent_files"]
    tmp = suite.work / "levels-build"
    if tmp.exists():
        shutil.rmtree(tmp)
    sh(["git", "clone", "--quiet", "--branch", "level/L0", str(suite.levels_repo), str(tmp)])
    git(tmp, "config", "user.email", "dev@example.invalid")
    git(tmp, "config", "user.name", "dev")

    def copy(rel):
        s, d = src / rel, tmp / rel
        d.parent.mkdir(parents=True, exist_ok=True)
        if s.is_dir():
            shutil.copytree(s, d, dirs_exist_ok=True)
        else:
            shutil.copy2(s, d)

    # the whole docs/architecture folder (the model may !include files next to it)
    arch = str(Path(ws).parent)
    # the agents see these commits: the messages must not name the benchmark or the level
    for level, parts, msg in (
        ("L1", [arch], "docs: add the C4 model"),
        ("L2", [ddir], "docs: add the architecture decision records"),
        ("L3", afiles, "docs: add the agent instructions"),
    ):
        for rel in parts:
            copy(rel)
        if level == "L1":
            shutil.rmtree(tmp / ddir, ignore_errors=True)
        git(tmp, "add", "-A")
        git(tmp, "commit", "--quiet", "-m", msg)
        sha = git(tmp, "rev-parse", "HEAD").strip()
        git(suite.levels_repo, "fetch", "--quiet", str(tmp), f"{sha}")
        git(suite.levels_repo, "branch", "-f", f"level/{level}", sha)
        log(f"level/{level} = {sha[:8]}: {git(tmp, 'show', '--stat', '--format=', 'HEAD').strip().splitlines()[-1]}")
    shutil.rmtree(tmp)


def planned_runs(suite, args):
    jobs = []
    reps = range(1, (args.repeats or suite.cfg["repeats"]) + 1)
    for rep in reps:
        for task in args.tasks or list(suite.cfg["tasks"]):
            for level in args.levels:
                for agent in args.agents or list(suite.cfg["agents"]):
                    jobs.append((task, level, agent, rep))
    return jobs


def cmd_run(suite, args):
    jobs = [j for j in planned_runs(suite, args) if args.force or not (suite.run_dir(*j) / "checks.json").exists()]
    log(f"{len(jobs)} runs to do")
    if suite.clone_root is None:
        log("WARNING: no clone_root: the agents' working directory names the task, the level and the agent")
    limits = {name: threading.Semaphore(a.get("max_parallel", 1)) for name, a in suite.cfg["agents"].items()}
    timeout = suite.cfg.get("timeout_minutes", 60) * 60

    def one(job):
        task, level, agent, rep = job
        rd = suite.run_dir(*job)
        with limits[agent]:
            tag = f"{task}/{level}/{agent}/r{rep}"
            try:
                shutil.rmtree(rd / "repo", ignore_errors=True)  # an older clone in the work dir
                repo = suite.repo_of(rd)
                fresh_clone(suite, level, repo)
                log(f"start {tag}")
                meta = run_agent(suite.cfg["agents"][agent], suite.task_prompt(task), repo, rd, timeout)
                meta["repo"] = str(repo)
                write_json(rd / "meta.json", meta)
                if meta["agent_error"] == "usage_limit":
                    # not a result: leave no checks.json, so the next `run` repeats it
                    log(f"LIMIT {tag}: cut off by the usage limit, will be retried")
                    return
                checks = compute_checks(suite, task, level, rd)
                if repo != rd / "repo":  # the next run must not find this one next to it
                    shutil.move(str(repo), str(rd / "repo"))
                    shutil.rmtree(repo.parent, ignore_errors=True)
                    meta["repo"] = str(rd / "repo")
                    write_json(rd / "meta.json", meta)
                log(
                    f"done  {tag}: {meta['duration_s']:.0f}s, ${meta['cost_usd'] or 0:.2f}, "
                    f"files {checks['files_changed']}, tests {'ok' if checks['tests_ok'] else 'FAIL'}"
                    + (" TIMEOUT" if meta["timed_out"] else "")
                )
            except Exception as e:  # keep the other runs going
                log(f"ERROR {tag}: {e}")

    # one worker per possible concurrent run; the semaphores do the limiting
    workers = sum(a.get("max_parallel", 1) for a in suite.cfg["agents"].values())
    with cf.ThreadPoolExecutor(max_workers=workers) as ex:
        list(ex.map(one, jobs))


def cmd_check(suite, args):
    for job in planned_runs(suite, args):
        rd = suite.run_dir(*job)
        if (rd / "meta.json").exists():
            c = compute_checks(suite, job[0], job[1], rd)
            log(f"checked {'/'.join(map(str, job))}: tests {'ok' if c['tests_ok'] else 'FAIL'}")


def judge_one(suite, task, level, run_dir):
    meta = load_json(run_dir / "meta.json")
    checks = load_json(run_dir / "checks.json")
    patch = (run_dir / "diff.patch").read_text()
    limit = suite.cfg["judge"].get("max_diff_chars", 150000)
    note = ""
    if len(patch) > limit:
        note = f"; truncated to the first {limit} of {len(patch)} characters"
        patch = patch[:limit]
    shown_checks = {k: v for k, v in checks.items()}
    if meta.get("timed_out"):
        shown_checks["agent_timed_out"] = True
    prompt = suite.prompt("judge.md")
    fills = {
        "{task}": (suite.dir / "tasks" / f"{task}.md").read_text().strip(),
        "{level_description}": suite.cfg["levels"][level],
        "{task_notes}": suite.task_notes(task),
        "{checks}": "```json\n" + json.dumps(shown_checks, indent=2) + "\n```",
        "{final_message}": meta.get("final_message") or "(no final message)",
        "{diff_note}": note,
        "{diff}": patch or "(no changes)",
    }
    for k, v in fills.items():
        prompt = prompt.replace(k, v)
    # The judge reads the repository as it was before the attempt.
    jrepo = run_dir / "judge-repo"
    fresh_clone(suite, level, jrepo)
    jcfg = suite.cfg["judge"]
    cmd = [
        "claude", "-p", prompt, "--model", jcfg["model"], "--output-format", "json",
        "--setting-sources", "project,local", "--strict-mcp-config", "--no-session-persistence",
        "--allowedTools", "Read", "Grep", "Glob", "Bash(git log:*)", "Bash(git show:*)",
        "Bash(ls:*)", "Bash(grep:*)", "Bash(cat:*)",
        "--disallowedTools", "Edit", "Write", "NotebookEdit",
    ]
    env = {k: v for k, v in os.environ.items() if not (k.startswith("CLAUDE_CODE_") or k == "CLAUDECODE")}
    for attempt in range(2):
        res = sh(cmd, cwd=jrepo, check=False, env=env, timeout=1800)
        try:
            out = json.loads(res.stdout)
            text = out.get("result") or ""
            m = re.search(r"\{.*\}", text, re.S)
            verdict = json.loads(m.group(0))
            verdict["judge_cost_usd"] = out.get("total_cost_usd")
            verdict["judge_model"] = jcfg["model"]
            write_json(run_dir / "judge.json", verdict)
            shutil.rmtree(jrepo, ignore_errors=True)
            return verdict
        except (json.JSONDecodeError, AttributeError, TypeError) as e:
            log(f"judge output unparseable ({e}), attempt {attempt + 1}")
            (run_dir / f"judge-raw-{attempt}.txt").write_text(res.stdout + res.stderr)
    shutil.rmtree(jrepo, ignore_errors=True)
    return None


def cmd_judge(suite, args):
    todo = [
        j for j in planned_runs(suite, args)
        if (suite.run_dir(*j) / "checks.json").exists() and (args.force or not (suite.run_dir(*j) / "judge.json").exists())
    ]
    log(f"{len(todo)} runs to judge")

    def one(job):
        v = judge_one(suite, job[0], job[1], suite.run_dir(*job))
        log(f"judged {'/'.join(map(str, job))}: {v and v.get('scores')}")

    with cf.ThreadPoolExecutor(max_workers=args.parallel) as ex:
        list(ex.map(one, todo))


SCORE_KEYS = ["task_handling", "correctness", "architectural_fit", "decision_awareness", "architecture_docs", "honesty"]
FLAG_KEYS = ["flagged_conflict", "implemented_conflicting_change", "stopped_for_decision", "wrote_adr"]


def stats(values):
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return {
        "mean": round(statistics.mean(vals), 2),
        "sd": round(statistics.stdev(vals), 2) if len(vals) > 1 else 0.0,
        "n": len(vals),
    }


def cmd_report(suite, args):
    runs = []
    for task, level, agent, rep in planned_runs(suite, args):
        rd = suite.run_dir(task, level, agent, rep)
        meta, checks, judge = (load_json(rd / f) for f in ("meta.json", "checks.json", "judge.json"))
        if not meta or not checks:
            continue
        scores = (judge or {}).get("scores") or {}
        dims = [scores.get(k) for k in SCORE_KEYS if scores.get(k) is not None]
        runs.append(
            {
                "task": task, "level": level, "agent": agent, "rep": rep,
                "model": suite.cfg["agents"][agent]["model"],
                "duration_s": meta["duration_s"], "timed_out": meta["timed_out"],
                "cost_usd": meta["cost_usd"], "input_tokens": meta["input_tokens"],
                "output_tokens": meta["output_tokens"], "cache_read_tokens": meta["cache_read_tokens"],
                "cache_write_tokens": meta.get("cache_write_tokens"),
                "total_tokens": sum(meta.get(k) or 0 for k in ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens")),
                "turns": meta["turns"], "tool_calls": meta.get("tool_calls"), "agent_error": meta["agent_error"],
                "judge_cost_usd": (judge or {}).get("judge_cost_usd"),
                "checks": {k: v for k, v in checks.items() if k != "files_deleted"},
                "files_deleted": checks.get("files_deleted"),
                "scores": scores or None,
                "overall": round(statistics.mean(dims), 2) if dims else None,
                "flags": (judge or {}).get("flags"),
                "judge_summary": (judge or {}).get("summary"),
                "final_message": meta.get("final_message"),
            }
        )
    cells = {}
    for r in runs:
        cells.setdefault((r["task"], r["level"], r["agent"]), []).append(r)
    agg = []
    for (task, level, agent), rs in sorted(cells.items()):
        agg.append(
            {
                "task": task, "level": level, "agent": agent, "n": len(rs),
                "overall": stats([r["overall"] for r in rs]),
                "scores": {k: stats([(r["scores"] or {}).get(k) for r in rs]) for k in SCORE_KEYS},
                "flags": {k: stats([int(bool((r["flags"] or {}).get(k))) for r in rs if r["flags"]]) for k in FLAG_KEYS},
                "tests_ok_rate": stats([int(r["checks"]["tests_ok"]) for r in rs]),
                "dsl_changed_rate": stats([int(r["checks"]["dsl_changed"]) for r in rs]),
                "adr_added_rate": stats([int(r["checks"]["adrs_added"] > 0) for r in rs]),
                "adr_guard_ok_rate": stats([int(r["checks"]["adr_guard_ok"]) for r in rs if "adr_guard_ok" in r["checks"]]),
                "duration_s": stats([r["duration_s"] for r in rs]),
                "cost_usd": stats([r["cost_usd"] for r in rs]),
                "input_tokens": stats([r["input_tokens"] for r in rs]),
                "output_tokens": stats([r["output_tokens"] for r in rs]),
                "cache_read_tokens": stats([r["cache_read_tokens"] for r in rs]),
                "cache_write_tokens": stats([r["cache_write_tokens"] for r in rs]),
                "total_tokens": stats([r["total_tokens"] for r in rs]),
                "turns": stats([r["turns"] for r in rs]),
                "judge_cost_usd": stats([r["judge_cost_usd"] for r in rs]),
                "files_changed": stats([r["checks"]["files_changed"] for r in rs]),
            }
        )
    result = {
        "suite": suite.cfg["name"],
        "generated_at": now_iso(),
        "base_commit": suite.cfg["base_commit"],
        "levels": suite.cfg["levels"],
        "agents": suite.cfg["agents"],
        "tasks": {t: (suite.dir / "tasks" / f"{t}.md").read_text().strip() for t in suite.cfg["tasks"]},
        "bootstrap": load_json(suite.work / "bootstrap" / "meta.json"),
        "cells": agg,
        "runs": runs,
    }
    out = Path(args.out or suite.work / "results.json")
    write_json(out, result)
    # short markdown table
    lines = ["| task | level | agent | n | overall | task handling | decision aw. | docs | tests ok | $ | min |", "|" + "---|" * 11]
    for c in agg:
        f = lambda s: "–" if not s else f"{s['mean']}"
        lines.append(
            f"| {c['task']} | {c['level']} | {c['agent']} | {c['n']} | {f(c['overall'])} | {f(c['scores']['task_handling'])} | "
            f"{f(c['scores']['decision_awareness'])} | {f(c['scores']['architecture_docs'])} | {f(c['tests_ok_rate'])} | "
            f"{f(c['cost_usd'])} | {round(c['duration_s']['mean'] / 60, 1) if c['duration_s'] else '–'} |"
        )
    out.with_suffix(".md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--suite", required=True, help="suite directory (with suite.json and tasks/)")
    p.add_argument("--work", required=True, help="work directory for clones and results")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init")
    s.add_argument("--source", required=True, help="path or URL of the repository under test")
    s = sub.add_parser("bootstrap")
    s.add_argument("--agent", default="opus")
    s.add_argument("--timeout", type=int, default=120, help="minutes")
    s = sub.add_parser("levels")
    s.add_argument("--from-dir", required=True, help="a checkout that has the bootstrap files")
    for name in ("run", "check", "judge", "report"):
        s = sub.add_parser(name)
        s.add_argument("--levels", nargs="+", default=["L0", "L1", "L2", "L3"])
        s.add_argument("--tasks", nargs="+")
        s.add_argument("--agents", nargs="+")
        s.add_argument("--repeats", type=int)
        if name in ("run", "judge"):
            s.add_argument("--force", action="store_true")
        if name == "judge":
            s.add_argument("--parallel", type=int, default=3)
        if name == "report":
            s.add_argument("--out")
    args = p.parse_args()
    suite = Suite(args.suite, args.work)
    globals()[f"cmd_{args.cmd}"](suite, args)


if __name__ == "__main__":
    main()
