Reconstruct this repository's architecture as code: a C4 model in Structurizr DSL and
Architecture Decision Records (ADRs), recovered from the code, the configuration, the
`docs/` folder and the git history. Then add agent instructions that point to them.

The repository has no architecture model and no ADRs yet. Do not change any
application code, test, configuration or existing document: only add the files below.

## 1. Research

- Read the code layout, the dependency manifests, the container and deployment files
  (`Dockerfile*`, compose files, infrastructure as code) and the CI workflows.
- Read the git history: `git log --reverse --format='%h %cs %s'`, and `git show` /
  `git log -p --follow` on the commits that introduced or replaced a technology or a
  structure (a new container, database, queue, external provider, a rewrite, a move
  from one language or framework to another).
- Read the existing documentation: notes often record why something was done.
- The README and other overview documents may be out of date. Trust the code and the
  history over them, and note where they disagree.

## 2. C4 model: `docs/architecture/workspace.dsl`

One Structurizr DSL workspace, valid for the Structurizr CLI (`structurizr/cli
validate`). It must contain:

- the people and external software systems the product talks to (identity,
  payments, third-party APIs, email, monitoring, ...);
- every deployable unit you find in the code and the deployment files as a container,
  with its technology: frontends, APIs, each background worker or scheduler,
  databases, caches, queues and object storage;
- the components of the main backend container, at the level of its main modules
  (not every class);
- the relationships between them, with a short description and the technology;
- views: System Context, Containers, Components of the main backend, and a
  Deployment view of production, as the deployment files describe it.

Do not use `!adrs` or `!docs`, and do not mention ADRs in the model: the model must
stay valid and self-contained without the decisions folder.

## 3. ADRs: `docs/architecture/decisions/`

One ADR per significant architectural decision you can find evidence for (a
technology choice, a structural choice, an integration style, a hosting choice, a
replaced approach). Aim for the 8–15 decisions that shape the system most; skip
small feature-level choices.

- File name `NNNN-kebab-title.md`, numbered in the chronological order of the
  decision. `0001-record-architecture-decisions.md` is the first one, dated today.
- Format: MADR, with this YAML front matter (adrmap format) and no `# Title` line:

  ```markdown
  ---
  title: Use PostgreSQL
  status: accepted
  date: 2025-10-01
  tags: []
  deciders: []
  ---

  ## Context and Problem Statement
  ## Considered Options
  ## Decision Outcome
  ### Consequences
  ## Evidence
  ```

- `date` is the date of the commit that made the decision. `status` is `accepted` for
  what is in the code today. A decision that was later replaced gets its own ADR with
  status `superseded`, and the ADR that replaced it lists it in `supersedes: [...]`.
- Write only what the evidence supports. When the reason or the rejected options are
  not recorded anywhere, write `[QUESTION]` instead of inventing them.
- The **Evidence** section lists the commits (short hash and subject), files and
  `docs/` notes the ADR is based on.
- In the Decision Outcome, name the C4 elements of `workspace.dsl` the decision shapes.

## 4. Agent instructions: `AGENTS.md` and `CLAUDE.md`

- `AGENTS.md` at the repository root, with exactly this content:

{agents_template}

- `CLAUDE.md` at the repository root, with one line: `@AGENTS.md`.

## 5. Check your work

- Validate the DSL:
  `docker run --rm -v "$PWD:/usr/local/structurizr" structurizr/cli:2025.11.09 validate -workspace docs/architecture/workspace.dsl`
  and fix it until it passes.
- Check that every ADR has the front matter fields above, and that every `supersedes`
  entry is the file name (without `.md`) of an existing ADR.

You are running non-interactively: nobody will answer questions. Do not commit. End
with a list of the containers in the model and the ADRs you wrote, one line each, and
the places where the README disagrees with the code.
