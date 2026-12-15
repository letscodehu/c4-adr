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
- To change an earlier decision, write a new ADR that supersedes it (`Supersedes:`), and set the old one's status to `Superseded by`. Never delete or rewrite an accepted ADR.

The `adr-guard` CI check fails if the model changes without an ADR, or an ADR is added without a model change.

## Checks

- `validate`: the DSL must be valid (Structurizr CLI).
- `adr-guard`: model change ⇔ ADR in the same PR.
- `diagrams`: posts before/after previews of every changed view on the PR.
