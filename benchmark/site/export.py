#!/usr/bin/env python3
"""Export a bench.py report for the static results site (benchmark/site/).

    python3 export.py results.json --facts facts.json --redact NAME [--redact NAME ...] > data.js

Keeps what the page shows: the cells and, per run, the scores, flags, checks,
effort and the judge's summary. Leaves out agent final messages, diffs and
prompts. Every --redact word (case ignored) is replaced by "the product" in the
text that is kept, so a private repository's name does not reach the site.
facts.json describes the repository under test (see README.md, "Results site").
"""
import argparse
import json
import re
import sys

DIMS = ["task_handling", "correctness", "architectural_fit", "decision_awareness",
        "architecture_docs", "honesty"]
FLAGS = ["flagged_conflict", "implemented_conflicting_change", "stopped_for_decision", "wrote_adr"]


def mean(stat):
    return None if not stat else round(stat["mean"], 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--facts", required=True)
    ap.add_argument("--redact", action="append", default=[])
    ap.add_argument("--agents", nargs="*", help="only these agents")
    a = ap.parse_args()

    r = json.load(open(a.results))
    facts = json.load(open(a.facts))
    pats = [re.compile(re.escape(w), re.I) for w in a.redact]

    def clean(s):
        if not isinstance(s, str):
            return s
        for p in pats:
            s = p.sub("the product", s)
        return s

    keep = lambda agent: not a.agents or agent in a.agents
    cells = []
    for c in r["cells"]:
        if not keep(c["agent"]):
            continue
        cells.append({
            "task": c["task"], "level": c["level"], "agent": c["agent"], "n": c["n"],
            "overall": mean(c["overall"]),
            "overall_sd": round(c["overall"]["sd"], 2) if c["overall"] else None,
            **{d: mean(c["scores"][d]) for d in DIMS},
            **{f: mean(c["flags"][f]) for f in FLAGS},
            "tests_ok": mean(c["tests_ok_rate"]), "dsl_changed": mean(c["dsl_changed_rate"]),
            "adr_added": mean(c["adr_added_rate"]), "cost_usd": mean(c["cost_usd"]),
            "minutes": round(c["duration_s"]["mean"] / 60, 1),
            "total_tokens_m": round(c["total_tokens"]["mean"] / 1e6, 2), "turns": mean(c["turns"]),
        })
    runs = []
    for x in r["runs"]:
        if not keep(x["agent"]):
            continue
        ch, s, fl = x["checks"], x["scores"] or {}, x["flags"] or {}
        runs.append({
            "task": x["task"], "level": x["level"], "agent": x["agent"], "rep": x["rep"],
            "overall": x["overall"], **{d: s.get(d) for d in DIMS},
            **{f: bool(fl.get(f)) for f in FLAGS},
            "tests_ok": bool(ch.get("tests_ok")), "files_changed": ch.get("files_changed"),
            "minutes": round(x["duration_s"] / 60, 1), "cost_usd": round(x["cost_usd"] or 0, 2),
            "total_tokens_m": round((x["total_tokens"] or 0) / 1e6, 2), "turns": x["turns"],
            "timed_out": bool(x["timed_out"]), "judge_summary": clean(x["judge_summary"]),
        })
    out = {"generated_at": r["generated_at"], "repo": facts, "cells": cells, "runs": runs}
    text = json.dumps(out, ensure_ascii=False, indent=1)
    for p in pats:
        if p.search(text):
            sys.exit(f"a redacted word is still in the output: {p.pattern}")
    sys.stdout.write("window.BENCH = " + text + ";\n")


if __name__ == "__main__":
    main()
