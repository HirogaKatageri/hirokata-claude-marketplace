# Board SQL for the orchestrator

**Contents**

- Next id
- Read back
- Project card
- Propose, approve, send back
- Start a run
- Reset a plan
- File an issue
- Requirement stop
- Link a fix plan
- Review scope
- Filing the merged findings
- Close a review
- Reopen for fixes
- Close the documentation
- Cancel work
- Bring cancelled work back
- Close or reopen an issue
- Standing goal

The writes check-in and shift make on a local board: table, columns and guard. You write the SQL,
following the warehouse's `references/tursodb-gotchas.md`. Every script starts with
`PRAGMA foreign_keys = ON;` and sets `guild_state` key `actor` to `orchestrator`. **now** is
`strftime('%Y-%m-%dT%H:%M:%SZ', 'now')`. **hex** is free text as `CAST(x'<hex>' AS TEXT)`, never a
quoted string. Each move is guarded by the "From" status and ends with `RETURNING`: zero rows back
means nothing changed.

## Next id

`<PREFIX>-` + `printf('%03d', …)` of the highest number after the `-` in the table, plus 1.
Prefixes `ISSUE-`, `GOAL-`, `PROJ-`, `REQ-`, `PLAN-`.

## Read back

After an agent reports, before you believe it: `project` by `goal_id` (`id`, `status`, `title`),
`requirement` by `project_id` (`id`, `title`), and the project's plans (`id`, `requirement_id`,
`kind`, `title`) with their `plan_capability` rows joined by `+`.

## Project card

What Step 3 shows, one `json_object` per row: the project with its goal id and title, `body` and
`project_dependency`. Its requirements (`id`, `title`, `body` as acceptance). Its plans
(`id`, `requirement_id`, `title`, capabilities, `files`, `plan_dependency`). Order requirements and
plans by `priority`, `created_at`, `id`. For a project back from a stopped run, also its
`requirement` issues that are `open` or `in-progress`. Show only the first paragraph of each plan
body, everything when the user asks to see a plan.

## Propose, approve, send back

| Action | Table | Set | From |
|---|---|---|---|
| Propose (fully written, roster checked) | `project` | `status = 'proposed'` | `draft` |
| Approve | `project` | `status = 'approved'`, `approved_by` (`user` in check-in, `orchestrator` in shift), `approved_at = now` | `proposed` |
| The approval answers stop issues | `issue` | `status = 'done'`, `fix_ref = 'user approved'` | the project's `requirement` issues, `open` or `in-progress` |
| Request changes | `project` | `status = 'draft'` | `proposed` |

Requirement changes go to the project-manager, plan changes to the strategist. A project back in
`draft` needs a plan under every requirement and a capability on every plan before it is proposed
again.

## Start a run

`project.shape` = `single`, `parallel` or `workflow`, from `approved` or `in-progress`. The
builders then move their own plans.

## Reset a plan

`plan`: `status = 'open'`, `claimed_by` and `started_at` NULL, only from `in-progress` (a plan
nobody is running).

## File an issue

When a plan fails, insert into `issue` with `SELECT … FROM plan JOIN requirement` on the plan id,
so a wrong id inserts nothing: the next id, `project_id`, `requirement_id` and `plan_id` from the
plan, `source = 'execution'`, `severity = 'major'`, `title` = hex of
`<PLAN-ID> failed: <short reason>`, `body` = hex of the agent's report, `found_by` = the plan's
`claimed_by` or `unknown`, times now.

## Requirement stop

The builder files its own `requirement` issue. If it ended without one, file it for it, then:
1. every `in-progress` plan of the project goes back as in *Reset a plan* (done plans stay done);
2. `project.status = 'proposed'`, from `approved` or `in-progress`.

A requirement stuck `in-progress` is fine: the triggers move it on when a plan restarts.

## Link a fix plan

`issue`: `fix_plan_id`, `status = 'in-progress'`, from `open`. When the fix plan is `done`, its
issues (`fix_plan_id`, from `in-progress`) go to `status = 'done'`. An issue the user wants to drop
is closed with a reason (*Close or reopen an issue*). Check-in only.

## Review scope

Each requirement of the project (`id`, `title`) with the distinct files of its `done` plans
(`plan.files` through `json_each`, gathered with `json_group_array(DISTINCT …)`), ordered by
`priority`, `created_at`, `id`. For the reviewer split: the project's plan count and distinct
capability count.

## Filing the merged findings

One insert into `issue` per merged finding, all in one script, selecting from `project` by id:
`source = 'review'`, the merged `severity`, hex `title` and `body`, `requirement_id`, `plan_id`,
`file`, `line`, `found_by` = `reviewer:` plus every lens that reported it joined by `+`. Add an
`EXISTS` that the requirement is in the project and one that the plan is in that requirement. Drop
the `EXISTS` whose value is `NULL`. No row back means the finding named something outside the
project: file it again with that field `NULL`.

## Close a review

`project`: `reviewed_by`, `reviewed_at = now`, `review_rounds = review_rounds + 1`, where status is
`done` and `reviewed_at` is NULL. Refused when `reviewed_by` built a plan in the project
(`trg_project_reviewer_independent`).

## Reopen for fixes

After the fix plans exist and are linked. They need no approval. A fix plan cannot start while its
project is `done`, so, as on Kumiai:
1. the requirements of the fix plans: `status = 'open'`, from `done`;
2. `project`: `status = 'in-progress'`, `reviewed_by`, `reviewed_at`, `documented_at` NULL, from
   `done`.

`review_rounds` is kept, so the next review knows its round.

## Close the documentation

Check first: the project's `doc` rows (`slug`, `kind`, `status`, `title`), their `doc_tag` and
outgoing `doc_edge` rows. No doc at all means the documentation did not happen: do not set
`documented_at`, report it. Otherwise `project.documented_at = now`, where `reviewed_at` is set and
`documented_at` is NULL.

When the librarian reports a new doc replaces an old one, the `supersedes` edge is its write and
the old doc's status is yours: `doc.status = 'superseded'`, from `current`, only when a
`supersedes` edge points to it.

## Cancel work

Only the orchestrator, or the user, cancels. The rules (reason, cascade, events, blocked
dependencies) are in the warehouse's `references/schema.md` (*Cancelled work*). One script:

| Step | Table | Set |
|---|---|---|
| 1 | `guild_state` | `INSERT OR REPLACE` key `cancel` = `json_object('key', <id of the row you cancel>, 'reason', hex)` |
| 2 | `goal`, `project`, `requirement` or `plan` | `status = 'cancelled'`, where status is not `done` or `cancelled` |
| 3 | `guild_state` | delete key `cancel`: harmless after success, and a refused cancel leaves it for a later cancel to reuse |

Zero rows back, or an error line, means nothing was cancelled.

- **Cancel a whole project at the project**, never its requirements and plans one by one. A goal
  cancels its projects the same way.
- **A cancel closes the issues of the cancelled work (version 14).** Every `open` or
  `in-progress` issue whose own project, requirement or plan is cancelled (directly or by cascade)
  becomes `wontfix`, with a `moved` event and a `closed` event `{reason, from, via: "cancel", by}`:
  `by` is the row you cancelled, the reason reads `<KEY> was cancelled: <reason>` (cut to 500). A
  goal closes none itself, its projects do. Issues on a `done` project, `done` or `wontfix` issues,
  issues linked only by `fix_plan_id`, and `fix_plan_id` and `fix_ref` of closed issues are left
  alone. Do not close them again or plan a fix. An issue filed after the cancel stays `open`,
  `guild:validate` names it (`issue-open-on-cancelled-work`): close it with a reason (below).
- **Read what it did** in `event`: `verb = 'cancelled'` and `subject_id` = the row, or
  `payload.$.by` = the row. The direct row has `cascaded` and `issues` (left out when zero). Each
  row's reason is `payload.$.reason`.
- **Plans that wait** on cancelled work stay blocked. Tell the user, then remove the dependency or
  reopen the row.

## Bring cancelled work back

Set the reopen word (`open` for a goal, requirement or plan, `draft` for a project), from
`cancelled`, parent first. A child is refused while its parent is cancelled or done, and nothing
below the row moves. A reopened project lost its approval: propose it (Step 2.1) and have it
approved again (Step 3). No issue reopens: one a cancel closed stays `wontfix` until reopened by
hand.

## Close or reopen an issue

The local equivalent of `close_issue` and `reopen_issue` on Kumiai 4.2.0 or later, with the same
guards and events. `board-kumiai.md` says the same rule in the same words. Both use three steps in
one script: write the request row in `guild_state` with `INSERT OR REPLACE`, move the issue
`WHERE id = …` only, then delete the request row (the board deletes it on success, a refused move
leaves it for a later move to reuse). Do not add a status test to the `WHERE`: the board's refusal
names the status. An error line, or zero rows back (no such issue), means nothing moved.

| Move | Request row | Issue | Rules |
|---|---|---|---|
| Close with a reason | key `close` = `json_object('key', <issue id>, 'reason', hex)`. Reason as for a cancel | `status = 'wontfix'` | Only from `open` or `in-progress` (`trg_issue_close_source`). A bad reason is refused and the error says the close needs one (`trg_issue_close_reason`). Keeps `fix_plan_id` and `fix_ref`. Works on cancelled work too. Events: `moved`, then `closed` `{reason, from, via: "hand"}` |
| Reopen | key `reopen` = `json_object('key', <issue id>)`, no reason | `status = 'open'` | Only from `done` or `wontfix` (`trg_issue_reopen_source`). The request row is what makes the move a reopen, so an ordinary move is never refused. A `done` issue keeps `fix_plan_id` and `fix_ref`. History is the `moved` event |

- Never put a close reason in `body`. A plain move to `wontfix` without a `close` row is possible
  (as `update_issue` on Kumiai), but its `closed` event has no reason: do not use it to drop an
  issue.
- A move to `done` is unchanged: it needs a fix plan or a fix reference.
- A `done` or `wontfix` issue cannot come back, however it is moved, while its own project,
  requirement or plan is `cancelled`. The error names that row (`trg_issue_reopen_parent`). Reopen
  the work (*Bring cancelled work back*), then the issue.

**An issue filed on cancelled work after the cancel stays open, and every list the guild reads
(`v_open_issues`, the brief) hides it: find it and close it with a reason.** Read
`v_issue_cancelled_row` (`issue_id`, `level`, `row_id`, `cancelled_key`) joined to `issue`, status
`open` or `in-progress`, by issue id. The invariant `issue-open-on-cancelled-work` of
`${CLAUDE_PLUGIN_ROOT}/docs/expectations.md` names the same issues. Use a reason such as
`<PLAN-ID> is cancelled: the issue was filed on cancelled work`.

## Standing goal

`goal.auto_close = 0`, when the goal is made or later: the board never closes it. It closes nothing
and writes no event. List them from `goal` where `auto_close = 0`.
