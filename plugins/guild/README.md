# Guild Plugin

**A schema and a set of skills.** The guild runs a roster of agents against a board that lives in
one SQLite database. The guild's rules live *in that database* — as CHECK constraints, views and
triggers — rather than in a program that wraps it.

There is no guild command line. `tursodb` already runs SQL, so every member reaches the board the
same way: it loads the `guild:warehouse` skill and writes SQL.

> **Plugin version 11.3.0. Local board schema version 13. Kumiai contract 4.x.** The plugin and
> schema numbers differ on purpose: the plugin version moves with the plugin, and the schema version
> moves only when the board's tables change. A board at schema version 12 is upgraded by check-in,
> which backs it up to `.guild/guild.v12.db` first. The plugin needs a Kumiai server with contract 4:
> with an older server, stay on plugin 11.2. See [`docs/migration-v12-1.md`](docs/migration-v12-1.md).
>
> **Version 11 was a breaking redesign.** Models now hold 1M tokens of context, so the guild gives
> agents bigger pieces and asks for one approval, not one per plan. It does not read version 10
> boards. See [`docs/migration-v11.md`](docs/migration-v11.md).

---

## How work flows

```
goal ─► project manager ─► projects ─► requirements      written WITH you
                                             │
                                       strategist ─► plans   each names a capability
                                             │
                     YOU APPROVE THE PROJECT, ONCE (requirements and plans together)
                                             │
        orchestrator picks the shape:  one agent (default) │ parallel │ workflow
                                             │
        builders build ─ requirement wrong? ─► work stops, the project returns to you
                                             │
                an independent reviewer reviews the finished project
                                             │
                                  librarian documents it
```

1. **Goal, project and requirements** are written with you by the `project-manager`. If a project
   is too big for one agent's context (about half of 1M tokens), it splits it into two projects.
2. **Plans** are written by the `strategist`, one or more per requirement. Each plan names the
   capability it needs (`svelte`, `rust`, `test-authoring` and so on), so the right agent is picked.
3. **You approve once, at project level.** The project, its requirements and its plans are one
   decision. There is no per-plan approval.
4. **Execution.** The orchestrator decides the shape:
   - **One agent runs the whole project.** This is the default.
   - **Several agents in parallel** only when plans touch separate files and no plan depends on
     another. At most four at once.
   - **A dynamic workflow** only for a large project (more than 12 plans or 4 capability groups),
     and only after you agree.
5. **Changes during the build.** Builders may change *how* they build inside an approved
   requirement. If a requirement itself is wrong, the work stops, the issue is filed, and the
   project goes back to you for approval.
6. **Review** by an independent reviewer: never an agent that built any plan of the project, and
   the database refuses it. Findings become issues. One round of fix plans runs with no new
   approval, then one more review. Anything left goes to you.
7. **Docs.** The `librarian` documents the project after review, into a tagged, linked library.
8. **The board is the record.** Requirements, plans, progress, logs and issues are on the board,
   so you can see where things stand and a crashed run resumes where it stopped.

---

## Setup

```bash
curl -sSL https://tur.so/install | sh        # or see https://github.com/tursodatabase/turso
export PATH="$HOME/.turso:$PATH"
tursodb --version
```

Then say **"check in"**. On first use the check-in creates `.guild/` with `guild.db`, a
`config.yaml` and a `.gitignore`. To leave the guild running while you are away, say
**"work a shift"**.

The board is local by default (`backend: local`, `tursodb`). With `backend: kumiai` the board is a
shared Kumiai workspace served as MCP tools (contract 4.x) and no `tursodb` is needed. The plugin
ships the `kumiai` server: sign in with `/mcp`, then say "check in" and pick the workspace.
`skills/warehouse/references/kumiai.md` is the tool guide. A Kumiai workspace of guild 10 is not
converted: start a new workspace, or import a local board once into an empty workspace
(`import_guild`, read the import part of `kumiai.md` first: the server reads schema 12 files, and it
does not read the `auto_close` switch of a goal yet). A Kumiai board needs no upgrade: the server owns
its own schema (see [`docs/migration-v12-1.md`](docs/migration-v12-1.md)).

---

## The work model

| Level | What it is | Status |
|---|---|---|
| **goal** | What you want, with `success_criteria` | `open` → `in-progress` → `done`, or `cancelled` |
| **project** | A piece one agent can build. **The unit of approval, execution and review.** | `draft` → `proposed` → `approved` → `in-progress` → `done`, or `cancelled` |
| **requirement** | One thing the project must do, with acceptance criteria | `open` → `in-progress` → `done`, or `cancelled` |
| **plan** | How part of a requirement is built. Names its capabilities. Kind `build` or `fix`. | `open` → `in-progress` → `done`, or `cancelled` |
| **issue** | A review finding, a failed plan, a find made while building, or a requirement found wrong | `open` → `in-progress` → `done` or `wontfix` |
| **doc** | What was built and why, written after review | `draft`, `current`, `superseded`, `rejected` |

- A project is `draft` while requirements and plans are written, `proposed` when it waits for you,
  `approved` once you say yes. A plan cannot start in any other state (the database refuses it).
- Status rolls up by trigger: a plan starting starts its requirement, project and goal. The last
  requirement done closes the project, and the last project done and documented closes the goal.
  **A goal closes itself** when all its projects are done or cancelled, unless it is a **standing
  goal**: `auto_close` off (`guild:new-goal` asks), which only you close.
- **Dropped work is cancelled, with a reason** (1 to 500 characters, kept in the `cancelled` event),
  never renamed. Cancelling a project cancels what is below it. Cancelled work can be reopened (a
  project returns to `draft` and needs your approval again). The brief and the dashboard show "N
  cancelled" beside the counts.
- **Who moves what:** the orchestrator moves projects, requirements and issues. A builder moves
  only the status of **its own plans**, so a crashed run resumes from the board. Agents create
  content and report.
- `project_dependency` orders projects (the second half of a split). `plan_dependency` orders
  plans. Nothing else has dependencies.

### The library is a graph

`doc` rows are nodes, `doc_edge` rows are typed links (`relates-to`, `refines`, `depends-on`,
`supersedes`, `contradicts`), `doc_tag` rows are keywords, and `doc_revision` keeps what each doc
said before. A doc is superseded, never overwritten.

### The views are the API

Each rule has one view: `v_projects_to_propose`, `v_projects_proposed`, `v_projects_ready`,
`v_plans_ready`, `v_plans_blocked`, `v_plans_running`, `v_plans_stuck`, `v_projects_to_review`,
`v_projects_to_document`, `v_goals_complete`, `v_issues_without_fix`, the progress views and the
brief. Three views must always be empty: `v_issue_mismatch`, `v_review_conflicts`,
`v_plans_out_of_turn`.

### The roster is not in the database

Who the members are and what each can do is the `capabilities:` frontmatter of the agent files,
read at dispatch time across every subagent available to you. A plan names the capabilities it
needs. An agent is eligible when it declares **all** of them, and the one with the fewest to spare
wins. Adding an agent file that declares a capability is the whole of hiring.

| Agent | Role | Declares |
|---|---|---|
| `project-manager` | goals, projects and requirements, with you | `requirements` |
| `strategist` | plans, with capabilities | `planning`, `software-architecture` |
| `developer` | builds backend or generic code, tests included | `implement`, `backend`, `frontend` |
| `developer-svelte` | builds Svelte and SvelteKit code | `implement`, `frontend`, `svelte`, `sveltekit` |
| `developer-rust` | builds Rust services, command-line tools and internal tooling, tests included. Never frontend | `implement`, `backend`, `rust`, `test-authoring` |
| `test-writer` | unit and integration tests | `test-authoring` |
| `reviewer` | reviews a finished project through six lenses | `review` |
| `librarian` | documents a reviewed project | `document` |
| `researcher` | documentation and technology lookups | `research` |

---

## Skills

| Skill | What it does |
|-------|--------------|
| `guild:check-in` | **The orchestrator.** Defines what is missing, puts each finished project in front of you for one approval, builds it, has it reviewed and documented. Say "check in". |
| `guild:shift` | `check-in` with you taken out. It may approve a project under strict rules, builds on its own branch and stops when it needs you. |
| `guild:new-goal` | Adds a goal, a project or a requirement with you, then hands over to check-in. |
| `guild:brief` | Where things stand: what you must decide, what is building, what failed, what moved. Read-only. |
| `guild:dashboard` | Renders the board as one self-contained offline page. Read-only. |
| `guild:validate` | Runs `docs/expectations.md` against the live board and reports each failure with the offending rows. |
| `guild:warehouse` | The reference every member loads before touching guild data. |
| `guild:review-lenses` | The reviewer's procedure and the six lenses. |
| `guild:comprehensive-review` | A review of a set of changes before a pull request. |
| `guild:verify-and-fix` | Diagnoses a reported error, then applies a test-driven fix. |
| `guild:release` | Stamps the changelog, snapshots done projects and creates an annotated tag. Does not push. |
| `guild:best-practices` | Stack-agnostic best-practice references: testing, Svelte, Rust. |
| `guild:create-workflow` | Generates a CI or script workflow file. |

Agent-facing skills that specialists pre-load: `guild:svelte-core`, `guild:svelte-build-deploy`, `guild:svelte-advanced`,
`guild:svelte-env-vars-check`. The six `guild:rust-*` reference skills (`rust-core`,
`rust-async`, `rust-backend`, `rust-cli`, `rust-testing`, `rust-observability`) are not
pre-loaded: `developer-rust` loads each one only when its plans touch the topic.

---

## What is convention, not guarantee

The database enforces: the status words, foreign keys, that a plan cannot start in a project that
is not approved, that an approved project carries who approved it and when, that a reviewer
cannot review a project it built, and that every change writes an `event`.

It **cannot** enforce: who moves a status (the `actor` is a label), that plans run together have
separate files (the orchestrator checks), dependency cycles (tursodb has no recursive queries),
capability spelling, and that the approval was really yours. `docs/architecture.md` lists them,
and `docs/expectations.md` turns each rule into a SQL assertion that returns no rows when the
board is healthy.

---

## Files

```
schema.sql                the schema, views and triggers (schema version 13)
agents/                   the roster
skills/                   check-in, shift, new-goal, brief, dashboard, validate, warehouse, ...
docs/architecture.md      the design and its limits
docs/expectations.md      the rules as SQL assertions, and docs/expectations-fixtures.md
docs/migration-v11.md     what was removed and what replaced it (version 10 to 11)
docs/migration-v11-2.md   the board upgrade from schema 11 to 12, its backup and how to restore
docs/migration-v12-1.md   plugin 11.3.0: the upgrade from schema 12 to 13, the 4.x gate, import, how to restore
evals/                    trigger, behaviour and board checks; evals/board/schema-check.sh and upgrade-check.sh
CHANGELOG.md
```

## Checks

```bash
plugins/guild/evals/board/schema-check.sh     # applies the schema to a scratch board and tries to break each rule
plugins/guild/evals/board/upgrade-check.sh    # upgrades seeded schema 11 and 12 boards and checks what is kept
```

They need only `tursodb` and cost nothing. The model-driven evals in `evals/`
(`board/run.sh`, `triggers/`, `behaviour/`) cost money and are run on request.

## License

MIT. Author: Gian Patrick Quintana.
