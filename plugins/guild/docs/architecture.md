# Guild — Architecture

**Status:** current (local board schema version 14, plugin version 11.6.1)
**Companion to:** [`expectations.md`](./expectations.md) (the rules as SQL assertions),
[`../schema.sql`](../schema.sql) (the tool), [`migration-v11.md`](./migration-v11.md) (version 10 to 11, a fresh start) and
[`migration-v11-2.md`](./migration-v11-2.md) (schema 11 to 12, the board upgrade) and
[`migration-v11-3.md`](./migration-v11-3.md) (schema 12 to 13, plugin 11.3.0) and
[`migration-v11-4.md`](./migration-v11-4.md) (plugin 11.4.0, the Kumiai 4.1 status `for-human-review`, no upgrade) and
[`migration-v11-5.md`](./migration-v11-5.md) (schema 13 to 14, plugin 11.5.0, a cancel closes the issues of the cancelled work) and
[`migration-v11-6.md`](./migration-v11-6.md) (plugin 11.6.0, the Linear backend, no schema change) and
[`expectations-linear.md`](./expectations-linear.md) (the rules as checks on Linear)

---

## 1. The schema is the tool

On the local board `tursodb` already runs SQL, so the plugin ships a schema and a body of knowledge,
not a program. On the local board (and, in Postgres, on a Kumiai server) the guild's rules live in the
engine, as CHECK constraints, views and triggers, so a member that forgets a step still cannot break
a rule that the engine holds. On Linear there is no engine: the rules become checks that report a
breach (section 4.1).

The schema version (14) and the plugin version (11.6.1) differ on purpose: the plugin version moves
with every release, the schema version moves only when the tables of the board change. Schema 12
removed the test-area tables of version 11. Schema 13 adds the `cancelled` status and the goal
switch `auto_close`. Schema 14 adds no table: it adds the rule that a cancel closes the issues of the cancelled work, and the guarded close and reopen of an issue. The guild does not plan, write or ask for tests that
drive a running app, and the board holds only goals, projects, requirements, plans, issues, docs and events.

The schema belongs to the local board only. A Kumiai server owns its own schema, and Linear has none:
plugin 11.6.0 changed no table, view or trigger of `schema.sql`.

## 2. Why version 11 looks the way it does

Models now hold 1M tokens of context. The older flow (goal, project, requirements, plans, an
approval on every plan, one agent per small plan) added handoffs, overhead and many approvals.
Version 11 gives agents bigger pieces and moves approval to one point:

| Step | Who | Output |
|---|---|---|
| Define | project manager, **with the user** | goal, projects, requirements. A project that would pass about half of 1M tokens is split in two |
| Plan | strategist | one or more plans per requirement, each naming a capability |
| **Approve** | **the user, once, per project** | requirements and plans together |
| Build | one agent by default; parallel on separate files; a workflow for a large project | code, tests, `plan_log` |
| Review | a fresh `reviewer` who built nothing | findings, filed as issues |
| Fix | the same flow, no new approval, once | `fix` plans, then one more review |
| Document | librarian | tagged, linked docs |

**The orchestrator chooses the shape** (`project.shape`):

- `single` — always, unless a row below applies.
- `parallel` — at least two plans have no file in common and no dependency between them. At most
  four builders.
- `workflow` — more than 12 plans or 4 capability groups, and only after the user agrees. A shift
  uses `parallel` instead.

Agents are picked by capability: a plan names what it needs, an agent is eligible when its
frontmatter declares **all** of it, and the one with the fewest to spare wins. The roster is the
agent files, not the database.

**Changes during the build.** A builder may change *how* it builds inside an approved requirement.
If a requirement itself is wrong, it files an issue with `source = 'requirement'` and stops. The
orchestrator resets running plans to `open`, moves the project to `proposed`, and the user
decides again. Plans already `done` stay done.

## 3. The model

```
goal ─< project ─< requirement ─< plan ─< plan_log
         │  └─ project_dependency          └─ plan_capability, plan_dependency
         └─< issue (also tied to a requirement or plan)
         └─< doc ─ doc_tag, doc_edge, doc_revision
```

The status words of each level are listed once, in the warehouse's `references/schema.md`
(*Statuses*), and enforced by the CHECK of each table.

- **goal** — closes itself when it is complete (every project done or cancelled, at least one
  done, every done project documented), unless `auto_close` is 0: a standing goal, closed only by a
  person.
- **project** — carries `approved_by`, `approved_at`, `shape`, `reviewed_by`, `reviewed_at`,
  `review_rounds`, `documented_at`.

  Where `for-human-review` fits in its life cycle: `draft`, `proposed`, `approved`, `in-progress`,
  `done`, then reviewed and documented. **On a Kumiai server of contract 4.1 or later only**, the
  guild finishes a reviewed and documented project as `for-human-review`, in the same call that stamps
  `documented_at`, instead of leaving it `done`. The project then waits for its owner. Its exits are
  the owner's: Mark done (to `done`), Send back (to `in-progress`, with a reason) or cancel (with a
  reason). The guild never makes the first two. It is **not done** for the goal and for what depends
  on it: the goal does not close and a dependent project or plan stays blocked. While it waits, the
  project is frozen. **The local board has no such status**: no table changed for it (schema 14 adds no table
  either), and a local project ends `done`, as does a project on a Kumiai 4.0.0
  server. See [`migration-v11-4.md`](./migration-v11-4.md).
- **requirement** — with acceptance criteria in the body.
- **plan** — kind `build` or `fix`; `files` is a JSON array.
- **issue** — source `review`, `execution`, `discovered`, `requirement` or `user`.
- **event** — written by triggers. The record of everything, including `approved` and `stopped`.

Status rolls up by trigger: a plan starting starts its requirement, then its approved project and
goal. The last plan done closes its requirement, and the last requirement done closes the project.
A complete goal with `auto_close` on is closed by a trigger.

**Cancelled work.** Work that will not be built moves to `cancelled` with a reason (1 to 500
characters). The reason crosses in `guild_state` key `cancel` and is kept in the `cancelled` event.
Cancelling a row cancels what is below it that is not done (the cascade), a live row under a
cancelled parent is refused, and a reopen moves a row back (`open` for goal, requirement and plan,
`draft` for a project, which needs approval again). Cancelled work counts as finished for the
roll-up, and never finishes a parent by itself. A done row cannot be cancelled. **Since schema 14 a
cancel also closes the issues of the cancelled work:** every `open` and `in-progress` issue whose own
project, requirement or plan is cancelled (directly or through the cascade) becomes `wontfix` in the
same transaction, with a `moved` and then a `closed` event (`{reason, from, via: "cancel", by}`). An
issue is dropped by hand the same way, with a reason, and taken back with a reopen that is refused
while its work is cancelled (`board-sql.md` § *Close or reopen an issue*). This is Kumiai contract
4.2.0 for the local board: the same rule, the same events, the same words.

## 4. What the database enforces

This section is about the local board and, in Postgres, a Kumiai server. Linear has no database:
section 4.1 says what takes its place.

CHECK constraints are the vocabularies. A value outside a word list is refused on every
connection. Widening one means rebuilding the table, so words are chosen to last.

**Views are the derived rules**, each with one definition:
`v_projects_to_propose`, `v_projects_proposed`, `v_projects_ready`, `v_plans_ready`,
`v_plans_blocked`, `v_plans_running`, `v_plans_stuck`, `v_projects_to_review`,
`v_projects_to_document`, `v_goals_complete`, `v_issues_without_fix`, the progress views and
`v_brief`. Three must always be empty: `v_issue_mismatch`, `v_review_conflicts`,
`v_plans_out_of_turn`.

**Triggers** write the event record, stamp `updated_at`, roll status up, and **refuse** two writes:

- a plan leaving `open` unless its project is `approved` or `in-progress`
- `project.reviewed_by` naming an agent that appears in `plan.claimed_by` for that project

An approved, started or finished project must carry `approved_by` and `approved_at` (a CHECK),
and a review must name its reviewer (a CHECK).

### 4.1 On Linear: the same rules, as checks

Linear is the record. The guild keeps no mirror of it and no local state file. Linear refuses none of
the guild's rules, so each one is a check that reports a breach after the fact, or a step the
orchestrator takes first.

| Rule | Local board and Kumiai (the engine or the server holds it) | Linear (which check or step) |
|---|---|---|
| A plan starts only in an approved project | A trigger refuses the move (the server refuses it on Kumiai) | Not refused. The claim recipe reads the project, checks it, writes and reads back; the helper script reports `plan-out-of-turn` and `plan-moved-in-unapproved-project` |
| A reviewer never built a plan of the project | A trigger refuses the review | Not refused. The orchestrator picks a reviewer that built nothing; the helper script reports `reviewer-built-a-plan` |
| A cancel needs a reason | The reason crosses with the cancel and is kept in the `cancelled` event | The cancel recipe writes the reason comment first, then the status; the helper script reports `cancelled-no-reason` |
| Status roll-up | Triggers move the requirement, project and goal | No triggers. The helper script prints the moves and the orchestrator applies them; a move left unapplied shows as `requirement-not-closed` or `project-not-closed` |
| Cancelled work closes its issues | A trigger (schema 14) or the server (contract 4.2.0) closes each open issue with a reason | The cancel recipe closes each issue with a reason, one write at a time; the helper script reports `issue-open-on-cancelled-work` for any left open |
| Dependency order | `plan_dependency` and `project_dependency` rows, and `v_plans_blocked` | A "Blocked by" relation between plans; the `depends_on` line of the Guild record between projects; the helper script reports `plan-dependency-cycle` and `project-dependency-cycle` |

The helper script is `skills/warehouse/scripts/linear_board.py`, and `expectations-linear.md` says what
each breach means and what closes it. Where Linear cannot hold a guild fact alone, the guild closes the
gap in one agreed way (`skills/warehouse/references/linear.md`, section 1.4):

- **Event feed.** A short `move` comment on the row that moved, and the updated time of the row. It is
  not a full history.
- **Plan capabilities and kind.** Labels on the plan's sub-issue.
- **Library tags and links.** Linear Documents: the kind and the keywords are a title prefix, and links
  are links in the text.
- **Project order, and the approval and review stamps.** The Guild record, a fenced block at the end of
  the Linear Project description.
- **Roll-up.** The helper script prints the moves, and the orchestrator applies them.
- **A claim.** Linear has no compare-and-set, so a claim is read, checked, written and read back; a
  claim that does not read back is lost.
- **Per-person facts**, such as the last check-in and the shift records. Comments on the goal's
  Initiative, with nothing kept under `.guild/`.
- **Human review.** A finished project waits as the Linear Project status `In Review`, which the
  workspace must have (Settings, Projects, Project statuses, add 'In Review' in the In Progress group).
  The guild never moves a project out of it. The owner marks it done by setting Completed, or sends it
  back by setting In Progress and writing a Project comment that starts with `Send back:` and gives the
  reason. A move to `In Review` and back was seen once in one team of a real workspace, on a closed list of objects that the owner can remove (section 10).

## 5. What is convention, not guarantee

| Convention | Why nothing enforces it | What catches it |
|---|---|---|
| Only the orchestrator moves a project, requirement or issue status. A builder moves only its own plans. | SQL has no identity. `guild_state.actor` is a label. | the event feed names the actor |
| Plans run together have separate files | `files` is a promise the strategist and orchestrator make | the shift's collision stop |
| No dependency cycles | tursodb has no `WITH RECURSIVE` | `v_plans_blocked` shows the stall |
| Capability spelling | a misspelling inserts fine | `v_projects_to_propose` waits for a capability, and the roster check |
| The approval is the user's | `approved_by` is a column anyone can write | check-in only writes `user` after the user's answer |
| The reviewer is independent in fact | the name is what is checked | the trigger, and a fresh agent per review |
| A project fits one agent | it is a size judgment | the project manager and strategist (`TOO BIG`) |

## 6. Engine notes (tursodb)

No `WITH RECURSIVE`, no FTS5. STRICT tables accept `INTEGER` and `TEXT`. The stdin splitter ends a
statement at a `;` that ends a line, even inside a string, so free text crosses as
`CAST(x'<hex>' AS TEXT)`. `PRAGMA foreign_keys` is per connection. Details:
`skills/warehouse/references/tursodb-gotchas.md`.

## 7. Applying the schema

```bash
export PATH="$HOME/.turso:$PATH"
tursodb .guild/guild.db < schema.sql
```

Idempotent: tables are `IF NOT EXISTS`, views and triggers are dropped and recreated, seed rows are
guarded. **Version 11 was a fresh start.** A board below version 11 is archived, never converted.
A board at version 11 is upgraded to 12 by `skills/check-in/scripts/upgrade-11-to-12.sh`, which backs it up
first (see [`migration-v11-2.md`](./migration-v11-2.md)). Never apply `schema.sql` to a version 11 board
before that upgrade.

## 8. File layout

```
plugins/guild/
├── .mcp.json               # two MCP servers: kumiai and linear
├── schema.sql              # THE TOOL (local board only), with the rules in its header
├── agents/                 # the roster, and only agent files: Claude Code loads every .md here, subfolders too.
│                           # Frontmatter (name, model, capabilities, serial) IS the roster
├── skills/
│   ├── warehouse/          # the guide to the board. Every member loads this first
│   │   ├── references/linear.md      # the Linear guide: keys, tool split, status words, recipes
│   │   └── scripts/                  # linear_board.py (the helper), linear-setup-check.py, linear-recipe-check.py
│   ├── check-in/           # the orchestrator, with dispatch-prompts.md, board-sql.md and board-linear.md
│   ├── shift/  new-goal/  brief/  dashboard/  validate/
│   ├── review-lenses/      # the reviewer's procedure and six lenses
│   ├── release/  comprehensive-review/  verify-and-fix/  create-workflow/
│   ├── best-practices/     # craft pages, one per agent, and the strategist's assurance and recruiting pages
│   └── svelte-*/           # specialist reference skills
├── docs/                   # this file, expectations.md, expectations-fixtures.md, expectations-linear.md, and the migration notes: migration-v11.md, migration-v11-2.md, migration-v11-3.md, migration-v11-4.md, migration-v11-5.md, migration-v11-6.md
└── evals/                  # trigger, behaviour and board checks; board/schema-check.sh and upgrade-check.sh are free; linear/ holds the free Linear tests
```

The board, in a repository:

```
.guild/
├── config.yaml     # committed: version and backend
├── guild.db        # gitignored: THE BOARD. Not derived, not rebuildable
├── guild.v11.db    # gitignored: the backup the 11 to 12 upgrade makes, only on an upgraded board
└── dashboard.html  # gitignored, regenerated wholesale
```

`guild.db` is gitignored because a binary file is a bad thing to merge, so the board is
machine-local. What git carries is `config.yaml`, the docs and the repository's `CHANGELOG.md`.

On Linear the only guild state file is `.guild/config.yaml`. There is no `guild.db`: Linear is the record.
The small files that check-in and the dashboard also write are named in
[`migration-v11-6.md`](./migration-v11-6.md).

## 9. Validation

There is little code to unit-test: the rules are CHECKs, views, triggers and prose that members
read. What fails is a member reading the process and doing something adjacent. So every
expectation in `expectations.md` is a SQL assertion that returns zero rows when the board is
healthy and the offending rows when not, and `guild:validate` runs them.
`evals/board/schema-check.sh` walks one project through its whole life on a scratch board and
tries to break each rule. `evals/board/upgrade-check.sh` upgrades seeded version 11, version 12 and version 13
boards and checks what is kept and what is removed, and `evals/board/issue-close-check.sh` checks that
a cancel closes the issues of the cancelled work and how an issue is closed and reopened by hand. All
are free.

**On Linear** the rules are verified by the unit tests of the helper script and of the written model,
which use mocked rows and mocked answers. From `plugins/guild`:

```bash
python3 -I -m unittest discover -s evals/linear -p 'test_*.py' -t evals/linear
bash evals/linear/check.sh      # every free Linear check, in one run
```

`expectations-linear.md` is covered by the same tests (`test_expectations_linear.py` fails the day the
page and the script disagree). No test calls Linear or Orca. **No end-to-end (browser) test exists, and
none is planned.**

## 10. Status

Established: the schema applies twice without error, and `schema-check.sh` proves each rule holds
and each refusal fires. Not established: no real project of the owner has run through the version 14
schema end to end. The model-driven evals in `evals/` cost money and were run once for this release, on scratch projects, with the owner's permission: `claude plugin eval` passed 9 of 9 (8.01 USD), and `evals/board/run.sh` scored approvals 7/9, execute 14/17 and shift 19/23, with failures not caused by this change (see the log of PLAN-008). The
Kumiai backend returns in 11.1 as a second door to the same board (contract 4.x, gate on the major version 4): the tools
enforce the same rules in Postgres, and the model-driven evals have not run against it.

**The Linear backend (plugin 11.6.0).** What is established, and what is not, as of 2026-12-10:

- **Established by free tests.** The unit suite of `evals/linear/` runs 1273 tests, 662 of them on the
  helper script. The mocked integration tests run 93 and the life walk of one project from draft to
  done and to waiting for human review runs 35. The runner `evals/linear/check.sh` ran 15 checks and
  all 15 passed (it also runs the agent-file check, the recipe check with 0 defects and 4 warnings,
  the static trigger check and three guards). These tests use mocked answers, call neither Linear nor
  Orca, and write nothing. They prove that the pages, the tables and the helper script agree with each
  other. They do not prove that Orca or Linear answer the way the stub does.
- **Established by one real run.** On 2026-12-10 one run wrote to one team of a real workspace, on a
  closed list of objects that the owner can remove, and on nothing else. It settled the names, arguments and answer shapes of the Linear MCP
  tools it called (Projects, Initiatives, comments, status updates, labels), that Initiatives exist
  there, and that the Project status `In Review` exists there (type started): one Project was moved to
  it and back to In Progress, and each state was read back. A second run moved the same Project through
  Planned, Completed and Canceled and the Initiative through all five of its statuses, and read each one back.
  The report is
  `evals/linear/sandbox-report.md` and the facts are in `evals/linear/open-facts.md`.
- **Not established.** The Linear
  Documents (the librarian's recipes), `get_user`, the size limit of a Project description and the label
  fallback for a workspace with no Initiatives were not tried. Every `orca linear` step is untested
  against a real Linear, because Orca for Linear was not connected in the run: those steps ran only
  against a stub. Whether a cancelled goal should also get the Initiative status Canceled is an open
  owner decision (an Initiative does have that status).
- **No real project of the owner has run on Linear end to end.** No paid eval was run for the Linear
  backend, and no end-to-end test exists. Review findings and owner decisions of the Linear projects
  are open as issues on the board.
- **Local board and Kumiai.** Nothing in them changed in 11.6.0: `schema.sql` is the 11.5.0 file.
