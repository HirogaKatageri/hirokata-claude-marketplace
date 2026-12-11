# The warehouse, room by room

**Contents**

- Bookkeeping
- Direction and work
- Records
- The library
- Views that must always be empty

Schema version 14. The source of truth is `${CLAUDE_PLUGIN_ROOT}/schema.sql`. The chain is goal,
project, requirement, plan. An issue always belongs to a project. The user approves a **project**
once, with its requirements and plans. Plans have no approval and no agent pin.

---

## Bookkeeping

- `schema_version`, one row. Upgrades are scripts in `${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/`:
  13 to 14 `upgrade-13-to-14.sh` (`docs/migration-v11-5.md`), 12 to 13 `upgrade-12-to-13.sh`
  (`docs/migration-v11-3.md`), 11 to 12 by hand with `upgrade-11-to-12.sh`
  (`docs/migration-v11-2.md`), each followed by the next. Below 11: archive and start again. Never
  apply `schema.sql` to a version 12 or 13 board before the upgrade.
- `guild_state`: `last-checkin` (last session start, `'null'` before the first), `actor` (a label
  every trigger copies into `event.actor`, nothing checks it), the short-lived requests `cancel`,
  `close` and `reopen`, and `upgrade-v12`, `upgrade-v13`, `upgrade-v14` (records an upgrade wrote:
  G11 reads `event_gap` of `upgrade-v12`). Never write `close-on-upgrade`.

## Direction and work

| Table | What it is for |
|---|---|
| `goal` | What the user wants. `success_criteria` says how to tell. `auto_close` 1: the board closes it when done. 0: a standing goal only the owner closes |
| `project` | A piece one agent can build in its context: the unit of approval, execution and review |
| `requirement` | One thing a project must do, acceptance criteria in `body` |
| `plan` | How part of a requirement is built. `kind` `build` or `fix`. `files` a JSON array of paths. `claimed_by` the agent that ran it |
| `plan_capability` | What a plan needs, matched by equality with `capabilities:` in agent files |
| `project_dependency`, `plan_dependency` | "A depends on B", direct links only. Plans order plans in one project |
| `plan_log` | Notes from the agent running a plan. A stopped run resumes from it |

### Statuses

THIS IS THE ONE LIST of statuses. Other pages point here. A new status is added here and in the
`CHECK` of that table in `schema.sql` (search the file for "STATUS LIST").

| Level | Statuses | Cancel allowed from | Reopen word |
|---|---|---|---|
| goal | `open`, `in-progress`, `done`, `cancelled` | `open`, `in-progress` | `open` (also from `done`) |
| project | `draft`, `proposed`, `approved`, `in-progress`, `done`, `cancelled` | `draft`, `proposed`, `approved`, `in-progress` | `draft` |
| requirement | `open`, `in-progress`, `done`, `cancelled` | `open`, `in-progress` | `open` |
| plan | `open`, `in-progress`, `done`, `cancelled` | `open`, `in-progress` | `open` |
| issue | `open`, `in-progress`, `done`, `wontfix` | not cancelled | none |

A row is **live** when it is not `done` and not `cancelled`. An issue is never cancelled: **a
cancel of its project, requirement or plan closes it** as `wontfix` (local since schema 14, Kumiai
from contract 4.2.0), and reopening the work reopens no issue. `board-sql.md` § *Close or reopen an
issue* is the one way to close or take back an issue by hand.

**Kumiai only (4.1 or later)** has the project status `for-human-review` (`kumiai.md` 3.4, 3.5):
done, reviewed and documented, waiting for a person to merge the pull request. It is not done, not
ready, not in `v_projects_to_review` or `v_projects_to_document`, and can be cancelled with a
reason. The local board has no such status, column, event, view, progress column, brief fact or
breach: a local project ends `done`, as on Kumiai 4.0.0 (`docs/migration-v11-4.md`).

Project columns: `approved_by`, `approved_at` (`user` in check-in, `orchestrator` in shift, may be
empty on a cancelled project). `shape` (`single`, `parallel`, `workflow`, set when the run starts).
`reviewed_by`, `reviewed_at`, `review_rounds` (the review after `done`, by an agent that built no
plan there). `documented_at` (after the review).

### Cancelled work

Work that will not be built is **cancelled** with a reason, never renamed or left open.

- **How.** In one script: write `guild_state` key `cancel` =
  `json_object('key', '<ROW-ID>', 'reason', <hex>)`, then the `UPDATE` to `cancelled`, then delete
  the key. Steps in `board-sql.md` (*Cancel work*). The board deletes the key on success. A cancel
  that changes no row leaves it, so always delete it.
- **Reason.** 1 to 500 characters after trimming spaces, tabs, line breaks and other Unicode
  spaces (such as the no-break space), no NUL. A missing, blank, long or NUL reason, or a key for
  another row, refuses the cancel.
- **Which rows.** Not `done`, not already `cancelled`. A running plan keeps its claim.
- **Never insert a row as `cancelled`.** It would have no reason and no event. Create it live,
  then cancel. `guild:validate` reports it (`cancelled-no-event`).
- **Cascade.** A goal cancels its projects that are not done, and all below. A project cancels its
  requirements and plans, a requirement its plans. Done children stay done. Open and in-progress
  issues of the cancelled work close (`board-sql.md` § *Cancel work*).
- **Event.** Each cancelled row gets one `cancelled` event after its `moved` event, payload
  `{reason, from}`, plus `cascaded` (counts by level, zeros left out) on the direct row and `by`
  (the direct row) on the others. Only triggers write it. A row's reason is that of its latest
  `cancelled` event.
- **Reopen.** Only to the reopen word, and not while the parent is cancelled or done (the message
  names the parent). A reopened plan loses its claim and times. A reopened project loses
  `approved_by`, `approved_at`, `reviewed_by`, `reviewed_at`, `documented_at`, so needs approval
  again. A reopened goal keeps `auto_close` and ends `open`, or `in-progress` when a project of it
  runs or is done. Nothing below the row reopens. A goal `in-progress` never moves back to `open`.
- **No live child under a cancelled parent,** by insert or by move: no live project under a
  cancelled goal, requirement under a cancelled project, plan under a cancelled requirement or a
  requirement of a cancelled project. Done and cancelled children may sit there.
- **A cancelled dependency still blocks** a plan from starting, at plan or project level
  (`v_unfinished_deps`, `dep_status` `cancelled`). Remove the dependency or reopen the row.
- **Counts.** Progress and roll-up leave cancelled work out. Progress views show it in
  `plans_cancelled`, `requirements_cancelled`, `projects_cancelled`.
- **On Kumiai** the rules are the same, with the `reason` argument of `update_*` (`kumiai.md` 4.24,
  4.25).

### Roll-up

A plan going `in-progress` starts its requirement, then its approved project, then its goal. A
requirement is `done` when at least one plan is done and every plan is done or cancelled. A project
is `done` by the same rule over its requirements. All-cancelled children finish nothing. A roll-up
never cancels a row or moves a cancelled one. A requirement reopened from `cancelled` runs the
check once.

### A goal closes itself

**Complete** means at least one done project, every project done or cancelled, and every done
project documented. When a project becomes `done` or `cancelled`, or gets `documented_at`, the board
closes a complete goal with `auto_close` 1. With `auto_close` 0 it never does, and
`v_goals_complete` still lists the goal (`auto_close` is its last column) for a person. Setting
`auto_close` changes no status and writes no event. The owner may close any goal by hand and reopen
it. On Kumiai: the boolean `auto_close` of `create_goal` and `update_goal` (`kumiai.md` 4.26).

### A plan that fails

It stays `in-progress`. The orchestrator files an `execution` issue naming it, and `v_plans_stuck`
shows it. When the issue is resolved the plan goes back to `open`, or to `done` if a fix covered it.

### A requirement that is wrong

A builder files a `requirement` issue. The orchestrator resets running plans to `open` and moves
the project to `proposed`. The user's new approval answers the issue.

## Records

| Table | What it is for |
|---|---|
| `issue` | Every known problem, tied to a project. `source`: `review`, `execution`, `discovered`, `requirement`, `user`. `severity`: `critical`, `major`, `minor`, `nit`. `fix_plan_id` names the `fix` plan. `fix_ref` is a commit, a pull request, or `user approved` |
| `event` | The history, written by triggers. Never edit or delete it |

## The library

| Table | What it is for |
|---|---|
| `doc` | A node keyed by `slug`. `kind`: `business`, `technical`, `decision`, `research`, `runbook`, `reference`. `status`: `draft`, `current`, `superseded`, `rejected`. `project_id` may be empty |
| `doc_tag` | Keywords. Docs sharing a tag are related before anyone links them |
| `doc_edge` | `from --rel--> to`. `rel`: `relates-to`, `refines`, `depends-on`, `supersedes`, `contradicts` |
| `doc_revision` | The body before each change, by trigger. No foreign key, so history survives |

Superseded and rejected docs stay: they show why things changed. `v_doc_current` hides them, and
any doc a current doc supersedes.

---

# What the database enforces

| Rule | By |
|---|---|
| Statuses and enum words from a fixed list. Priority 1 to 5. `auto_close` 0 or 1. `success_criteria` not empty. `files` a JSON array | `CHECK` |
| An approved, started or done project has `approved_by` and `approved_at` | `CHECK` |
| A review has reviewer and time. A documentation time needs a review time | `CHECK` |
| `execution` issue names a plan, `requirement` issue a requirement. `done` issue has `fix_plan_id` or `fix_ref` | `CHECK` |
| Capabilities and tags: lowercase letters, digits, `-` | `CHECK` |
| No self dependency, no self link | `CHECK` |
| Parents, dependencies and edge ends exist, when `foreign_keys` is on | `REFERENCES` |
| A plan leaves `open` (except to `cancelled`) only in an approved or in-progress project | `trg_plan_needs_approved_project` |
| Cancel reason and source rows | `trg_*_cancel_reason`, `trg_*_cancel_source` |
| Reopen word and parent | `trg_*_reopen_word`, `trg_*_reopen_parent` |
| No live child under a cancelled parent. No start on a cancelled dependency | `trg_*_live_child_*`, `trg_plan_cancelled_dependency` |
| A goal in progress never moves back to `open` | `trg_goal_not_back_to_open` |
| Independent reviewer | `trg_project_reviewer_independent` |
| Issue close and reopen by hand | `trg_issue_close_*`, `trg_issue_reopen_*` |
| Cascade, issue closing, roll-up, goal closing, `updated_at`, `event` rows, `doc_revision` | triggers |

`foreign_keys` is per connection and starts off: `PRAGMA foreign_keys = ON;` first in every writing
script.

# What is NOT enforced

1. **Who moves a status.** SQL has no identity. A builder moves only its own plan.
2. **Dependency loops.** A to B to A is not refused. Look at `v_plans_blocked`.
3. **Parallel plans touching the same files.** The orchestrator checks `files`.
4. **Capability spelling.** A misspelling matches nobody. The orchestrator checks the roster
   covers it before proposing.
5. **Real approval.** Anyone can write `approved_by`.
6. **Issue consistency.** `v_issue_mismatch` must be empty.
7. **Edges to docs that are not current** are allowed.
8. **The roster** lives in the agent files.

## Views that must always be empty

`v_issue_mismatch`, `v_review_conflicts`, `v_plans_out_of_turn`. The last does not list a done plan
of a project approved before and then reopened or sent back to draft. A running plan there, or a
plan past `open` in a project nobody approved, is listed.

---

# The views, and the question each answers

| Question | View |
|---|---|
| What still needs writing? | `v_goals_without_projects`, `v_projects_without_requirements` (drafts), `v_requirements_without_plans`, `v_plans_without_capabilities` |
| Which drafts can be proposed? | `v_projects_to_propose` |
| What waits for the user, and did a run stop? | `v_projects_proposed` |
| Which projects may be built now? | `v_projects_ready` |
| Which plans can start, wait, run, failed? | `v_plans_ready`, `v_plans_blocked`, `v_plan_waits`, `v_plans_running`, `v_plans_stuck` |
| Which dependencies are not done? | `v_unfinished_deps` |
| What needs review, documentation? | `v_projects_to_review`, `v_projects_to_document` |
| Which goals are complete? | `v_goals_complete` |
| How far along, how much cancelled? | `v_goal_progress`, `v_project_progress`, `v_requirement_progress` |
| Which request is waiting? | `v_cancel_request`, `v_close_request`, `v_reopen_request` |
| Which issues are open, need a fix, sit on cancelled work? | `v_open_issues`, `v_issues_without_fix`, `v_issue_cancelled_row` |
| Which docs are live, related, tagged, linked? | `v_doc_current`, `v_doc_related`, `v_doc_tags`, `v_doc_neighbors` |
| What happened lately? | `v_recent_activity` |
| The whole board | `v_brief` (its fact count is in the comment above it in `schema.sql`) |

The "without", dispatch, proposal and "open" views leave cancelled work out. On Kumiai 4.x the same
views hold the same rules (`kumiai.md`).
