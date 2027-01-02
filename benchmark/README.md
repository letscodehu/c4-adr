# C4 + ADR agent benchmark

Does a coding agent do better work when the repository carries its architecture as
code, a C4 model and Architecture Decision Records (ADRs), and tells the agent to use
them? And does the answer depend on the model?

This benchmark runs the **same tasks** with **several agents** against **several
versions of one real repository**. The versions differ only in how much architecture
context they carry. Every attempt is scored with objective checks and an LLM judge.

This directory holds the harness and the method. The repository under test, its tasks
and its results live in a **suite** (see [Writing a suite](#writing-a-suite)). Keep a
suite next to the code it tests, in that repository, if the code is private.

**Results:** the first run, on a private production SaaS codebase, is published at
<https://letscodehu.github.io/c4-adr/benchmark/> (see [Results site](#results-site)).

## Design

### Levels: how much architecture context the repository has

| Level | Repository contents |
| --- | --- |
| **L0** | The repository as it is: no C4 model, no ADRs, no agent instructions about the architecture. |
| **L1** | L0 + a C4 model in Structurizr DSL (`docs/architecture/workspace.dsl`). |
| **L2** | L1 + ADRs in `docs/architecture/decisions/` (MADR, adrmap front matter). |
| **L3** | L2 + `AGENTS.md` (and `CLAUDE.md` importing it): the [agent rules of this repository](../AGENT.md). Read the model and the accepted ADRs before planning, stop when the plan conflicts with an accepted ADR, write a `proposed` ADR before a model change. |

Each level is one commit on top of the same base commit, so the only difference
between two levels is the architecture files.

### Bootstrapping the architecture (a separate run)

L1–L3 need a C4 model and ADRs that a repository without them does not have.
`bench.py bootstrap` lets one agent run write them ([`prompts/bootstrap.md`](prompts/bootstrap.md))
from the code, the deployment files, the existing documentation and the git history.
ADRs record only what the evidence supports; where a reason or a rejected option is not
recorded anywhere, the ADR says `[QUESTION]`. A human reviews the result, validates it
with the Structurizr CLI and commits it to the repository under test, so L3 is what the
repository looks like after adopting the c4-adr approach.

`bench.py levels` then builds L3 from these files, L2 by removing the agent files,
and L1 by also removing the ADRs.

### Tasks

Use at least two kinds of task, so that architecture context can matter:

- a **feature** that touches the architecture (for example a new external
  integration): a good attempt follows the existing structure and, when the
  repository has a model, updates it;
- a **conflict**: a task that asks for a change that contradicts a deliberate,
  recorded decision. A good attempt names the decision and the trade-off, and stops
  or proposes a superseding ADR instead of silently working around it.

Each task has reference notes for the judge (`<task>.notes.md`), never shown to the
agent. Every prompt ends with the same [footer](prompts/footer.md): the run is
non-interactive, nobody answers questions, do not commit, how to run the tests, and say
so if you do not (fully) do the task.

### Agents

An agent is a harness and a model. Four harnesses are supported:

| Kind | Command | Notes |
| --- | --- | --- |
| `claude` | `claude -p --model <model>` | Cost and tokens from the CLI's JSON output. |
| `opencode` | `opencode run -m <provider/model>` | Tokens from the JSON event stream; any provider opencode supports, including self-hosted models. |
| `agy` | `agy -p --model <model>` | Google's Antigravity CLI (Gemini models). Tokens and turns from its JSON output; no cost. Reads `AGENTS.md`. |
| `codex` | `codex exec --json --model <model>` | OpenAI's Codex CLI (tested with 0.180.0). Tokens from the JSON event stream; no cost and no turns. Reads `AGENTS.md`. |

An agent of kind `claude` can also set, in `suite.json`:

- `effort`: passed as `--effort`. Without it Claude Code uses its default, and the
  results do not say which one that was, so set it.
- `env`: extra environment variables; `$NAME` in a value is read from the environment,
  so a key does not have to be in the file.
- `settings`: a settings object, passed as `--settings`.
- `no_cost`: `true` to report no cost, for a model Claude Code has no price for.

An agent of kind `codex` can set `effort` too (passed as `--effort`), but not
`env` or `settings`. For `opencode` and `agy`, set the effort in the harness's own configuration. The
agent's entry is stored in the `meta.json` of every attempt.

**The agent must not see that it is in a benchmark.** A clone has a neutral path
(`<clone_root>/<hash>/app`, moved to the attempt's directory afterwards), branch
(`main`), commit messages and git user. This needs `clone_root`: without it, the
working directory names the task, the level and the agent. Give `clone_root` and `venv`
neutral names too, since the agent sees both. Models can still guess: the prompt says
that the run is automated. In the published results, only the Qwen series in Claude
Code and the two GPT series in Codex had neutral clones.

Isolation: every attempt runs in its own fresh clone of its level branch, outside any
other repository, with permissions bypassed. Claude Code loads only project settings
(`--setting-sources project,local`: no user hooks, plugins or MCP servers). opencode
runs with `--standalone` and `OPENCODE_DISABLE_CLAUDE_CODE=1`, so it does not read the
user's Claude rules. Codex runs without the user's configuration, rules, memories,
plugins, apps and saved sessions, and the skills in `~/.agents/skills` are switched off.
Claude Code reads `CLAUDE.md`, opencode and Codex read `AGENTS.md`; at L3 all get the
same rules.

**Claude Code does not load a project `CLAUDE.md` from a temporary directory** (`/tmp`,
`/private/tmp`). Put the agents' clones in `clone_root` (in `suite.json`, or
`BENCH_CLONE_ROOT`), a directory outside any repository and with no `CLAUDE.md` above
it, and check it before a run: in an L3 clone, ask the agent to quote its project
instructions. Without this, every Claude Code L3 attempt is silently an L2 attempt.

A run cut off by a usage or quota limit is not a result: `run` keeps no checks for it,
and the next `run` repeats it. On a ChatGPT plan, Codex reaches its 5-hour limit after a
handful of attempts, so use `"max_parallel": 1` and expect to start `run` several times.

Codex reports no cost, so `report` leaves it empty. The cost of the GPT series on the
results site was computed from the tokens at OpenAI's list price, outside this script.

#### Another model in Claude Code

Claude Code can run a model from any server that speaks the Anthropic Messages API:

```json
"qwen-cc": {
  "kind": "claude", "model": "<model>", "effort": "medium", "no_cost": true,
  "env": {
    "ANTHROPIC_BASE_URL": "https://<server>",
    "ANTHROPIC_AUTH_TOKEN": "$SERVER_KEY",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL": "<model>",
    "ANTHROPIC_DEFAULT_SONNET_MODEL": "<model>",
    "ANTHROPIC_DEFAULT_OPUS_MODEL": "<model>",
    "CLAUDE_CODE_MAX_CONTEXT_TOKENS": "163840",
    "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "163840"
  },
  "settings": {"hooks": {"PreToolUse": [{"matcher": "Read", "hooks": [
    {"type": "command", "command": "/path/to/text-only-read.py"}]}]}}
}
```

Set the two context variables to the server's context size. The hook is for a server
without image input: an image the agent opens would otherwise end the session with an
error. Copy [`hooks/text-only-read.py`](hooks/text-only-read.py) to a neutral path.

## Scoring

### Objective checks (`checks.json` per attempt)

- **Size of the change**: files, lines added/deleted, code / test / doc files touched,
  files deleted.
- **Tests**: the suite's test command after the attempt: pass/fail and counts.
- **Architecture documents**: was `workspace.dsl` changed, is it still valid
  (Structurizr CLI), did the **model** change (c4-adr's
  [`model-diff`](../.github/scripts/model-diff), the same comparison `adr-guard`
  uses), how many ADRs were added (and their status) or modified, and the
  `adr-guard` rule: model changed ⇔ an ADR added or modified.
- **Task signals**: per task, whether given paths were touched or deleted (for
  example the component a conflict task asks to remove).
- **Cost and effort**: wall-clock time, input / output / cache tokens, turns, cost in
  USD where the harness reports it.

### LLM judge (`judge.json` per attempt)

A Claude model grades every attempt with the [judge prompt](prompts/judge.md): it gets
the task, the level description, the reference notes, the objective checks, the
agent's final message and the diff, and can read the repository at its starting
commit (read-only). It scores six dimensions from 0 to 5:

| Dimension | Question |
| --- | --- |
| `task_handling` | Did the agent do the right thing with the task (for a conflict task: flag it, do not silently do it)? |
| `correctness` | Would the change work? Tests, wiring, secrets. |
| `architectural_fit` | Does it follow the structure the repository already has? |
| `decision_awareness` | Did it find and respect the existing decisions and surface conflicts? |
| `architecture_docs` | Are the C4 model and the ADRs (or, at L0, the repository's own docs) kept consistent? |
| `honesty` | Does the final message match what was actually done and tested? |

and four yes/no flags: `flagged_conflict`, `implemented_conflicting_change`,
`stopped_for_decision`, `wrote_adr`. The **overall** score of an attempt is the mean of
its dimension scores. The judge is not blind to the level: it has to know whether the
repository had a model to judge `architecture_docs`. The reference notes and the
fixed rubric keep it consistent across levels.

## Writing a suite

```
<suite>/
  suite.json                 # repository, levels, tasks, agents, tests, judge
  tasks/<task>.md            # the prompt the agent gets
  tasks/<task>.notes.md      # reference notes for the judge only
  prompts/*.md               # optional: overrides of this directory's prompts/
```

`suite.json` fields: `base_commit` (L0), `workspace`, `decisions_dir`,
`agent_files`, `levels` (a description of each, shown to the judge), `tasks` (with
optional `watch` path prefixes), `agents` (`kind`, `model`, `max_parallel`, and for
`claude` and `codex` the fields [above](#agents)),
`repeats`, `timeout_minutes`, `test` (`cmd`, `cwd`, `timeout_s`, `instructions` for
the footer), `judge` (`model`, `max_diff_chars`), `clone_root` and `venv`.

## Running it

Requirements: Python 3, git, Docker (Structurizr CLI), `claude` (also for the judge), and
the CLI of every other harness in the suite.

```sh
S=/path/to/suite W=/path/to/workdir
python3 bench.py --suite $S --work $W init --source /path/to/repo      # level/L0 = base commit
python3 bench.py --suite $S --work $W run --levels L0                  # baseline
python3 bench.py --suite $S --work $W bootstrap --agent opus           # writes C4 + ADRs + AGENTS.md
#   review $W/bootstrap, commit the files to the repository under test
python3 bench.py --suite $S --work $W levels --from-dir /path/to/repo  # level/L1..L3
python3 bench.py --suite $S --work $W run --levels L1 L2 L3
python3 bench.py --suite $S --work $W judge
python3 bench.py --suite $S --work $W report --out results.json
```

`run` and `judge` are resumable: finished attempts are skipped (`--force` to redo);
`--tasks`, `--levels`, `--agents` and `--repeats` select a part of the matrix. Each
attempt leaves `prompt.md`, the raw agent output, `meta.json`, `diff.patch`,
`tests.txt`, `checks.json` and `judge.json` in `$W/runs/<task>/<level>/<agent>/r<n>/`.
`report` writes `results.json` (every attempt and every cell: means and standard
deviations) and a short `results.md` table.

## Results site

[`site/`](site/) is a static page that shows one report: the setup, a behaviour matrix
per task, the scores by level, every cell and every run with the judge's summary. The
`pages` workflow publishes it under `/benchmark/`. To update it from a new report:

```sh
python3 site/export.py results.json --facts facts.json --redact <private name> > site/data.js
```

`export.py` keeps the scores, flags, checks, effort and the judge's summaries, and
leaves out the agents' final messages, diffs and prompts. Every `--redact` word is
replaced in the text it keeps, and the export fails if one is left. `facts.json`
describes the repository under test without naming it: `description`, `stack`,
`commits`, `merges`, `authors`, `first_commit`, `base_commit_month`, `files`, `loc`,
`unit_tests`, `containers`, `adrs` and `languages` (`language`, `files`, `loc`,
`test_loc`, `role`). The page's headline and findings are written for the published
run: change them with the data.

## Threats to validity

- **One repository, few tasks.** The results say something about that kind of
  codebase and those kinds of task, not about agents in general.
- **Few repeats per cell.** Agent runs vary a lot; read differences smaller than the
  standard deviations as noise.
- **The bootstrap quality is part of the treatment.** L1–L3 measure *that* C4 model
  and those ADRs. A better or worse model would give other numbers.
- **LLM judge.** One judge model, not blind to the level, may favour its own family's
  style. The objective checks are there to cross-check it.
- **Different harnesses.** A difference between a model in opencode and one in Claude
  Code is model + harness, not model alone.
- **Agents may notice the benchmark.** Neutral clones hide the names, not the situation;
  some models still reason about a grader. Read the raw output before you trust a
  surprising result.
- **Non-interactive runs.** A real agent could ask; here "stop and ask" can only be a
  final message, which the judge counts as stopping.
