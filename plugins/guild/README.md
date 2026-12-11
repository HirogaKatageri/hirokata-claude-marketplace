# Guild Plugin

**A schema and a set of skills.** The guild runs a roster of agents against a board. The board is
one SQLite database (the local backend), a shared Kumiai workspace, or a Linear team. On the local
board and on Kumiai the guild's rules live *in the database* — as CHECK constraints, views and
triggers — rather than in a program that wraps it. On Linear there is no database, so the rules
become checks that report a breach.

There is no guild command line. On the local board `tursodb` already runs SQL, so every member reaches
the board the same way: it loads the `guild:warehouse` skill and writes SQL. On Kumiai and on Linear
the same skill gives the tool calls instead.

> **Plugin version 11.6.1. Local board schema version 14. Kumiai contract 4.x.** The plugin and
> schema numbers differ on purpose: the plugin version moves with the plugin, and the schema version
> moves with the board's rules (version 14 changes no table). A board at schema version 12 or 13 is
> upgraded by check-in, which backs it up first (`.guild/guild.v12.db`, `.guild/guild.v13.db`). The plugin needs a Kumiai server with contract 4:
> with an older server, stay on plugin 11.2. See [`docs/migration-v11-3.md`](docs/migration-v11-3.md).
> Plugin 11.4.0 adds one thing on a Kumiai 4.1 server and changes nothing elsewhere: see
> [Finishing a project](#finishing-a-project-kumiai-41-and-local-boards) and
> [`docs/migration-v11-4.md`](docs/migration-v11-4.md).
> Plugin 11.5.0 follows Kumiai contract 4.2.0: cancelling work closes its issues, and an issue is
> closed with a reason and reopened with `close_issue` and `reopen_issue` (a local board does the
> same with a `close` request): see [`docs/migration-v11-5.md`](docs/migration-v11-5.md).
> Plugin 11.6.0 adds `backend: linear`: the board is a Linear team, kept in Linear itself. The local
> board and Kumiai do not change, and the schema version stays 14. See
> [`docs/migration-v11-6.md`](docs/migration-v11-6.md).
> Plugin 11.6.1 changes no board: it brings the plugin's files in line with the Claude Code plugin
> rules (see the [changelog](CHANGELOG.md)).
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
6. **Review** by an independent reviewer: never an agent that built any plan of the project. On local and Kumiai
   the database refuses it; on Linear a check reports it. Findings become issues. One round of fix plans runs with no new
   approval, then one more review. Anything left goes to you.
7. **Docs.** The `librarian` documents the project after review, into a tagged, linked library.
   Then the project is finished. How it is finished depends on the board: see
   [Finishing a project](#finishing-a-project-kumiai-41-and-local-boards).
8. **The board is the record.** Requirements, plans, progress, logs and issues are on the board,
   so you can see where things stand and a crashed run resumes where it stopped.

---

## Setup

Install the plugin from the HiroKata marketplace:

```
/plugin install guild --marketplace HirogaKatageri/hirokata
```

On a Claude Code version older than 2.1.275, add the marketplace first, then install:

```
/plugin marketplace add HirogaKatageri/hirokata
/plugin install guild@hirokata
```

For the local board (the default), install `tursodb`:

```bash
curl -sSL https://tur.so/install | sh        # or see https://github.com/tursodatabase/turso
export PATH="$HOME/.turso:$PATH"
tursodb --version
```

Then say **"check in"**. On first use the check-in asks which backend holds the board. On the local
board it creates `.guild/` with `guild.db`, a `config.yaml` and a `.gitignore`. To leave the guild
running while you are away, say **"work a shift"**.

There are three backends, set by `backend:` in `.guild/config.yaml`:

- **`local`** (the default): one SQLite database, `tursodb`.
- **`kumiai`**: a shared Kumiai workspace served as MCP tools (contract 4.x) and no `tursodb` is
  needed.
- **`linear`**: the board is Linear itself. The team comes from `linear.team` in
  `.guild/config.yaml`, a setting of each repository (the plugin ships no team, and the status and label
  names that differ between teams are keys of the same block), there is no database file and no `tursodb`. It needs Orca with Linear
  connected (checked with `orca linear team list`) and the Linear MCP server signed in with `/mcp`.
  The plugin does not install Orca: if it is missing, the setup check says so and stops. See
  [`docs/migration-v11-6.md`](docs/migration-v11-6.md).

The plugin ships the `kumiai` and `linear` servers: sign in with `/mcp`, then say "check in" and pick
the workspace (Kumiai) or the team (Linear).
`skills/warehouse/references/kumiai.md` is the Kumiai tool guide, and
`skills/warehouse/references/linear.md` is the Linear one. A Kumiai workspace of guild 10 is not
converted: start a new workspace, or import a local board once into an empty workspace
(`import_guild`, read the import part of `kumiai.md` first: a 4.1 or later server reads schema 12 and
13 files and the `auto_close` switch of a goal; a 4.0.0 server reads schema 12 only). A Kumiai board needs no upgrade: the server owns
its own schema (see [`docs/migration-v11-3.md`](docs/migration-v11-3.md)).

**On Linear, two tool sets share the work.** `orca linear` does everything it can: issues,
sub-issues, relations, comments on an issue, statuses and labels that exist. The Linear MCP tools are
used only for what Orca cannot do: Projects, Initiatives, Documents, creating a label, and comments
and status updates on a Project or an Initiative. The full table is in
`skills/warehouse/references/linear.md`, section 0.3. Linear is the record: the guild keeps no copy of
it, and the only guild state file is `.guild/config.yaml`. The small files that check-in and the dashboard
also write are named in [`docs/migration-v11-6.md`](docs/migration-v11-6.md).

---

## The work model

| Level | What it is | Status |
|---|---|---|
| **goal** | What you want, with `success_criteria` | `open` → `in-progress` → `done`, or `cancelled` |
| **project** | A piece one agent can build. **The unit of approval, execution and review.** | `draft` → `proposed` → `approved` → `in-progress` → `done`, or `cancelled`. On Kumiai 4.1 or later a finished project may instead be `for-human-review`: not done, it waits for its owner |
| **requirement** | One thing the project must do, with acceptance criteria | `open` → `in-progress` → `done`, or `cancelled` |
| **plan** | How part of a requirement is built. Names its capabilities. Kind `build` or `fix`. | `open` → `in-progress` → `done`, or `cancelled` |
| **issue** | A review finding, a failed plan, a find made while building, or a requirement found wrong | `open` → `in-progress` → `done` or `wontfix` |
| **doc** | What was built and why, written after review | `draft`, `current`, `superseded`, `rejected` |

- A project is `draft` while requirements and plans are written, `proposed` when it waits for you,
  `approved` once you say yes. A plan cannot start in any other state (the database refuses it; on
  Linear a check reports it).
- Status rolls up by trigger: a plan starting starts its requirement, project and goal (on Linear the
  helper script prints the moves and the orchestrator applies them). The last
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

## Finishing a project: Kumiai 4.1 and local boards

What happens after review and documentation depends on the board. On Linear it is the Project status
`In Review` (the last bullet below).

- **A Kumiai server with contract 4.1 or later.** The guild finishes a reviewed and documented
  project as `for-human-review`. It does this in the same update that stamps `documented_at`, and it
  adds the pull request address when you gave one. The project then waits for you. You clear it in
  Kumiai with **Mark done** or **Send back** (a reason is required). The guild never does either.
  While it waits, the project is not done: it shows as "N for review", its goal does not close and
  a project that depends on it stays blocked. You can still cancel it, with a reason.
  The guild picks up your Send back at the start of the next check-in or shift (Step 1.3), files
  your reason once and runs one fix round.
  The pull request address is sent only when it is a full https address the server accepts; one it
  would refuse is left out and reported. If the server refuses the finishing call, the next session
  makes the call again without writing the docs again.
- **A local `tursodb` board, and a Kumiai 4.0.0 server.** Nothing changes. The guild finishes a
  reviewed and documented project as `done`, as before. The local board gets no such status.
- **A Linear board.** The guild finishes a reviewed and documented project as the Linear Project
  status `In Review`, with no label. The workspace must have that Project status: in Linear, Settings,
  Projects, Project statuses, add 'In Review' in the In Progress group. Setup cannot check it, so
  the first closing write shows the message when it is missing. A move to it and back was made once
  for real in one team of a real workspace, on a closed list of objects that the owner can remove; the
  other Project statuses were not tried. The guild never moves a
  project out of `In Review`, and the roll-up never moves one into or out of it. **Mark done** is you
  setting the Project status to Completed. **Send back** is you setting the Project status to In
  Progress and writing a comment on the Linear Project that starts with `Send back:` followed by the
  reason, for example `Send back: the export still drops empty rows`. The guild picks it up at the
  next check-in or shift, files your reason once and runs one fix round. The comment counts only when
  its author is a member of the team or the signed-in user, and the reason is 1 to 500 characters.
- **The status is for projects only.** A goal, a requirement and a plan never have it.
- A Kumiai 3.x server is still refused.

The guild decides this once per session from the contract the server reports, with
`skills/warehouse/scripts/contract-gate.py`, which reads the whole `whoami` result on stdin. Nothing is set by hand. Nothing needs upgrading. See
[`docs/migration-v11-4.md`](docs/migration-v11-4.md).

### Cancelling work closes its issues (Kumiai 4.2.0 and local schema 14)

- **A cancel closes the issues of the cancelled work.** When a project, requirement or plan is
  cancelled (a goal through its projects), the issues that are `open` or `in-progress` on that work
  become `wontfix` in the same step, each with a `moved` and then a `closed` event that names the
  row that was cancelled and why. They are no longer open work: the counts of open issues drop by
  that many, and no fix plan is written for them. A done issue, a `wontfix` issue and an issue on a
  project that is already `done` stay as they are.
- **Close by hand with a reason, and take it back.** A Kumiai 4.2.0 server has `close_issue` (a reason
  is required) and `reopen_issue`. A local board does the same with a `close` request row and a
  `reopen` request row, in the same words (`skills/check-in/references/board-sql.md`). A reopen is
  refused while the issue's work is cancelled. The `issue-open-on-cancelled-work` check names an
  issue filed after a cancel.
- **What you do.** On Kumiai, nothing. On a local board at schema 13, accept the upgrade that
  check-in offers: `upgrade-13-to-14.sh` backs the board up to `.guild/guild.v13.db` and closes the
  issues already open on cancelled work, with the actor `upgrade`. A Kumiai server below 4.2.0 keeps
  the old way, and a 4.0.x or 4.1.x server is never sent the new tools. `for-human-review` stays a
  Kumiai-only status. See [`docs/migration-v11-5.md`](docs/migration-v11-5.md).

---

## Skills

| Skill | What it does |
|-------|--------------|
| `guild:check-in` | **The orchestrator.** Defines what is missing, puts each finished project in front of you for one approval, builds it, has it reviewed and documented. Say "check in". |
| `guild:shift` | `check-in` with you taken out. It may approve a project under strict rules, builds on its own branch and stops when it needs you. |
| `guild:new-goal` | Adds a goal, a project or a requirement with you, then hands over to check-in. |
| `guild:brief` | Where things stand: what you must decide, what is building, what failed, what moved. Read-only. |
| `guild:dashboard` | Renders the board as one self-contained offline page. Read-only. |
| `guild:validate` | Runs `docs/expectations.md` against the live board (local or Kumiai), or `docs/expectations-linear.md` on Linear, and reports each failure with the offending rows. |
| `guild:warehouse` | The reference every member loads before touching guild data. |
| `guild:review-lenses` | The reviewer's procedure and the six lenses. |
| `guild:comprehensive-review` | A review of a set of changes before a pull request. |
| `guild:verify-and-fix` | Diagnoses a reported error, then applies a test-driven fix. |
| `guild:release` | Stamps the changelog, snapshots done projects and creates an annotated tag. Does not push. Works on the local board and on Kumiai only: it has no Linear path. |
| `guild:best-practices` | Stack-agnostic best-practice references: testing, Svelte, Rust. |
| `guild:create-workflow` | Generates a CI or script workflow file. |

Agent-facing skills that specialists pre-load: `guild:svelte-core`, `guild:svelte-build-deploy`, `guild:svelte-advanced`,
`guild:svelte-env-vars-check`. The six `guild:rust-*` reference skills (`rust-core`,
`rust-async`, `rust-backend`, `rust-cli`, `rust-testing`, `rust-observability`) are not
pre-loaded: `developer-rust` loads each one only when its plans touch the topic.

---

## What is convention, not guarantee

On Linear nothing is enforced by the board: Linear refuses none of these rules, so the helper script
and `guild:validate` report each breach after the fact (`docs/expectations-linear.md`). On the local
board and on Kumiai the database enforces: the status words, foreign keys, that a plan cannot start in a project that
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
schema.sql                the schema, views and triggers (schema version 14)
agents/                   the roster
skills/                   check-in, shift, new-goal, brief, dashboard, validate, warehouse, ...
docs/architecture.md      the design and its limits
docs/expectations.md      the rules as SQL assertions, and docs/expectations-fixtures.md
docs/migration-v11.md     what was removed and what replaced it (version 10 to 11)
docs/migration-v11-2.md   the board upgrade from schema 11 to 12, its backup and how to restore
docs/migration-v11-3.md   plugin 11.3.0: the upgrade from schema 12 to 13, the 4.x gate, import, how to restore
docs/migration-v11-4.md   plugin 11.4.0: the Kumiai 4.1 status for-human-review, and what stays the same (no upgrade)
docs/migration-v11-5.md   plugin 11.5.0: Kumiai 4.2.0, a cancel closes the issues of the cancelled work, the upgrade from schema 13 to 14, how to restore
docs/migration-v11-6.md   plugin 11.6.0: the Linear backend, what a Linear user must have, how to start, what Linear cannot hold alone
docs/expectations-linear.md   the rules as checks on Linear (what the helper script reports)
skills/warehouse/references/linear.md   the Linear tool guide: config keys, tool split, status words, the Guild record, the recipes
skills/check-in/references/board-linear.md   the orchestrator's calls on Linear, human review and Send back
skills/warehouse/scripts/linear_board.py   the Linear helper script: lists, roll-up moves and breaches from rows read in Linear
skills/warehouse/scripts/linear-setup-check.py   the Linear setup check and its messages
skills/warehouse/scripts/contract-gate.py   reads a Kumiai contract and says how a project is finished and how an issue is closed
evals/                    trigger, behaviour and board checks; evals/board/schema-check.sh, issue-close-check.sh, upgrade-check.sh and kumiai-42-check.sh
evals/linear/             the free Linear tests, the mocks, the sandbox setup and the real-run report
CHANGELOG.md
```

## Checks

```bash
plugins/guild/evals/board/schema-check.sh     # applies the schema to a scratch board and tries to break each rule
plugins/guild/evals/board/issue-close-check.sh # a cancel closes the issues of the cancelled work; close and reopen by hand; the new assertion
plugins/guild/evals/board/upgrade-check.sh    # upgrades seeded schema 11, 12 and 13 boards and checks what is kept
plugins/guild/evals/board/kumiai-42-check.sh  # the Kumiai 4.2 gate, the dashboard, the plugin text and the local board version
```

The Linear checks need only `python3` and cost nothing. They use mocked answers, call neither Linear
nor Orca, and write nothing. Run them from this folder:

```bash
python3 -I -m unittest discover -s evals/linear -p 'test_*.py' -t evals/linear   # the unit tests of the Linear backend
bash evals/linear/check.sh                                                      # every free Linear check, in one run
```

The four board checks above need only `tursodb` (and `python3` for the Kumiai 4.2 check) and cost nothing. The model-driven evals in `evals/`
(`board/run.sh`, `triggers/`, `behaviour/`) cost money and are run on request.

## License

MIT. Author: Gian Patrick Quintana.
