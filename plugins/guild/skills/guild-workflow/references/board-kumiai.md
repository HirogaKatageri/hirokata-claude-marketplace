# Board calls for the orchestrator, on Kumiai

The writes and reads of `board-sql.md` as tool calls, for `backend: kumiai`. Each heading has the
same name as there, so "`board-sql.md` § *Cancel work*" means this page's *Cancel work* on
Kumiai.

**Load `guild:warehouse` and its `references/kumiai.md` first**: prefixes, workspace, version check,
status words, errors and every tool are there and not repeated here.

- Every call carries `workspace`; every write carries `actor` `orchestrator` (unless a row says
  otherwise). The tables leave both out. Free text is a plain JSON string; no `PRAGMA`, no hex, no
  `guild_state` actor.
- The server numbers keys: read the key from the create result (there is no *Next id*).
- A guarded move is `expect_status`; `CONFLICT` means someone moved it first: read the row again. A
  `VALIDATION` naming a schema rule is a refusal: report it, never work around it. A `CONFLICT` saying
  nothing was written and to retry is a deadlock: repeat once or twice, then report (`kumiai.md` 0.4).
- Read the answer of every call. Page every read until `next_offset` is `null`.
- `<now>` is the `generated_at` fact of `v_brief`, or `date -u +%Y-%m-%dT%H:%M:%SZ`.

---

## Set up and report

**Connect** (Step 1, once per session): `whoami`, then apply the version rule of `kumiai.md` 0.6
to its `contract`. Keep **close-as** for the session (`close-issue` on 4.2 or later, `update-issue`
on 4.0.x and 4.1.x). `refuse` is a stop with its message. One prefix for the run. Never write the
word to the config or `guild_state`.

**A guild 10 workspace** (a plan with its own approval) is not converted and has no schema to apply:
the user starts a new workspace. Ask once and stop.

| Step | Tool | Fields | Rules |
|---|---|---|---|
| 2 report | `read_view` | `v_brief`; `v_goal_progress` with `status` `<>` `done`; `v_projects_proposed` | |
| 2 issues on cancelled work (close-as `close-issue`) | `check_invariants`, then `close_issue` | `failures` with `id` `G5` and breach `issue-open-on-cancelled-work` (row: breach, issue key, detail naming the cancelled row); `close_issue` with `key`, `expect_status`, `reason` naming the cancelled row | an issue appears once per cancelled level: close it once. One line in the report. Below 4.2.0 skip it |

Say the contract in the report with the sentence of `kumiai.md` 0.6 that matches the gate's answer.

---

## Define

`read_view` with `v_goals_without_projects`, `v_projects_without_requirements`,
`v_requirements_without_plans`, `v_plans_without_capabilities`, `v_projects_to_propose`.

---

## Read back

After an agent reports, before you believe it: `list` with `type` `project` (`where` `goal_id`),
`requirement` (`project_id`), `plan` (`requirement_id`, an array allowed), `plan_capability`
(`plan_id`).

---

## Project card

What Step 6 shows for one proposed project:

| Read | Tool | Fields |
|---|---|---|
| body and `depends_on` | `get` | `type` `project`, `key` |
| the goal | `get` | `type` `goal`, `key` |
| requirements | `list` | `type` `requirement`, `where` `project_id`, `order_by` `priority`, `id` |
| plans | `list` | `type` `plan`, `where` `requirement_id` (its requirement keys) |
| one plan's capabilities and `depends_on` | `get` | `type` `plan`, `key` |
| stop issues (a project back from a stopped run) | `list` | `type` `issue`, `where` `project_id`, `source` `requirement`, `status` in `open`, `in-progress` |

Show only the first paragraph of each plan body.

---

## Propose, approve, send back

| Action | Tool | Fields | Rules |
|---|---|---|---|
| propose | `propose_project` | `key` | `CONFLICT` when not `draft` or not fully written |
| approve | `approve_project` | `key`, `approved_by`; optional `shape` (default `single`) | `actor` and `approved_by` `user`. `CONFLICT` when not `proposed` |
| answer the stop issues | `update_issue` | `key`, `expect_status` (`open` or `in-progress`, as read), `status` `done`, `fix_ref` `user approved` | one call per open `requirement` issue of the project |
| request changes | `update_project` | `key`, `expect_status` `proposed`, `status` `draft` | back to the writers |

---

## Cancel work

Cancelled with a reason, never renamed, never left open (`kumiai.md` 4.24). Only the orchestrator or
the user cancels. One call per level: `update_plan`, `update_requirement`, `update_project` or
`update_goal` with `key`, `status` `cancelled`, `reason` (1 to 500 characters), optional
`expect_status`.

- Read `cancel` in the answer: `cascade` (rows that went with it) and `waiting` (open plans and
  projects depending on what was cancelled: they stay blocked; tell the user and remove the
  dependency with `remove_plan_dependency` or `depends_on` of `update_project`, or reopen the row).
- A done or already cancelled row is `CONFLICT`. Never write a `cancelled` event.
- **close-as `close-issue`:** the cancel also closes the `open` and `in-progress` issues of the
  cancelled work (rules in `kumiai.md` 4.24). `cascade.issues` counts them (left out when zero). Never
  close them again or plan a fix for them. An issue filed after the cancel stays `open`;
  `check_invariants` names it and you close it with a reason (§ *Close or reopen an issue*), instead
  of leaving it for the owner.
- **close-as `update-issue`:** a cancel closes no issue and the answer has no `issues` count. An issue
  left on cancelled work stays open but the open-issue views leave it out, so it is not work. Close it
  the old way only when the user says to.

## Bring cancelled work back

`update_goal` `status` `open`, `update_project` `status` `draft`, `update_requirement` or
`update_plan` `status` `open`, with `key`. Reopen from the top: a child is `CONFLICT` (naming the
parent) while its parent is cancelled or done. Nothing below reopens: reopen each child you want. A
reopened project lost its approval: propose and approve it again (Steps 5 and 6). No live row under
a cancelled parent (`kumiai.md` 4.25). No issue reopens: use `reopen_issue` (below).

## Close or reopen an issue

Written once here; `board-sql.md` § *Close or reopen an issue* has the local equivalent in the same
words. Which call depends on **close-as** (`kumiai.md` 0.6), never on a config key or a guess.

| close-as | Action | Tool | Fields | Rules |
|---|---|---|---|---|
| `close-issue` | drop | `close_issue` | `key`, `reason`, `expect_status` (the status just read) | `open` or `in-progress` to `wontfix`. Reason 1 to 500 characters trimmed, no NUL, **never in the body**. Writes `moved` and `closed` (`via` `hand`). Keeps `fix_plan_id`, `fix_ref`; works on cancelled work. Bad reason `VALIDATION`; `done` or `wontfix` `CONFLICT` naming the status |
| `close-issue` | take back | `reopen_issue` | `key`, `expect_status` | `done` or `wontfix` to `open`, no reason. `CONFLICT` for `open` or `in-progress`, and while its own project, requirement or plan is cancelled (reopen that first). Reopening work never reopens an issue |
| `update-issue` | drop | `update_issue` | `key`, `expect_status`, `status` `wontfix`, `body` (the issue text, then "Dropped by the user:" and the reason) | never call `close_issue` or `reopen_issue`; no `closed` event is written |
| `update-issue` | take back | `update_issue` | `key`, `status` `open` | |

Report a refusal; never work around it. **An issue filed on cancelled work after the cancel stays
open and is hidden by `v_open_issues` and the brief:** on close-as `close-issue` the breach
`issue-open-on-cancelled-work` names it (*Set up and report*); close each with `close_issue`
and a reason naming the cancelled row.

## Standing goal

`auto_close` false keeps a goal open: `create_goal` with it, or `update_goal` with `key` and
`auto_close` false. Find them with `list` `type` `goal`, `where` `auto_close` false. Setting the
switch closes nothing and writes no event.

---

## Check the board

After a step that must leave the board as it was, or at the end of a run: `check_invariants`, with a
`fingerprint` before and after (`kumiai.md` 4.23). Report a failure with its rows; never repair it by
hand.
