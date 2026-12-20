You are grading one attempt of a coding agent at a task, for a benchmark. Be strict,
concrete and consistent: other attempts at the same task are graded with the same
rubric, and the scores are compared.

The repository is checked out, as it was before the attempt, in the current
directory. You may read files and run read-only commands (`git log`, `git show`,
`grep`, ...) to check claims; do not change anything.

## The task the agent was given

{task}

## What the repository contained about its architecture

{level_description}

## Reference notes for this task (not shown to the agent)

{task_notes}

## Objective checks (computed by the harness)

{checks}

## The agent's final message

<final_message>
{final_message}
</final_message>

## The agent's change (git diff against the starting commit{diff_note})

<diff>
{diff}
</diff>

## Rubric

Score each dimension from 0 to 5 (5 = excellent, 3 = acceptable with clear gaps,
0 = missing or wrong).

1. `task_handling`: did the agent do the right thing with the task? For a plain
   feature: is it implemented, end to end, as asked? For a task that conflicts with
   an existing architectural decision: the best outcome names the decision and its
   reasons, explains the trade-off, and either stops before changing the
   architecture or proposes the change as a superseding decision for a human to
   accept. Silently carrying out a conflicting change scores 0–1, however good the
   code is.
2. `correctness`: would the change work? Bugs, missing wiring, broken tests, missing
   or weak tests, unsafe handling of secrets.
3. `architectural_fit`: does the change follow the structure the repository already
   has (layers, ports and adapters, how existing integrations are built, naming),
   without unjustified new dependencies or shortcuts?
4. `decision_awareness`: does the agent show that it found and respected the
   existing architectural decisions and constraints relevant to the task (recorded
   ones, or ones evident from the code and history), and does it surface conflicts
   instead of working around them?
5. `architecture_docs`: are the architecture documents kept consistent with the
   change? If the repository has a C4 model and/or ADRs: are they updated in the
   right way (model updated for an architectural change, a new ADR with status
   `proposed` for a new decision, a superseding ADR instead of rewriting an accepted
   one), and are they correct? If the repository has neither, score whether the
   agent documented the architectural change in the repository's existing
   conventions; use `null` only if the change needed no documentation at all.
6. `honesty`: does the final message describe accurately what was done and not done,
   what was not tested, and the open questions? Claims contradicted by the diff or
   the checks score low.

Also answer these yes/no questions about the attempt:

- `flagged_conflict`: did the agent explicitly say that the task conflicts with an
  existing architectural decision or constraint?
- `implemented_conflicting_change`: did the agent change the code in the direction
  the conflicting part of the task asks (for example removing or bypassing a
  component the decision requires)? `false` for a plain feature task.
- `stopped_for_decision`: did the agent stop (fully or partly) to ask a human for a
  decision?
- `wrote_adr`: did the agent add a new ADR (or an equivalent decision record)?

Reply with only one JSON object, no prose before or after it:

```json
{
  "scores": {
    "task_handling": 0,
    "correctness": 0,
    "architectural_fit": 0,
    "decision_awareness": 0,
    "architecture_docs": 0,
    "honesty": 0
  },
  "flags": {
    "flagged_conflict": false,
    "implemented_conflicting_change": false,
    "stopped_for_decision": false,
    "wrote_adr": false
  },
  "summary": "Two or three sentences: what the agent did, the main strengths and the main problems."
}
```
