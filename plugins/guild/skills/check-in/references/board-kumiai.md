# Board calls for the orchestrator, on Kumiai

The same writes and reads as `board-sql.md`, as tool calls, for `backend: kumiai`. Each heading
here has the same name as the heading there, so a step that says "see `board-sql.md` § *Close a
review*" means this page's *Close a review* on Kumiai.

**Load `guild:warehouse` and its `references/kumiai.md` first.** It has the connection rules (which
tool prefix, which workspace, the version check), the status words, the error codes and every tool.
This page shows only the orchestrator's calls and does not repeat those rules.

What changes from SQL, in short:

- There is no `PRAGMA`, no `guild_state` actor update and no hex. Every write call carries
  `actor` (`orchestrator`) and every call carries `workspace` from `.guild/config.yaml`. A plain
  JSON string is the whole of the free text.
- The server numbers keys. There is no *Next id*: read the key from the create result.
- One call is one transaction, and a guarded move is `expect_status`. `CONFLICT` is zero rows back:
  someone moved it first, so read the row again.
- Read the answer of every call. A `VALIDATION` that names a schema rule (a plan in a project that
  is not approved, a reviewer who built a plan) is the schema's refusal. Report it, never work
  around it. A `CONFLICT` whose message says nothing was written and to retry is a deadlock: repeat
  the same call once or twice, then report it (`kumiai.md` 0.4).
- Page every read until `next_offset` is `null`.

`<ws>` is the workspace. `<now>` is the `generated_at` fact of `v_brief` (the server clock), or
`date -u +%Y-%m-%dT%H:%M:%SZ`.

---

## Set up and report (Steps 1.1 to 1.4)

**Connect and check** (Step 1.1), once per session: `whoami {}` and read `contract`. It must start
with `4.`. Anything else is a stop with the message of `kumiai.md` section 0.6. Use one tool prefix
for the run.

**A guild 10 workspace on Kumiai.** There is no `schema_version` and no schema file to apply. A Kumiai
workspace that holds guild 10 data (a plan with its own approval) is not converted: the user starts
a new workspace. Check-in only: ask once and stop.

**Recover a run left behind** (Step 1.3):

```text
read_view {"workspace": "<ws>", "view": "v_plans_running"}
list {"workspace": "<ws>", "type": "plan_log", "where": {"plan_id": "PLAN-014"},
      "order_by": [{"col": "ts", "dir": "desc"}, {"col": "id", "dir": "desc"}], "limit": 1}
```

The row of `v_plans_running` has `id`, `claimed_by` and `minutes`. A plan with no log row never
really started.

**Report** (Step 1.4):

```text
read_view v_brief
read_view v_goal_progress   where {"status": {"op": "<>", "value": "done"}}
read_view v_open_issues
read_view v_plans_stuck
read_view v_recent_activity where {"ts": {"op": ">=", "value": "<last-checkin or empty>"}} limit 50
get_state {"workspace": "<ws>", "key": "last-checkin"}
```

`last-checkin` has no row, or holds `null`, on a first check-in: read everything. A mark later than
the server clock is refused (`kumiai.md` 4.20).

---

## Define (Step 2)

```text
read_view v_goals_without_projects
read_view v_projects_without_requirements
read_view v_requirements_without_plans
read_view v_plans_without_capabilities
read_view v_projects_to_propose
```

---

## Read back

After an agent reports, before you believe it:

```text
list {"type": "project", "where": {"goal_id": "GOAL-001"}}
list {"type": "requirement", "where": {"project_id": "PROJ-002"}}
list {"type": "plan", "where": {"requirement_id": ["REQ-004", "REQ-005"]}}
list {"type": "plan_capability", "where": {"plan_id": ["PLAN-011", "PLAN-012"]}}
```

---

## Project card

What Step 3 shows for one proposed project:

```text
get  {"type": "project", "key": "PROJ-002"}          the body, and depends_on
get  {"type": "goal", "key": "GOAL-001"}
list {"type": "requirement", "where": {"project_id": "PROJ-002"},
      "order_by": [{"col": "priority"}, {"col": "id"}]}
list {"type": "plan", "where": {"requirement_id": [<its requirement keys>]}}
get  {"type": "plan", "key": "PLAN-011"}             capabilities and depends_on of one plan
list {"type": "issue", "where": {"project_id": "PROJ-002", "source": "requirement",
      "status": ["open", "in-progress"]}}            a project that came back from a stopped run
```

Show only the first paragraph of each plan body on the card.

---

## Propose, approve, send back

```text
propose_project {"actor": "orchestrator", "key": "PROJ-002"}

approve_project {"actor": "user", "key": "PROJ-002", "approved_by": "user", "shape": "single"}
```

In a shift `actor` and `approved_by` are `orchestrator`. `propose_project` is `CONFLICT` when the
project is not `draft` or is not fully written. `approve_project` is `CONFLICT` when it is not
`proposed`. `shape` defaults to `single`.

The approval answers any stop issues:

```text
update_issue {"actor": "orchestrator", "key": "ISSUE-012", "expect_status": "open",
              "status": "done", "fix_ref": "user approved"}
```

One call per open `requirement` issue of the project (use `expect_status` `in-progress` for one in
that status).

Request changes, back to the writers:

```text
update_project {"actor": "orchestrator", "key": "PROJ-002", "expect_status": "proposed",
                "status": "draft"}
```

---

## Start a run

Record the shape when you start. The builders then move their own plans:

```text
update_project {"actor": "orchestrator", "key": "PROJ-002", "shape": "parallel"}
```

When the shape is the one `approve_project` already wrote (`single`), skip the call.

---

## Reset a plan

A plan nobody is running goes back to `open`. Only a plan that is `in-progress`:

```text
update_plan {"actor": "orchestrator", "key": "PLAN-014", "expect_status": "in-progress",
             "status": "open"}
```

The server clears `claimed_by`, `started_at` and `finished_at`.

---

## File an issue

When a plan fails. The agent's reason goes in `body`, and `found_by` is the agent that failed:

```text
get {"type": "plan", "key": "PLAN-014"}              read claimed_by and requirement
create_issue {"actor": "orchestrator", "source": "execution", "severity": "major",
              "project": "PROJ-002", "requirement": "REQ-004", "plan": "PLAN-014",
              "found_by": "<claimed_by or unknown>",
              "title": "PLAN-014 failed: <short reason>", "body": "<the agent report>"}
```

`project` must be the plan's project, and the server refuses a plan or requirement under another
one. A wrong plan key is `NOT_FOUND`, not an issue pointing nowhere.

---

## Requirement stop

One call. On Kumiai the builder does not file the `requirement` issue itself: it reports the
requirement key, a title and the reason, and `stop_project` files the issue.

```text
stop_project {"actor": "orchestrator", "key": "PROJ-002", "requirement": "REQ-004",
              "title": "<what is wrong with REQ-004>", "body": "<why, from the builder report>",
              "severity": "major", "found_by": "<builder name>"}
```

It resets every `in-progress` plan of the project to `open`, files the issue, moves the project to
`proposed` and writes the event `stopped`. Tell the other builders to stop first (Step 4.5). It
returns `{project, issue}`. `CONFLICT` when the project is not `approved` or `in-progress`.

---

## Link a fix plan

```text
update_issue {"actor": "orchestrator", "key": "ISSUE-004", "expect_status": "open",
              "status": "in-progress", "fix_plan": "PLAN-031"}
```

One call per issue. When the fix plan reaches `done`:

```text
update_issue {"actor": "orchestrator", "key": "ISSUE-004", "expect_status": "in-progress",
              "status": "done"}
```

An issue the user wants to drop: `status` `wontfix`, with the reason in `body`. Check-in only.
Find the issues of a fix plan with `list issue where {"fix_plan_id": "PLAN-031"}`.

---

## Review scope

The requirements of a finished project, each with the files of its done plans:

```text
list {"type": "requirement", "where": {"project_id": "PROJ-002"}}
list {"type": "plan", "where": {"requirement_id": [<keys>], "status": "done"}}
```

`files` of a plan is a JSON array. Join them in the caller, per requirement. For the reviewer
split, count the plans and the distinct capabilities: `list plan_capability where {"plan_id":
[<plan keys>]}` and count the distinct `capability`.

---

## Filing the merged findings

One call per merged finding, `source` `review`. `found_by` names every lens that reported it:

```text
create_issue {"actor": "orchestrator", "source": "review", "severity": "major",
              "project": "PROJ-002", "requirement": "REQ-004", "plan": "PLAN-011",
              "file": "src/lib/server/users.ts", "line": 42,
              "found_by": "reviewer:edge-cases+security",
              "title": "<title>", "body": "<body>"}
```

The server refuses a `requirement` or `plan` outside the project (`VALIDATION`). Leave that field
out and file it again, as the SQL path does with `NULL`.

---

## Close a review

```text
update_project {"actor": "orchestrator", "key": "PROJ-002", "reviewed_by": "reviewer",
                "reviewed_at": "<now>", "review_rounds": <current review_rounds + 1>}
```

Read `review_rounds` with `get project` first, and send the new number. The server refuses a
`reviewed_by` that built a plan of the project (`VALIDATION`).

## Reopen for fixes

After the fix plans exist and are linked. They need no approval. Reopen each requirement of the
fix plans, then the project:

```text
update_requirement {"actor": "orchestrator", "key": "REQ-004", "expect_status": "done",
                    "status": "open"}
update_project {"actor": "orchestrator", "key": "PROJ-002", "expect_status": "done",
                "status": "in-progress", "reviewed_by": null, "reviewed_at": null,
                "documented_at": null}
```

`review_rounds` is kept, so the next review knows it is the second. The project goes to
`in-progress` and not `approved`: `update_project` refuses `approved`, and a project that already ran
reads as running. **Do this before any fix plan is claimed**: `claim_plan` is refused while the
project is `done`. A fix plan then claims normally.

## Close the documentation

Check the librarian's work first:

```text
list {"type": "doc", "where": {"project_id": "PROJ-002"}}
list {"type": "doc_tag", "where": {"slug": [<the slugs>]}}
list {"type": "knowledge_edge", "where": {"from_id": [<the slugs>]}}
```

No doc at all means the documentation did not happen. Do not set `documented_at`. Report it.

```text
update_project {"actor": "orchestrator", "key": "PROJ-002", "documented_at": "<now>"}
```

The server refuses it on a project that was not reviewed. When the librarian reports that a new doc
replaces an old one, the `supersedes` edge is its write and the old doc's status is yours, in one
call (the librarian's doc is left as written):

```text
supersede_doc {"actor": "orchestrator", "old_slug": "old-users", "new": {"slug": "new-users"}}
```

---

## Cancel work

Work that will not be built is cancelled with a reason, never renamed and never left open
(`kumiai.md` 4.24). Only the orchestrator, or the user, cancels. A reason is 1 to 500 characters.

```text
update_plan        {"actor": "orchestrator", "key": "PLAN-007", "expect_status": "open",
                    "status": "cancelled", "reason": "The editor saves on its own now."}
update_requirement {"actor": "orchestrator", "key": "REQ-004", "status": "cancelled",
                    "reason": "Out of scope for this release."}
update_project     {"actor": "orchestrator", "key": "PROJ-003", "status": "cancelled",
                    "reason": "The team dropped the importer."}
update_goal        {"actor": "orchestrator", "key": "GOAL-002", "status": "cancelled",
                    "reason": "The idea was dropped."}
```

Read the answer: `cancel: {cascade, waiting}` sits next to the row. `cascade` is how many rows went
with it. `waiting` lists open plans and projects that depend on what was cancelled: they stay
blocked, so tell the user and remove the dependency (`remove_plan_dependency`, or `depends_on` of
`update_project`) or reopen the cancelled row. A done row, or one already cancelled, is `CONFLICT`.
Never write a `cancelled` event yourself: `record_event` refuses it.

## Bring cancelled work back

```text
update_goal        {"actor": "orchestrator", "key": "GOAL-002", "status": "open"}
update_project     {"actor": "orchestrator", "key": "PROJ-003", "status": "draft"}
update_requirement {"actor": "orchestrator", "key": "REQ-004", "status": "open"}
update_plan        {"actor": "orchestrator", "key": "PLAN-007", "status": "open"}
```

Reopen from the top: a child is refused (`CONFLICT`, naming the parent) while its parent is
cancelled or done. A reopen moves nothing below the row, so reopen each cancelled child you want
back. A reopened project loses its approval: propose it and have it approved again (Steps 2.1 and 3).
A live row cannot be created or moved under a cancelled parent (`kumiai.md` 4.25).

## Standing goal

A goal that must stay open has `auto_close` false, so the board never closes it. Set it when you
make the goal, or later:

```text
create_goal {"actor": "orchestrator", "title": "Keep pages fast",
             "success_criteria": "Page weight stays under budget.", "auto_close": false}
update_goal {"actor": "orchestrator", "key": "GOAL-003", "auto_close": false}
list {"type": "goal", "where": {"auto_close": false}}
```

Setting the switch closes nothing and writes no event.

---

## Goals that may be complete (Step 7)

The board closes a goal by itself when it is complete and `auto_close` is true (`kumiai.md` 4.26), so
Step 7 closes nothing by default. Read the goals the board left to a person:

```text
read_view v_goals_complete
```

A row with `auto_close` true can be there too: after the server's migration that added the switch, or
after a reopen, a complete goal stays open, because the board closes a goal only when a project
changes. It is not a fault. A row with `auto_close` false is a standing goal that looks complete.
**Check-in only:** show each row the same way and ask whether to close it. If yes, read the goal first
(`get {"type": "goal", "key": "GOAL-003"}`), because the board may have closed it, then:

```text
update_goal {"actor": "orchestrator", "key": "GOAL-003", "expect_status": "in-progress",
             "status": "done"}
```

A shift never closes a goal. It lists the rows in its report.

---

## Wrap up (Step 8)

```text
read_view v_projects_proposed
read_view v_goals_complete
read_view v_plans_stuck
read_view v_plans_blocked
read_view v_open_issues
set_state {"actor": "orchestrator", "key": "last-checkin", "value": "<now>"}
```

Stamp `last-checkin` last, and write nothing after it.

---

## Shift (the calls of `guild:shift`)

**Is a shift open?** An open shift is a `started` event with no `ended` event of the same
`subject_id`. Read both verbs, newest first, to the end, and pair them in the caller:

```text
list {"type": "event", "where": {"subject_type": "shift", "verb": ["started", "ended"]},
      "order_by": [{"col": "id", "dir": "desc"}]}
```

**Open the shift** (only when none is open; there is no guard, so never run two shifts at once):

```text
record_event {"actor": "orchestrator", "verb": "started", "subject_type": "shift",
              "subject_id": "SHIFT-20261205T180000Z",
              "payload": {"max_projects": 3, "max_minutes": 120,
                          "branch": "guild/shift-20261205T180000Z"}}
set_state {"actor": "orchestrator", "key": "shift:events", "value": "0"}
```

`record_event` is not idempotent: after a timeout, read the events for the subject first.

**Approval rule 1** (the project never stopped):

```text
list {"type": "issue", "where": {"project_id": "PROJ-002", "source": "requirement"}, "limit": 1}
```

An empty `rows` passes. Then `approve_project` with `actor` and `approved_by` `orchestrator`.

**The stop check.** Projects started this shift: read `list event` with `where` `{"subject_type":
"project", "verb": "moved", "ts": {"op": ">=", "value": "<started ts>"}}`, and count the distinct
`subject_id` whose `payload.to` is `in-progress`. Minutes: the `generated_at` fact of `v_brief`
minus the `ts` of the `started` event. The stall count is `fingerprint` `events.count` (or `max_id`),
compared with `get_state` of `shift:events`; write it back with `set_state` every time.

**Close the shift:**

```text
record_event {"actor": "orchestrator", "verb": "ended", "subject_type": "shift",
              "subject_id": "<the started subject_id>",
              "payload": {"reason": "needs-user", "note": "<text>", "projects": 2, "minutes": 48}}
```

`reason` comes only from the table in `guild:shift`.

**The morning report** reads `v_recent_activity` where `ts >=` the `started` event's `ts`, then
`v_projects_proposed`, `v_plans_stuck`, `v_plans_blocked`, `v_open_issues` and `v_goals_complete`.

---

## Check the board

After a step that should leave the board as it was, or at the end of a run:
`check_invariants {"workspace": "<ws>"}`, with `fingerprint` taken before and after
(`kumiai.md` 4.23). A failure is reported with its rows, never repaired by hand.
