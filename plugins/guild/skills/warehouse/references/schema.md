# The warehouse, room by room

**Contents**

- Bookkeeping
- Direction and work
- Records
- The library
- Views that must always be empty

Schema version 14. The file is `${CLAUDE_PLUGIN_ROOT}/schema.sql`. It is the source of truth:
this page says what each table is for and what the database promises.

```
goal -> project -> requirement -> plan
                       |             |
                  issue (always tied to a project)     plan_capability, plan_dependency
project -> doc -> doc_tag, doc_edge, doc_revision      plan_log
```

The user approves a **project** once, with its requirements and plans together. Plans have no
approval and no agent pin.

---

## Bookkeeping

- `schema_version` has one row. A board at 13 is upgraded to 14 by
  `${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/upgrade-13-to-14.sh` (see `${CLAUDE_PLUGIN_ROOT}/docs/migration-v11-5.md`), a board at 12 is
  upgraded to 13 by `${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/upgrade-12-to-13.sh` (see `${CLAUDE_PLUGIN_ROOT}/docs/migration-v11-3.md`) and
  then to 14, and a board at 11 is upgraded to 12 by hand with
  `${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/upgrade-11-to-12.sh` (see `${CLAUDE_PLUGIN_ROOT}/docs/migration-v11-2.md`) and then to 13 and
  14. A board below 11 is archived and started again. Never apply `schema.sql` to a version 12 or 13
  board before the upgrade.
- `guild_state` holds `last-checkin` (when the last session started, `'null'` before the first)
  and `actor` (who is writing now). Every trigger copies `actor` into `event.actor`. It is a
  label. Nothing checks it. A cancel also writes the key `cancel` for a moment (see Cancelled
  work). A board that went through an upgrade also has `upgrade-v12` or `upgrade-v13`, a JSON
  record the upgrade wrote (G11 reads the `event_gap` of `upgrade-v12`).

## Direction and work

| Table | What it is for |
|---|---|
| `goal` | What the user wants. `success_criteria` says how to tell, and may not be empty. `auto_close` is 1 (the board closes the goal when its work is finished) or 0 (a standing goal that only the owner closes). Status: see Statuses. |
| `project` | A piece one agent can build in its context. It is the unit of approval, execution and review. |
| `requirement` | One thing a project must do, with acceptance criteria in `body`. |
| `plan` | How part of a requirement is built. `kind` is `build` or `fix`. `files` is a JSON array of paths. `claimed_by` is the agent that ran it. |
| `plan_capability` | What a plan needs: `(plan_id, capability)`. Matched by equality with `capabilities:` in agent files. |
| `project_dependency`, `plan_dependency` | "A depends on B". Direct links only. Projects order projects, plans order plans in one project. |
| `plan_log` | Notes from the agent running a plan. A stopped run resumes from this log. |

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

A row is **live** when its status is not `done` and not `cancelled`.

An issue is never cancelled itself. **A cancel of its project, requirement or plan closes it** as
`wontfix` (the local board since schema 14, Kumiai from contract 4.2.0), and a reopen of that work
reopens no issue. `board-sql.md` § *Close or reopen an issue* is the one way to close one by hand
and to take one back.

**Kumiai only (4.1 or later).** The project list above is the list of the local board, at schema 14.
A Kumiai 4.1 or later server also has the project status `for-human-review` (`kumiai.md` 3.5): a
project that is done, reviewed and documented and waits for a person to review and merge its pull
request. It is **not done, not ready, not in `v_projects_to_review` or `v_projects_to_document`,
and not lost**. The local board has none of it: no status, no `pull_request_url` column, no
`sent-back` event, no `v_projects_for_human_review` view, no `projects_for_review` column in
`v_goal_progress`, no `projects_for_human_review` fact in `v_brief`, and no `for-human-review-unsound`
breach. The local schema is 13 and no schema 14 exists, so a local project ends `done`. Cancel is
allowed from `for-human-review` on Kumiai, with a reason.

A project goes `draft` (being written), `proposed` (waiting for the user), `approved`,
`in-progress`, `done`. Columns that go with it:

- `approved_by`, `approved_at`: `user` in a check-in, `orchestrator` in a shift. A cancelled
  project may have none.
- `shape`: `single`, `parallel` or `workflow`. Set by the orchestrator when the run starts.
- `reviewed_by`, `reviewed_at`, `review_rounds`: the review after `done`. The reviewer is never an
  agent that built a plan in the project.
- `documented_at`: the documentation after the review.

### Cancelled work

Work that will not be built is **cancelled**, with a reason. It is never renamed and never left
open. The history stays.

- **How.** Write the reason, then move the status. The reason crosses as the `guild_state` key
  `cancel`, `json_object('key', '<ROW-ID>', 'reason', CAST(x'<hex>' AS TEXT))`, written in the same
  script just before the `UPDATE`. `board-sql.md` has the recipe. The reason is 1 to 500
  characters after trimming (spaces, tabs, line breaks and the other Unicode spaces, such as the
  no-break space), with no NUL character. A missing, blank, long or NUL reason, or a key
  for another row, refuses the cancel and nothing changes. The board deletes the key when the cancel
  happens. A cancel that changes no row (a done or cancelled row, a refused reason) leaves it
  behind, so the caller deletes it in the same script (`DELETE FROM guild_state WHERE key =
  'cancel';`) and writes a new reason before the next cancel.
- **Which rows.** A `done` row cannot be cancelled and a cancelled row cannot be cancelled again.
  A running plan can be cancelled and keeps its claim.
- **Never insert a row as `cancelled`.** The board accepts it, but the row has no reason and no
  `cancelled` event. Create the row live, then cancel it. `guild:validate` reports such a row
  (`cancelled-no-event`).
- **Cascade.** Cancelling a goal cancels its projects that are not done or cancelled, and what is
  below them. A project cancels its requirements and plans, a requirement its plans. Done children
  stay done.
- **The event.** Every row that becomes cancelled gets one `cancelled` event after its `moved`
  event. The payload is `{reason, from}`. The row cancelled directly adds `cascaded` (the count by
  level, zero counts left out). A row cancelled with it adds `by` (the id of the row cancelled
  directly). Only the board's triggers write it. The reason of a row is the reason of its latest
  `cancelled` event.
- **Reopen.** A cancelled goal, requirement or plan moves only to `open`, a cancelled project only
  to `draft`. A done goal may also move to `open`. A reopen is refused while the parent is cancelled
  or done, and the message names the parent to reopen first. A reopened plan loses its claim and its
  times. A reopened project loses `approved_by`, `approved_at`, `reviewed_by`, `reviewed_at` and
  `documented_at`, so it needs approval again. A reopened goal keeps its `auto_close`, and ends
  `open`, or `in-progress` when a project of it runs or is done. A reopen reopens nothing below the
  row. A goal that is `in-progress` never moves back to `open`.
- **A cancelled parent takes no live child.** A live project cannot be created or moved under a
  cancelled goal, a live requirement under a cancelled project, a live plan under a cancelled
  requirement or a requirement of a cancelled project. Done and cancelled children may sit there.
- **A cancelled dependency still blocks.** A plan cannot start while a plan it depends on, or a
  project its project depends on, is cancelled. `v_unfinished_deps` lists it with `dep_status`
  `cancelled`. Remove the dependency or reopen the row.
- **Counts.** Progress and the roll-up leave cancelled work out. The progress views show it in
  their own column: `plans_cancelled`, `requirements_cancelled`, `projects_cancelled`.
- **On Kumiai** the rules are the same. The reason is the `reason` argument of the `update_*` call
  instead of the `guild_state` key `cancel` (`kumiai.md` 4.24 and 4.25).

### Roll-up

Triggers move the parents. A plan going `in-progress` starts its requirement, then its approved
project, then its goal. A requirement is `done` when at least one plan is done and every plan is
done or cancelled. A project is `done` by the same rule over its requirements. Children that are
all cancelled finish nothing, and a roll-up never cancels a row or moves a cancelled one. A
requirement reopened from `cancelled` runs the check once.

### A goal closes itself

A goal is **complete** when it has at least one done project, every project is done or cancelled,
and every done project is documented (`documented_at`). A goal whose projects are all cancelled,
and a goal with no project, are not complete. When a project becomes `done` or `cancelled`, or gets
`documented_at`, the board moves a complete goal with `auto_close` 1 to `done`. A goal with
`auto_close` 0 is a standing goal: the board never closes it, and `v_goals_complete` still lists it
(its `auto_close` is the last column) so a person can close it by hand. Setting `auto_close` changes
no status and writes no event. The owner can close any goal by hand and reopen it. On Kumiai the
switch is the boolean `auto_close` of `create_goal` and `update_goal` (`kumiai.md` 4.26).

### A plan that fails

It stays `in-progress`. The orchestrator files an issue with `source = 'execution'` naming the
plan, and `v_plans_stuck` shows it. When the issue is resolved the plan goes back to `open`, or
to `done` if a fix covered it.

### A requirement that is wrong

A builder files an issue with `source = 'requirement'`. The orchestrator stops the run, sets
running plans back to `open`, and moves the project to `proposed`. The user approves again, and
the new approval answers the issue.

## Records

| Table | What it is for |
|---|---|
| `issue` | Every known problem, always tied to a project. `source` is `review`, `execution`, `discovered`, `requirement` or `user`. Status `open`, `in-progress`, `done`, `wontfix`. `fix_plan_id` names the `fix` plan. `fix_ref` is a commit, a pull request, or `user approved`. |
| `event` | The history. Triggers write it. Never edit or delete it. |

## The library

| Table | What it is for |
|---|---|
| `doc` | A node. `slug` is the key. `kind`: `business`, `technical`, `decision`, `research`, `runbook`, `reference`. `status`: `draft`, `current`, `superseded`, `rejected`. `project_id` is the project it documents, and may be empty. |
| `doc_tag` | Keywords. Lowercase letters, digits and `-`. Two docs that share a tag are related before anyone links them (`v_doc_related`). |
| `doc_edge` | A typed link `from --rel--> to`. `rel`: `relates-to`, `refines`, `depends-on`, `supersedes`, `contradicts`. |
| `doc_revision` | The body before each change. A trigger writes it. No foreign key, so history survives a deleted doc. |

A superseded or rejected doc stays, because it is how a reader learns why things changed. A doc
is hidden from `v_doc_current` when it is superseded or rejected, or when a current doc
supersedes it.

---

# What the database enforces

| Rule | How |
|---|---|
| Statuses and enum words are from a fixed list | `CHECK` |
| Priority is 1 to 5 | `CHECK` |
| `success_criteria` is not empty | `CHECK` |
| An approved, started or done project has `approved_by` and `approved_at` (a cancelled project may have none) | `CHECK` |
| `auto_close` is 0 or 1 | `CHECK` |
| A review has both a reviewer and a time. A documentation time needs a review time | `CHECK` |
| An `execution` issue names a plan. A `requirement` issue names a requirement | `CHECK` |
| A `done` issue has `fix_plan_id` or a `fix_ref` | `CHECK` |
| A capability and a tag use lowercase letters, digits and `-` | `CHECK` |
| `files` is a JSON array | `CHECK` |
| No dependency on itself. No doc linked to itself | `CHECK` |
| Every parent, dependency and edge end exists, when `foreign_keys` is on | `REFERENCES` |
| A plan cannot leave `open` unless its project is approved or in progress (a move to `cancelled` is allowed) | trigger refuses it |
| A cancel needs a valid reason, and a done or cancelled row cannot be cancelled | trigger refuses it |
| A cancelled row moves only to its reopen word, and not while its parent is cancelled or done | trigger refuses it |
| A cancelled parent takes no live child. A plan cannot start on a cancelled dependency | trigger refuses it |
| A goal in progress cannot move back to `open` | trigger refuses it |
| A cancel cascades and writes the `cancelled` event. A complete goal with `auto_close` 1 closes | triggers |
| A reviewer cannot review a project it built a plan for | trigger refuses it |
| Status rolls up from plan to requirement and project, and a project closes its goal | triggers |
| `updated_at` is stamped when a writer did not set it | triggers |
| Every meaningful change writes an `event` | triggers |
| An old doc body is saved to `doc_revision` | trigger |

`foreign_keys` is per connection and starts off. Put `PRAGMA foreign_keys = ON;` first in every
script that writes.

# What is NOT enforced

1. **Who moves a status.** SQL has no identity. By agreement a builder moves only its own plan,
   and the orchestrator moves everything else.
2. **Loops in dependencies.** A depends on A is refused, but A to B to A is not. The plans in the
   loop wait forever. Look at `v_plans_blocked`.
3. **Plans that run together touching different files.** `files` is a list. The orchestrator
   checks it. Nothing here does.
4. **Capability spelling.** A misspelled capability inserts and matches nobody. The orchestrator
   checks the roster covers it before proposing.
5. **Real approval.** `approved_by` is a column anyone can write.
6. **Issue consistency.** `v_issue_mismatch` lists issues whose requirement or plan is not under
   the issue's project. It must be empty.
7. **Edges to docs that are not current.** A link to a draft or rejected doc is allowed.
8. **The roster.** Agent capabilities live in the agent files, not here.

## Views that must always be empty

`v_issue_mismatch`, `v_review_conflicts`, `v_plans_out_of_turn`.

A done plan of a project that was approved before and then reopened or sent back to draft is not
listed in `v_plans_out_of_turn`: the old `approved` event shows it was built in turn. A running plan
there, or any plan past `open` in a project nobody approved, is still listed.

---

# The views, and the question each answers

| Question | View |
|---|---|
| Which goals have no live project? | `v_goals_without_projects` |
| Which draft projects have no live requirement? | `v_projects_without_requirements` |
| Which requirements have no live plan? | `v_requirements_without_plans` |
| Which plans name no capability? | `v_plans_without_capabilities` |
| Which drafts are fully written and can be proposed? | `v_projects_to_propose` |
| What waits for the user, and did a run stop? | `v_projects_proposed` |
| Which approved or running projects may be built now? | `v_projects_ready` |
| Which plans can start? | `v_plans_ready` |
| Which open plans wait, and on what? | `v_plans_blocked`, `v_plan_waits` |
| Which plans are running? Which failed? | `v_plans_running`, `v_plans_stuck` |
| Which dependencies are not done? | `v_unfinished_deps` |
| Which done projects need a review? A documentation? | `v_projects_to_review`, `v_projects_to_document` |
| Which goals are complete? (A person closes those with `auto_close` 0.) | `v_goals_complete` |
| How far along is it, and how much was cancelled? | `v_goal_progress`, `v_project_progress`, `v_requirement_progress` |
| What is the reason waiting to be used by a cancel? | `v_cancel_request` |
| Which issues are open? Which need a fix plan? | `v_open_issues`, `v_issues_without_fix` |
| Which docs are live, related, tagged, linked? | `v_doc_current`, `v_doc_related`, `v_doc_tags`, `v_doc_neighbors` |
| What happened lately? | `v_recent_activity` |
| The whole board in one list | `v_brief` (the number of facts is stated in one place: the comment above it in `schema.sql`) |

All the "without", dispatch, proposal and "open" views leave cancelled work out. The progress
views keep their old columns and append `plans_cancelled`, `requirements_cancelled` and
`projects_cancelled`. On Kumiai 4.x the same views hold the same rules (`kumiai.md`); 4.1 and later
add the status `for-human-review` and the reads that go with it, which the local schema does not
have (`kumiai.md` 3.4 and 3.5).

**The difference, in plain words.** On a local board the guild finishes a reviewed and documented
project as `done`, and so it does on a Kumiai 4.0.0 server. Only on a Kumiai server of contract 4.1 or
later does it finish the project as `for-human-review`, to wait for its owner to Mark done or Send
back. The local board has no schema 14 and gets no such status, because the status is for Kumiai
projects only. Nothing needs upgrading: see `${CLAUDE_PLUGIN_ROOT}/docs/migration-v11-4.md`.
