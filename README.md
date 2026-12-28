# C4 + ADR demo

A demo repository showing how the [C4 model](https://c4model.com/) and
[Architecture Decision Records](https://adr.github.io/) (ADRs) work together in one
repository.

The story is told through an imaginary **webshop**. Every architectural decision is
recorded as an ADR, and the C4 model (written in [Structurizr DSL](https://docs.structurizr.com/dsl))
changes in the same pull request as the decision that justifies it.

Three ideas run through the whole repository:

1. ADRs and C4 diagrams change together, in one pull request.
2. A decision drives a diagram change: the ADR explains *why* the C4 model changed.
3. Docs as code: the architecture lives next to the code, reviewed, versioned and enforced by CI.

There is no application code here, only documentation and CI.

## Walkthrough

> ⏱️ **Estimated time: 10–15 minutes.** Read this section top to bottom and open each
> link as you go. Every step is one pull request, in ADR order.

### Two ideas in two minutes

**The C4 model** is a way to draw software architecture at four zoom levels, like a map
you can zoom into: **Context** (the system and the people and systems around it),
**Containers** (the applications and databases it is made of), **Components** (the
modules inside one container) and **Code**. Instead of one big diagram, you get a few
small ones, each answering one question. Here the model is written as text in
[Structurizr DSL](https://docs.structurizr.com/dsl), and the diagrams are generated from it.

**An Architecture Decision Record (ADR)** is a short text file that records one
important decision: the context (what problem we had), the options we considered, what
we decided and what it costs us. ADRs are numbered and never deleted. When a decision
changes, a new ADR *supersedes* the old one, so you can always see why the system looks
the way it does. This repository uses the [MADR](https://adr.github.io/madr/) format, with
the title, status and date in a YAML front matter (see [Writing an ADR](#writing-an-adr)).

The point of this repository is that the two belong together: the ADR says **why**, the
C4 diagram shows **what** changed, and both arrive in the same pull request.

### What to look for in each pull request

Every pull request below has the same four parts. Open them in this order:

1. **The ADR**: the new file in `docs/architecture/decisions/` (*Files changed* tab).
   Read the context, the options and the consequences.
2. **The DSL diff**: the change to `docs/architecture/workspace.dsl` in the same tab.
   This is the model change the decision drives.
3. **The bot comment**, *Diagram preview* (*Conversation* tab): **Before** and
   **After** images of every view that changed, rendered by CI. You don't need to read
   the DSL to see what changed.
4. **The review comments**: a tech lead, an SRE lead and a security lead each look at
   the same decision from their own angle, the way a real architecture review works.

### Step 1: ADR-0001, record architecture decisions

The first commit on `main`: the walking skeleton, merged in
[PR #13](https://github.com/letscodehu/c4-adr/pull/13). It adds
[ADR-0001](https://github.com/letscodehu/c4-adr/blob/main/docs/architecture/decisions/0001-record-architecture-decisions.md)
("we will record architecture decisions as ADRs"), the first C4 view (System Context:
a customer, the Webshop and an Email Service), the `validate` CI and the GitHub Pages
site.

**Look at:** how short the ADR is, and the System Context view: the whole system is
one box. Every later step zooms into it.

<img alt="System Context view after ADR-0001" src="https://raw.githubusercontent.com/letscodehu/c4-adr/diagram-previews/pr-21/9c60163/base/SystemContext.png" width="420">

### Step 2: ADR-0002, start with a modular monolith

[PR #21](https://github.com/letscodehu/c4-adr/pull/21): one small team, domain
boundaries still moving. The decision is **one deployable backend, split into modules**
(Catalog, Order, Inventory, Customer Accounts) instead of microservices from day one.

**Look at:** the ADR's rejected options (microservices, a layered monolith); the DSL
diff that adds the Web Application, the Webshop Monolith and its components; the bot
comment, where the Containers and Components views are marked *new view*; and the tech
lead's review comment that `Order` already depends on all three other modules. Keep
that in mind until step 7.

<img alt="Components view after ADR-0002" src="https://raw.githubusercontent.com/letscodehu/c4-adr/diagram-previews/pr-21/9c60163/head/Components.png" width="600">

### Step 3: ADR-0003, use PostgreSQL

[PR #22](https://github.com/letscodehu/c4-adr/pull/22): orders and stock must change
together, in one transaction. The decision is **managed PostgreSQL**, one schema per
module.

**Look at:** the DSL diff that adds the `Database` container and the first
**Deployment** view (a new view in the bot comment); the SRE lead asking about restore
tests, and the security lead insisting on encryption at rest.

<img alt="Deployment view after ADR-0003" src="https://raw.githubusercontent.com/letscodehu/c4-adr/diagram-previews/pr-22/e6d3f18/head/Deployment.png" width="600">

### Step 4: ADR-0004, payments via an external PSP (Stripe)

[PR #23](https://github.com/letscodehu/c4-adr/pull/23): card payments bring PCI DSS
compliance. The decision is **Stripe**: card details go from the browser straight to
Stripe and never touch the Webshop.

**Look at:** the new external system on every view, and the new **Checkout** dynamic
view, which numbers the steps of a checkout; the ADR openly accepting vendor lock-in;
and the SRE lead's question: what does checkout do when Stripe is down?

<img alt="Checkout dynamic view after ADR-0004" src="https://raw.githubusercontent.com/letscodehu/c4-adr/diagram-previews/pr-23/e32e4e9/head/Checkout.png" width="600">

### Step 5: ADR-0005, synchronous REST between Order and Inventory

[PR #24](https://github.com/letscodehu/c4-adr/pull/24): two customers must not buy
the last item in stock. The decision is that **`Order` calls `Inventory`'s REST API and
waits** for the reservation: simple, with an immediate answer.

**Look at:** the **Consequences** section of the ADR, which already names the price:
checkout is only as available as `Inventory`. The ADR accepts this "for now". Then
the `REST/HTTP` label on the `Order` → `Inventory` arrow in the bot comment, and the
SRE lead's comment on the same risk.

### Step 6: ADR-0006, introduce an event bus (RabbitMQ), superseding ADR-0005

[PR #25](https://github.com/letscodehu/c4-adr/pull/25): during a sales peak, the
risk from step 5 became real. A slow `Inventory` took checkout down. The decision is
**RabbitMQ events** instead of the synchronous call.

**Look at:** how decisions change over time. ADR-0006 says *Supersedes ADR-0005*, and
ADR-0005 is **not deleted**: only its status changes to *Superseded by ADR-0006*
(*Files changed* shows both ADRs). In the bot comment, the direct `Order` →
`Inventory` arrow disappears from the Components view and events through the new
`Message Broker` replace it:

| Before (ADR-0005) | After (ADR-0006) |
| --- | --- |
| <img alt="Components view before ADR-0006" src="https://raw.githubusercontent.com/letscodehu/c4-adr/diagram-previews/pr-25/32789a3/base/Components.png" width="400"> | <img alt="Components view after ADR-0006" src="https://raw.githubusercontent.com/letscodehu/c4-adr/diagram-previews/pr-25/32789a3/head/Components.png" width="400"> |

### Step 7: ADR-0007, extract Order into a separate service (proposed, open PR)

[PR #26](https://github.com/letscodehu/c4-adr/pull/26) is **open on purpose and will
never be merged**: ADR-0007 is *Proposed*, still under discussion. It proposes moving
`Order` and `Payments` out of the monolith into their own service and database.

**Look at:**

- **The red → green run.** Open the *Commits* tab. The first commit,
  [`0f341fa`](https://github.com/letscodehu/c4-adr/pull/26/commits/0f341fac639161712933cdee4678011e65bc4a8d),
  changes only the DSL, and `adr-guard`
  [**failed**](https://github.com/letscodehu/c4-adr/actions/runs/44751149301): a model
  change without a decision is not allowed. The second commit,
  [`b1ebac4`](https://github.com/letscodehu/c4-adr/pull/26/commits/b1ebac4c02bfe8f9febb417e9f01f65e093b9933),
  adds the ADR, and `adr-guard`
  [**passes**](https://github.com/letscodehu/c4-adr/actions/runs/44751404735).
- **The review comments**: the tech lead says *not yet, let's measure first*, the SRE
  lead asks who pays for a second database, the security lead wants service-to-service
  authentication settled first. This is what an undecided decision looks like.

<img alt="Containers view proposed by ADR-0007" src="https://raw.githubusercontent.com/letscodehu/c4-adr/diagram-previews/pr-26/b1ebac4/head/Containers.png" width="600">

### Step 8: the published site

Everything merged to `main` is published to GitHub Pages as two sites: the diagrams at
**<https://letscodehu.github.io/c4-adr/>** and the decisions at
**<https://letscodehu.github.io/c4-adr/adr/>**. This is what you would share with people
who never open a pull request.

**Look at:**

- The **views**, built from the same DSL:
  [System Context](https://letscodehu.github.io/c4-adr/main/webshop/context/),
  [Containers](https://letscodehu.github.io/c4-adr/main/webshop/container/),
  [Components](https://letscodehu.github.io/c4-adr/main/webshop/component/webshop-monolith/),
  [Deployment](https://letscodehu.github.io/c4-adr/main/webshop/deployment/) and the
  [Checkout](https://letscodehu.github.io/c4-adr/main/webshop/dynamic/) dynamic view.
- The **decisions** ([ADR site](https://letscodehu.github.io/c4-adr/adr/), built with
  [adrmap](https://github.com/adrmap/adrmap)): ADR-0001 to ADR-0006 on a timeline, with
  their status and full-text search (try "RabbitMQ"). ADR-0005 has a *Superseded by*
  banner that links to ADR-0006, and ADR-0006 links back with *Supersedes ADR-0005*.
  ADR-0007 is not here: it is still in an open pull request, not on `main`.

The ADRs in the pull requests above still show their original header (a `# Title` line
and a `* Status:` / `* Date:` list). Later, in one format-only pull request, the header
became the YAML front matter that adrmap reads
([PR #37](https://github.com/letscodehu/c4-adr/pull/37)); the text of the ADRs did not change.

### For tech leads and architects

The rule "every model change needs a decision" is not a convention here; CI enforces it.
The [`adr-guard`](#adr-guard) workflow compares the C4 model of the pull request with
the base branch, and fails if the model changed without an added or modified ADR, or if
an ADR changed without a model change. Step 7 shows it failing.
[`adr-status-guard`](#adr-status-guard) adds who may say yes: a pull request can propose a
decision, but not accept its own. (It is newer than the pull requests above: steps 1 to 6
brought their ADRs already accepted, and would fail it today.) The [`diagrams`](#diagrams)
workflow puts Before / After images in every pull request, so reviewers can judge a
change without reading DSL, and `validate` and `pages` keep the DSL valid and the
published site current. The details are in [How the CI works](#how-the-ci-works).

The layout (`docs/architecture/workspace.dsl`, `decisions/` published with adrmap,
and the four workflows) can serve as the starting point of a template repository for your
own teams. This repository is a demo, not a template: copy what you need.

## Published site

One `pages` workflow run publishes two static sites to GitHub Pages:

| Site | URL | Built with |
| --- | --- | --- |
| The C4 views (diagrams) | **<https://letscodehu.github.io/c4-adr/>** | [Structurizr site generatr](https://github.com/avisi-cloud/structurizr-site-generatr) from `workspace.dsl` |
| The ADRs (decisions) | **<https://letscodehu.github.io/c4-adr/adr/>** | [adrmap](https://github.com/adrmap/adrmap) from `docs/architecture/decisions/` |

The home page of the C4 views site is a short introduction (written in
`docs/architecture/home/`, included with `!docs` in `workspace.dsl`) with an
**Architecture decisions →** link to the ADR site, a list of the views and links to this
repository. The Structurizr site generatr cannot add a custom menu item, so the home page
is the way from the diagrams to the decisions. adrmap has no setting for a link back, so
the ADR site does not link to the diagrams.

The ADR site, *Webshop architecture decisions*, shows every ADR on a timeline (newest
first) with its status. The search box on top of the timeline searches the titles and the
full text, forgives typos and matches word prefixes (try "RabbitMQ"); **Filters** narrows
the timeline by status and date. A superseded ADR has a *Superseded by* banner linking to
the ADR that replaced it, and both link to each other. ADRs are never deleted: when a
decision changes, a new ADR supersedes the old one. Every decision arrives on `main` in a
pull request together with its model change, and the C4 views it shapes are on the
[Structurizr site](https://letscodehu.github.io/c4-adr/). The old `main/decisions/` page
of the Structurizr site redirects to the ADR site.

## Agent readiness assessment

[`agent-readiness/ASSESSMENT.md`](agent-readiness/ASSESSMENT.md) is an instruction file
for a coding agent. Open any repository with your agent, give it the file (for example
"follow agent-readiness/ASSESSMENT.md from the c4-adr repository"), and it scores how
well that repository helps agents understand its architecture and decisions: five
dimensions, 0-2 points each. The assessment is read-only: it runs no build, test or other
command and changes nothing. You get a private assessment with reasons and next steps,
and an anonymized scorecard that is safe to share.

## Repository structure

```
docs/
  architecture/
    workspace.dsl            # Structurizr DSL workspace (C4 model + views)
    home/                    # home page of the C4 views site (!docs), links to the ADR site
      01-overview.md
    decisions/               # ADRs in MADR format with a YAML front matter, published with adrmap
      0001-record-architecture-decisions.md
adrmap.toml                  # adrmap configuration (site name, ADR directory)
agent-readiness/
  ASSESSMENT.md              # read-only agent instructions: readiness score and shareable scorecard
.github/
  CODEOWNERS                 # who reviews decisions, the model and the CI
  workflows/
    validate.yml             # validates the DSL and the ADRs on every pull request and push to main
    pages.yml                # builds the Structurizr and adrmap sites and deploys them to GitHub Pages
    adr-guard.yml            # fails a pull request that changes the model without an ADR (or vice versa), or accepts its own ADR
    diagrams.yml             # renders the views and comments Before / After images on every pull request
  scripts/
    export-workspace.sh      # exports the workspace of any git revision with the Structurizr CLI
    adr-status-guard         # checks the status changes of the ADRs in a pull request
    model-diff               # compares the C4 model of two JSON exports (text, or --json)
    highlight-diff           # tags and styles the model differences in a JSON export
    render-views             # renders every view of a git revision to PNG and SVG, optionally highlighted
    publish-previews         # pushes rendered images to the orphan diagram-previews branch
    preview-comment          # builds the Before / After diagram preview comment
    install-adrmap           # installs the pinned adrmap release and verifies its checksum
    tests/                   # unit tests and fixtures for the scripts above
```

Rendered images are never committed to `main`. They are produced by CI and published to
GitHub Pages, to workflow artifacts and to the orphan `diagram-previews` branch (see
[diagrams](#diagrams)).

## How the CI works

| Workflow | Runs on | What it does |
| --- | --- | --- |
| `validate` | every pull request, push to `main` | Validates `workspace.dsl` with the Structurizr CLI, and the ADRs with `adrmap build` (see [validate](#validate)). |
| `pages` | push to `main`, manual (`workflow_dispatch`) | Builds the Structurizr site (C4 views) and the adrmap site (ADRs, under `/adr/`) and deploys both to GitHub Pages in one artifact (see below). |
| `adr-guard` | every pull request, and when a label is added or removed | Checks that model changes and ADR changes go together ([adr-guard](#adr-guard)) and that no pull request accepts its own decision ([adr-status-guard](#adr-status-guard)), and runs the unit tests of the CI scripts. |
| `diagrams` | every pull request | Renders every view before and after the pull request, and keeps one bot comment with Before / After images up to date (see below). |

### validate

Two jobs:

- **Validate Structurizr DSL**: `structurizr/cli validate` on `workspace.dsl`.
- **Validate ADRs (adrmap build)**: builds the ADR site (and throws it away). `adrmap build`
  checks every ADR and exits with 1 if one is invalid: no front matter, a YAML error, a
  missing `title`, `status` or `date`, an unknown status (`status: foo`), an invalid date,
  or a `supersedes` entry that is not an existing ADR. The log lists every problem as
  `file[:line]: message`, and each error is also an annotation on the file in the pull
  request. Warnings do not fail the job: adrmap warns about every ADR because our file
  names are `NNNN-slug.md`, not the `YYYYMMDD-slug.md` it suggests, and we keep them.

adrmap is pinned: `ADRMAP_VERSION` and `ADRMAP_SHA256` (the SHA-256 of the Linux release
archive, from the release's `checksums.txt`) are set in `validate.yml` and `pages.yml`.
`.github/scripts/install-adrmap` downloads that release and refuses it if the checksum
does not match. To upgrade, change both values in both workflows.

### adr-guard

The rule: **the C4 model changes if and only if the pull request adds or modifies an ADR**
in `docs/architecture/decisions/`.

| Model changed? | ADR added or modified? | Result |
| --- | --- | --- |
| yes | yes | ✅ pass |
| no | no | ✅ pass (e.g. README or CI changes) |
| yes | no | ❌ fail: a model change needs a decision (the `adr-format-only` label does **not** change this) |
| no | yes | ❌ fail: a decision without a model change, ✅ pass if only the status of ADRs changed, or with the `adr-format-only` label |

**A status-only change** is the pull request that accepts (or rejects) an earlier
proposal. The model change already arrived with the proposal, so the guard lets it
through if nothing but the `status` and `date` lines of the front matter changed.

**The `adr-format-only` label** is for pull requests that change only the *format* of
ADRs, not a decision: for example the one-time conversion of the ADR headers to the
adrmap front matter. With the label, the guard passes an ADR change without a model
change, and the first line of the log and the job summary say that it passed *because of
the label*. The label is one-way: it **never** lets a model change through without an
ADR, and it is not for new or changed decisions (those come with their model change).
Adding or removing the label re-runs the guard (`labeled` / `unlabeled` events), and the
guard reads the labels the pull request had at that moment. Whoever adds the label vouches
that the ADR edit is format-only; reviewers should check the diff.

How it works: the workflow exports the workspace of the base revision (the merge base
with the target branch, checked out into a temporary `git worktree`) and of the pull
request to JSON with the Structurizr CLI, and `.github/scripts/model-diff` compares the
`model` part of the two exports. ADR changes are detected with
`git diff --name-only --diff-filter=AM origin/<base>...HEAD -- docs/architecture/decisions/`.
Apart from the status-only exception, only the presence of an added or modified ADR file
is checked, not its content.

**Counts as a model change:**

- an added or removed element: person, software system, container, component,
  deployment node, infrastructure node, software system or container instance;
- an added or removed relationship;
- a changed name, description, technology, tag, URL, group, property or perspective of
  an element or relationship (for example a new tag on a deployment node).

**Does not count as a model change:**

- anything in `views`: new or removed views, `include`/`exclude`, `autolayout`,
  descriptions of views;
- `styles` (colours, shapes) and other `configuration`;
- the ADRs and documentation themselves;
- generated ids and the order in which elements, relationships or tags are declared;
- renaming a DSL identifier (the variable name, stored by Structurizr as the
  `structurizr.dsl.identifier` property), because it does not change the architecture;
- implied relationships that Structurizr derives from an explicit one (the explicit
  relationship is compared instead).

**If adr-guard is red**, open the failed run: the first line of the log and the job
summary say which case you hit, list every model difference (`+` added, `-` removed,
`~` changed) and the ADRs touched, and say what to do:

- *Model changed, no ADR:* add an ADR (`docs/architecture/decisions/NNNN-kebab-title.md`,
  see [Writing an ADR](#writing-an-adr)) that explains why the model changes, or update the ADR this change
  implements. If the model change was not intended, revert it.
- *ADR changed, model did not:* add the model change the decision drives to
  `workspace.dsl` in the same pull request, or move the ADR edit into the pull request
  that changes the model. If the pull request changes only the format of the ADRs, add
  the `adr-format-only` label (see above).

Run the `model-diff` tests and the comparison locally (Docker and Python 3 needed):

```sh
python3 -m unittest discover -s .github/scripts/tests -v

.github/scripts/export-workspace.sh origin/main json build/base
.github/scripts/export-workspace.sh --working-tree json build/head
.github/scripts/model-diff build/base/workspace.json build/head/workspace.json
```

### adr-status-guard

The rule: **a pull request may propose a decision, but it may not accept its own.**
`adr-guard` asks whether there is an ADR; this check looks at its status. It matters most
with coding agents, which are happy to write an ADR for whatever they just did and mark it
`accepted` in the same breath.

| Change in the pull request | Result |
| --- | --- |
| a new ADR with `status: proposed` | ✅ pass |
| a new ADR with any other status | ❌ fail |
| `proposed` → `accepted`, for an ADR that is already on the base branch | ✅ pass |
| `accepted` → anything else, and an ADR that lists it in `supersedes` is accepted here | ✅ pass |
| `accepted` → anything else, without such an ADR | ❌ fail |
| an ADR deleted or renamed | ❌ fail |

So a decision takes two pull requests: the first brings the `proposed` ADR and the model
change, the second changes only the status, and marks the replaced ADR `superseded`.
Until the second one is merged, the model on `main` shows a change that is still a
proposal, and the ADR site already puts a *Superseded by* banner on the old ADR (adrmap
goes by the `supersedes` list), next to its `accepted` status.

The check cannot tell who opened the pull request, and since it runs from the pull
request, the pull request can also edit it. It gives quick feedback; the approval has to
come from a person. [`.github/CODEOWNERS`](.github/CODEOWNERS) names the owners of the
decisions, the model and `.github/` itself. On its own it only requests their review. To
make it binding, protect `main`, turn on *Require review from Code Owners* and add
`adr-guard` and `adr-status-guard` to the required status checks.

Run it locally on your committed changes:

```sh
.github/scripts/adr-status-guard origin/main
```

### diagrams

Every pull request gets **one** bot comment, *Diagram preview*, that shows what the
pull request does to the diagrams. Every push to the pull request updates the same
comment with the new images instead of adding another one.

- A view that **changed** gets a two-column table: **Before** (the base branch) and
  **After** (the pull request).
- A **new view** says "new view" in the Before column, a **removed** view says
  "removed" in the After column.
- Unchanged views are collapsed in a `<details>` block at the end.
- If nothing changed, the comment says **No diagram changes**.

The **Before** image is the base as it is, plain. The **After** image **highlights the
model changes** of the pull request, all on the one image. Removed elements and
relationships are drawn back where they were, so the After image shows what is gone. Only
the border of an element and the line of a relationship change; the fill colour and the
shape (database cylinder, queue, person, ...) stay as the workspace `styles` define them:

| Mark (on the After image) | Meaning |
| --- | --- |
| 🟩 green, thick border / solid line | new element or relationship |
| 🟧 orange, thick border / solid line | changed element or relationship (description, technology, tag, ...) |
| 🟥 red, thick dashed border / line | removed element or relationship (no longer in the model) |

When at least one image is highlighted, the comment has a one-line legend above the
tables. A pull request that changes only `views` or `styles` (no model change) has no
highlighting and no legend. This works on every view type (System Context, Container,
Component, Deployment, Dynamic), wherever the element or relationship is drawn:

- an implied relationship on a higher-level view (e.g. a new component relationship
  shown between two containers or systems) is marked like the explicit one it comes from;
- the deployment instances of a changed container or software system are marked too,
  as they show its name and description; a removed deployment node or instance comes
  back with its (replicated) relationships;
- a relationship whose description changed counts as *changed* (orange), even though
  adr-guard lists it as one removed and one added relationship.

The highlighting is for review only: the GitHub Pages site and the plain images in the
workflow artifact are not highlighted. Highlighted After images are not real states of
the model (they also show what was removed); the plain After image is in the artifact.

How it works:

1. `.github/scripts/render-views` renders every view of the base revision (the merge
   base with the target branch, the same one adr-guard uses) and of the pull request.
   It exports the workspace with `export-workspace.sh` as `plantuml/structurizr`
   (this flavour keeps the colours and shapes of the workspace `styles`) and renders
   each view to PNG and SVG with the `plantuml/plantuml` Docker image.
   For the pull request (After side) it is called with `--compare-to <base-rev>`, and
   also writes a highlighted `<view-key>.diff.png` (and `.svg`, `.puml`) for every view
   that shows a model difference: it exports both revisions as JSON, `model-diff --json`
   lists the added, changed and removed elements and relationships with their ids (and
   the implied relationships and deployment instances that belong to them), and
   `highlight-diff` adds a `Diff: Added` / `Diff: Changed` tag and a matching style to
   them in the head JSON. It copies the removed ones back from the base JSON (new ids,
   tag `Diff: Removed`) and adds them to the head views that showed them in the base.
   That JSON is exported as `plantuml/structurizr` and rendered again. The workspace DSL
   is never modified. The base (Before side) is rendered plain.
2. A view counts as changed when its **plain** (not highlighted) PlantUML source
   differs, so anything drawn on it counts: elements, relationships, descriptions,
   styles, layout, title. The highlighting never makes a view count as changed, and
   unchanged views always show the plain image.
3. All PNG, SVG and PlantUML files, plain and highlighted, are uploaded as the
   `diagrams-pr-<number>-<short-sha>` **workflow artifact**: open the run from the
   comment's footer link (or the PR's Checks tab) to download them.
4. `.github/scripts/publish-previews` pushes the images to the **orphan
   `diagram-previews` branch**, to `pr-<number>/<short-sha>/base/<view-key>.png` and
   `pr-<number>/<short-sha>/head/<view-key>.png` (and `.svg`, plus `.diff.png` and
   `.diff.svg` on the head side). If several pull requests
   push at the same time, a rejected push is rebuilt on the new tip of the branch and
   retried. The workflow creates the branch on its first run.
5. `.github/scripts/preview-comment` builds the comment, with images linked from
   `https://raw.githubusercontent.com/letscodehu/c4-adr/diagram-previews/...`. The
   workflow finds its earlier comment by the hidden `<!-- diagram-preview -->` marker
   and edits it, or creates it on the first run.

**Why no images on `main`?** Generated files in the main history only add noise: every
model change would come with binary diffs, and the images could drift from the DSL
they were rendered from. The DSL is the source of truth; images are build output. The
comment still needs a stable URL for each image, and a workflow artifact cannot be
embedded in a comment, so the images live on `diagram-previews`, a branch that shares
no history with `main` and is never merged. Each push gets its own `<short-sha>`
folder, so older comment versions keep their images.

Not covered (yet): pull requests from forks (their token cannot push or comment, so the
job is skipped) and cleaning up `diagram-previews` after pull requests are closed.

Render the views and build the comment locally (Docker and Python 3 needed):

```sh
python3 -m unittest discover -s .github/scripts/tests -v

.github/scripts/render-views origin/main build/diagrams/base
.github/scripts/render-views --compare-to origin/main --working-tree build/diagrams/head
.github/scripts/preview-comment build/diagrams/base build/diagrams/head base head
```

### pages

`.github/workflows/pages.yml` runs on every push to `main` and on demand (*Actions* →
`pages` → *Run workflow*). One job builds both sites into `build/site`, and one Pages
deployment publishes them together:

1. The Structurizr site generatr builds the C4 views from `workspace.dsl` into
   `build/site` (the site root, the views are under `main/`).
2. adrmap (the pinned release, see [validate](#validate); a single binary, no Node.js)
   builds the ADR site from `docs/architecture/decisions/` into `build/site/adr`, with
   the settings of `adrmap.toml`. Its links are relative, so it needs no base path.
3. The old, now empty `main/decisions/` page of the Structurizr site is replaced by a
   redirect to `/adr/`.

A new ADR shows up on the ADR site after it is merged (or after a manual run of `pages`),
with no extra step.

## Writing an ADR

An ADR is a Markdown file in `docs/architecture/decisions/`, named `NNNN-kebab-title.md`
(the next free number, e.g. `0008-split-out-inventory.md`). It starts with a YAML front
matter that [adrmap](https://github.com/adrmap/adrmap#adr-format) reads; the body follows
the [MADR](https://adr.github.io/madr/) sections and has no `# Title` line, because the
title is in the front matter:

```markdown
---
title: Introduce an event bus (RabbitMQ)
status: proposed
date: 2026-11-20
tags: []
deciders: []
supersedes: [0005-synchronous-rest-between-order-and-inventory]
---

## Context and Problem Statement
...
```

- `title`, `status` and `date` (`YYYY-MM-DD`) are required. `status` is one of `draft`,
  `proposed`, `accepted`, `rejected`, `deprecated` and `superseded`. A new ADR starts as
  `proposed`, and a later pull request accepts it (see [adr-status-guard](#adr-status-guard)).
- `supersedes` lists the ids (file names without `.md`) of the ADRs this one replaces.
  When the new ADR is accepted, set the status of each replaced ADR to `superseded`; the site then shows *Superseded by*
  on the old ADR and *Supersedes* on the new one. `adrmap supersede <old> <new>` does both.
- `tags` and `deciders` are optional lists.

`adrmap new "Title"` can write the skeleton for you, but it names the file after today's
date (`20261203-title.md`), so rename it to the `NNNN-` form we use. Copying the front
matter of an existing ADR works just as well. Check your ADR locally with `adrmap build`
(see [Running locally](#running-locally)); `validate` does the same on the pull request.

## Running locally

You need Docker, and [adrmap](https://github.com/adrmap/adrmap#installation) v0.2.0 for
the ADR site. Run the commands from the repository root.

Validate the DSL:

```sh
docker run --rm -v "$PWD:/usr/local/structurizr" structurizr/cli:2025.11.09 \
  validate -workspace docs/architecture/workspace.dsl
```

Generate the static site into `build/site` (git-ignored):

```sh
docker run --rm -v "$PWD:/var/model" ghcr.io/avisi-cloud/structurizr-site-generatr:1.6.0 \
  generate-site --workspace-file docs/architecture/workspace.dsl \
  --default-branch main --output-dir build/site
```

Then open `build/site/index.html` in a browser, or serve it with live reload:

```sh
docker run --rm -p 8080:8080 -v "$PWD:/var/model" ghcr.io/avisi-cloud/structurizr-site-generatr:1.6.0 \
  serve --workspace-file docs/architecture/workspace.dsl
```

and browse to <http://localhost:8080>.

Check the ADRs and build the ADR site into `.adrmap/out` (git-ignored), or preview it
with live reload on <http://localhost:4004>:

```sh
adrmap build
adrmap preview --open
```

## License

[MIT](LICENSE.md)
