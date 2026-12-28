# AGENTS.md

Instructions for AI coding agents working in this repository.

## Architecture

- **C4 model:** `docs/architecture/workspace.dsl` (Structurizr DSL). It is the single source of truth for the system's structure. Diagrams are generated from it; never add diagram images to the repo.
- **Decisions:** `docs/architecture/decisions/` (MADR format, `NNNN-kebab-title.md`). Each ADR explains why the architecture looks the way it does, and lists the C4 views it changed.

## Before you plan a change

1. Find the containers and components you will touch in `workspace.dsl`.
2. Read the `Accepted` ADRs that mention them.
3. If your plan conflicts with an `Accepted` ADR, stop and say so before writing code. Do not work around a decision silently.

## When a change touches the architecture

A model change means an added, removed or changed element or relationship in the model part of `workspace.dsl` (names, descriptions, technologies, tags, properties). Changes to `views` and styles do not count.

- Write a new ADR first, with status `Proposed`. Use only options and arguments you can back up; mark missing information with `[QUESTION]`.
- In its Decision Outcome, list the model change per C4 view under "This changes the C4 model as follows".
- Then change `workspace.dsl`, in the same pull request.
- To change an earlier decision, write a new `Proposed` ADR that lists it in `supersedes`, and leave the old ADR as it is. Never delete or rewrite an accepted ADR.
- Never accept a decision yourself. A human accepts it in a separate pull request, which sets the new ADR to `accepted` and the old one to `superseded`.

The `adr-guard` CI check fails if the model changes without an ADR, or an ADR is added without a model change. `adr-status-guard` fails if a new ADR arrives with any status other than `proposed`, or an accepted ADR loses its status without an accepted successor.

## Checks

- `validate`: the DSL must be valid (Structurizr CLI).
- `adr-guard`: model change ⇔ ADR in the same PR (a status-only ADR change needs no model change).
- `adr-status-guard`: a PR may propose a decision, but not accept its own.
- `diagrams`: posts before/after previews of every changed view on the PR.
