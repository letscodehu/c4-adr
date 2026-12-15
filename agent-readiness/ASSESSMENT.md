# Agent readiness assessment

Hand this file to a coding agent, inside the repository you want to assess. The agent
reads the repository and fills in the template at the end. You get two outputs:

1. A **private assessment** for you: a score per dimension with reasons, a total and next steps.
2. A **public scorecard**: an anonymized Markdown block you can share as-is.

It measures one thing: how well the repository helps an agent understand the
architecture and the decisions behind it.

## Instructions for the agent

### Read-only rule

**This assessment only reads.** Do not run builds, tests, scripts, installers or any
other project command, and do not modify, create or delete any file in the repository.
Look only at what an agent can see: files and directories, and the git history
(read-only commands such as `git log`). Write the result in your reply, not to disk.

### Missing things are not errors

If something is missing (no CI, no ADRs, an empty repository, no git history), the
dimension gets **0** and you say what you did not find. Never stop with an error.

### Scoring

There are exactly 5 dimensions. Each gets **0, 1 or 2** points. The total is 0–10.
For every dimension, pick the highest level whose condition is fully met.

#### 1. Architecture model as text

Look in: `docs/`, `architecture/`, `doc/`, the repository root, and for files such as
`*.dsl`, `*.puml`, `*.mmd`, `*.likec4`, Markdown files containing Mermaid C4 blocks, images and `*.drawio`.

- **2**: A text-based architecture model lives in the repo (for example Structurizr DSL, C4-PlantUML, Mermaid C4, LikeC4), covering at least system context and containers, and the main deployable units you find in the code appear in it.
- **1**: Only images or binary diagram files (png, svg, drawio), a prose description, or a text model that clearly no longer matches the code.
- **0**: Nothing describes the architecture.

#### 2. Recorded decisions

Look in: `docs/adr/`, `docs/decisions/`, `docs/architecture/decisions/`, `adr/`, `decisions/`, files named `ADR-*` or `NNNN-*.md`, and README sections about decisions.
Use `git log` (with dates, for example `git log -1 --format=%cs -- <path>`) to find when
decision records last changed. "Last 12 months" is counted back from today's date.

- **2**: Architecture decision records (ADRs or similar) with at least 3 entries, each stating context, options considered, the decision and its consequences, with a status, and at least one changed in the last 12 months (check git log).
- **1**: Some decisions are written down, but few, unstructured, scattered (for example inside a README), or untouched for over 12 months.
- **0**: No recorded decisions.

#### 3. Agent instructions

Look for: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`, `.cursor/rules/`, `.cursorrules`, `.windsurfrules`, `.clinerules`, `CONVENTIONS.md`.

- **2**: An agent instruction file exists (AGENTS.md, CLAUDE.md, .github/copilot-instructions.md, .cursor/rules/, or similar), it points to the architecture model and the decisions, and it states a rule for architectural changes (for example: record a decision before changing the architecture).
- **1**: An instruction file exists, but it only covers build, test or code style.
- **0**: No agent instruction file.

#### 4. Drift protection

Look in: `.github/workflows/`, `.gitlab-ci.yml`, `Jenkinsfile`, `.circleci/`, `azure-pipelines.yml`, `.github/PULL_REQUEST_TEMPLATE*`, and test or config files for architecture tests (ArchUnit, dependency-cruiser, import-linter and the like). Read them; do not run them.

- **2**: CI keeps the architecture description and the code or decisions in sync: for example the model is validated and a check requires a decision record when the model changes, or architecture tests (ArchUnit, dependency-cruiser, import-linter and the like) enforce boundaries that match the model.
- **1**: Partial: the model is validated, or architecture tests exist, or a PR template asks for a decision record, but nothing ties model, code and decisions together.
- **0**: Nothing in CI checks the architecture.

#### 5. Is the "why" findable?

Identify the three most significant technology or structure choices visible in the code
(for example the database, the messaging or integration style, monolith vs. services,
the hosting or deployment model, a key external provider). Base them on dependency
manifests, configuration, deployment files and the code layout. For each, try to find
the reason for it inside the repo (decision records, README, model descriptions, comments, commit messages).

- **2**: You found the reason for all three.
- **1**: You found the reason for one or two.
- **0**: You found none.

If the repository shows fewer than three significant choices, use the ones you find
and count the missing ones as "reason not found".

### Tie-break: the biggest gap

The **biggest gap** is the dimension with the lowest score. If several dimensions share
the lowest score, take the **first of them in the order above** (1 to 5). If every
dimension scored 2, there is no gap: say so.

### Anonymization rules for the public scorecard

The scorecard must not allow anyone to identify the assessed repository. **Do not put
into the scorecard:**

- the repository, organization, product, team or person names, or any URL or path of the assessed repository;
- file names, directory names or paths, code snippets, commit messages or hashes;
- technology, vendor or product names of the assessed repository, including the three choices from dimension 5, and the tool names found in dimensions 1–4;
- any internal detail (service names, domain terms, numbers of ADRs, dates).

The scorecard contains only: the total, the five scores, and the biggest gap in
**general words** (for example "No decision records" and not "The ADR folder only has
two files"). Use the fixed gap wording from the template. The only URL
allowed is the footer link, which points to the assessment itself, not to the assessed repository.
After writing it, re-read the scorecard and remove anything that breaks these rules.

## Output template

Reply with the two parts below, in this order. Keep the headings and the order.

### Part 1: Private assessment (for the repository owner only)

````markdown
# Agent readiness: private assessment

**Total: X / 10**

| # | Dimension | Score (0-2) |
|---|-----------|-------------|
| 1 | Architecture model as text | X |
| 2 | Recorded decisions | X |
| 3 | Agent instructions | X |
| 4 | Drift protection | X |
| 5 | Is the "why" findable? | X |

## 1. Architecture model as text: X / 2
- Found: ...
- Not found: ...
- Why this score: ...

## 2. Recorded decisions: X / 2
- Found: ... (how many, and which have the required parts)
- Most recent change (from git log): <date, or "no git history">
- Not found: ...
- Why this score: ...

## 3. Agent instructions: X / 2
- Found: ...
- Not found: ...
- Why this score: ...

## 4. Drift protection: X / 2
- Found: ...
- Not found: ...
- Why this score: ...

## 5. Is the "why" findable?: X / 2

| Choice (1 of the 3 most significant) | Reason found in the repo? | Where |
|--------------------------------------|---------------------------|-------|
| ... | yes / no | ... |
| ... | yes / no | ... |
| ... | yes / no | ... |

- Why this score: ...

## Biggest gap
Dimension N, <name>: <one sentence why>

## Suggested next steps
1. ...
2. ...
3. ...
````

### Part 2: Public scorecard (safe to share)

Put it in one fenced Markdown block so it can be copied unchanged. Fill in the values;
keep every other character as it is.

````markdown
## Agent readiness scorecard

**Score: X / 10**

| Dimension | Score |
|-----------|-------|
| Architecture model as text | X / 2 |
| Recorded decisions | X / 2 |
| Agent instructions | X / 2 |
| Drift protection | X / 2 |
| Is the "why" findable? | X / 2 |

**Biggest gap:** <one gap line from the list below, or "None, every dimension scored 2">

---
Assessed with the agent readiness assessment: https://github.com/letscodehu/c4-adr
````

Gap lines, by lowest-scoring dimension (use exactly these words):

1. Architecture model as text: "The architecture is not described as a text-based model."
2. Recorded decisions: "Architecture decisions are not recorded in a structured, maintained way."
3. Agent instructions: "Agents get no instructions about the architecture."
4. Drift protection: "Nothing checks that the architecture description stays in sync."
5. Is the "why" findable?: "The reasons behind key technology choices cannot be found in the repository."

Finally, tell the user: Part 1 is private, only Part 2 is meant for sharing.
