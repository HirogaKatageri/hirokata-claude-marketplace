# Board calls for the orchestrator, on Kumiai

**Contents**

- Set up and report (Steps 1.1 to 1.4)
- Define (Step 2)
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
- After a Send back
- Reopen for fixes
- Close the documentation
- Cancel work
- Bring cancelled work back
- Close or reopen an issue
- Standing goal
- Goals that may be complete (Step 7)
- Wrap up (Step 8)
- Shift (the calls of `guild:shift`)
- Check the board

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

**Connect and check** (Step 1.1), once per session: `whoami {}` and read `contract`. It must be a
4.x contract. Run `contract-gate.py` on it (`kumiai.md` section 0.6) and keep its two words for the
whole session: the first as **finish-as** (`for-human-review` on contract 4.1 or later, `done` on
4.0.x) and the second as **close-as** (`close-issue` on contract 4.2 or later, `update-issue` on 4.0.x
and 4.1.x). A `refuse` line is a stop with that message. Use one tool prefix for the run. Never write
finish-as or close-as to the config or to `guild_state`.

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

On Kumiai 4.1 or later, Step 1.3 also finds the projects the owner sent back: § *After a Send back*.

**Report** (Step 1.4):

```text
read_view v_brief
read_view v_goal_progress   where {"status": {"op": "<>", "value": "done"}}
read_view v_open_issues
read_view v_plans_stuck
read_view v_recent_activity where {"ts": {"op": ">=", "value": "<last-checkin or empty>"}} limit 50
read_view v_projects_for_human_review   only when finish-as is for-human-review
read_view v_unfinished_deps where {"dep_status": "for-human-review"}   only when finish-as is for-human-review
get_state {"workspace": "<ws>", "key": "last-checkin"}
```

`last-checkin` has no row, or holds `null`, on a first check-in: read everything. A mark later than
the server clock is refused (`kumiai.md` 4.20).

**Issues filed on cancelled work** (close-as `close-issue`, contract 4.2.0 or later). Read the breach
and close what it lists, with the call of § *Close or reopen an issue*:

```text
check_invariants {"workspace": "<ws>"}
close_issue      {"actor": "orchestrator", "key": "ISSUE-020", "expect_status": "open",
                  "reason": "PLAN-014 is cancelled: the issue was filed on cancelled work"}
```

Take the rows of `failures` whose `id` is `G5` and whose breach is `issue-open-on-cancelled-work` (the
row is `[breach, issue key, detail]`; the detail names the cancelled row). An issue appears once for
each cancelled level, so close it once. Below 4.2.0 skip this: a cancel closes no issue, the breach
does not exist, and the views already leave such issues out. In a check-in say it in one line of the
report; § *Shift* does the same without asking.

Say the contract in the report: "Kumiai contract 4.2.0: finished projects wait for human review,
issues are closed with a reason" (finish-as `for-human-review`, close-as `close-issue`), "Kumiai
contract 4.1.0: finished projects wait for human review" (finish-as `for-human-review`, close-as
`update-issue`) or "Kumiai contract 4.0.0: finished projects end done" (finish-as `done`, close-as
`update-issue`).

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

An issue the user wants to drop is closed with a reason: see **Close or reopen an issue** below.
Check-in only. Find the issues of a fix plan with `list issue where {"fix_plan_id": "PLAN-031"}`.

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

## After a Send back

Kumiai 4.1 or later only. The owner's Send back leaves a project `in-progress`, with
`reviewed_by`, `reviewed_at` and `documented_at` empty and `review_rounds` kept (Step 5.4 says what
to do with it). The guild never makes the Send back itself. Check-in finds it in Step 1.3, and a
shift finds it the same way, because a shift runs Steps 1.1 to 1.3.
The fix round after a Send back ends with a new documentation: the librarian runs again (see
*Close the documentation*, which skips it only when every doc is at or after `reviewed_at`).

A project is **sent back and not yet settled** when all three hold:

1. its status is `in-progress` and `reviewed_at` is empty;
2. it has at least one `sent-back` event (subject type `project`, subject id the project);
3. the id of its latest `sent-back` event is higher than the id of its latest `moved` event.

The payload of the `moved` event is not read, only its id. The contract says a Send back writes the
ordinary `moved` event and then one `sent-back` event, and every later move of the project (the
reopen of a done project, the roll-up to `done`, the finishing call into `for-human-review`) writes a
newer `moved` event. So a project that was sent back and then moved again fails condition 3 and is not
found. A project with no `moved` event at all passes condition 3, which is the safe side: every action
below can run again without harm.

```text
list {"type": "project", "where": {"status": "in-progress", "reviewed_at": {"op": "is_null"}}}
list {"type": "event", "where": {"subject_type": "project", "subject_id": "PROJ-002",
      "verb": "sent-back"}, "order_by": [{"col": "id", "dir": "desc"}], "limit": 1}
list {"type": "event", "where": {"subject_type": "project", "subject_id": "PROJ-002",
      "verb": "moved"}, "order_by": [{"col": "id", "dir": "desc"}], "limit": 1}
```

Run the second and third call for each project of the first. No `sent-back` row means the project was
not sent back. Compare the two ids.

The reason is in the `payload` of the `sent-back` row: an object `{"reason": ...}`, or a JSON string
to parse. Only the board writes this event: `record_event` refuses `sent-back`. File the reason
once, as an open issue of the project (source `user`, the title starts with "Sent back by the owner:"
and the first line of the reason, the body holds the whole reason). Skip it when **any** issue of the
project with source `user` and the same body was created at or after the `ts` of the `sent-back` row.
Look at every status: a done issue means this Send back was already answered.

```text
list {"type": "issue", "where": {"project_id": "PROJ-002", "source": "user",
      "created_at": {"op": ">=", "value": "<ts of the sent-back event>"}}}
create_issue {"actor": "orchestrator", "source": "user", "severity": "major",
              "project": "PROJ-002", "found_by": "user",
              "title": "Sent back by the owner: <first line of the reason>",
              "body": "<the whole reason>"}
```

Then route the project (Step 5.4 has the detail):

- `review_rounds` 2: no fix round and no third review. Put every open issue of the project, with the
  reason, in front of the owner.
- `review_rounds` 0 or 1 and an open issue of the project has no fix plan: go to Step 5.4.
- Its fix plans already exist and are open or running: Step 4 runs them as usual. The project is
  `in-progress`, so `v_projects_ready` and `v_plans_ready` carry it. Never reopen the project itself.

## Reopen for fixes

**Only for a project that is `done`. Never with a project that waits for human review**
(ISSUE-096). A project the owner sent back is already `in-progress`: reopen only the requirement of
each fix plan, and send no `update_project` with the three stamps as `null` for it.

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

No doc at all means the documentation did not happen. Do not set `documented_at` and do not move
the status. Report it. Only the orchestrator makes the call below, never the librarian, a builder or
a reviewer. **Which call depends on the session fact finish-as** (`kumiai.md` 0.6):

**finish-as `for-human-review`** (Kumiai contract 4.1 or later): one call, and only one. It sets the
status and `documented_at` together, on a project that is `done` with `reviewed_by` and
`reviewed_at` already set:

```text
update_project {"actor": "orchestrator", "key": "PROJ-002", "expect_status": "done",
                "status": "for-human-review", "documented_at": "<now>",
                "pull_request_url": "https://github.com/acme/app/pull/12"}
```

- **`pull_request_url` only when it is known.** The owner gave it (in the project body or in a
  check-in answer), or `get project` already shows one on the project. The server takes only an
  https address (the `https://` scheme) with a host, no space and no control character anywhere, no
  `@` in the host, and at most 500 characters. An address that fails any part of that is left out of
  the call: the server would refuse the whole finishing call, and the finishing would be lost for the
  session. Leave the field out and say "the pull request address was not used" and why (none known,
  not https, no host, too long, it has a space, a control character, or an @ in the host). Never
  "fix" an address to make it pass. Never send `null`. Never invent, build or guess an address, never
  open a pull request and never push.
- **Nothing else rides on the call.** No `reason`, and never `reviewed_by`, `reviewed_at` or
  `documented_at` as `null`. No call before it sets `documented_at` or the status.
- **A refusal** (`CONFLICT` or `VALIDATION`: the goal is done or cancelled, a requirement or a plan
  of the project is still live, the project was not reviewed) writes nothing else for this project.
  Do not fall back to a plain `documented_at` stamp and do not move the status another way. Report
  the refusal in the server's words (check-in: to the user; shift: in the morning report). Retry
  once only when the `CONFLICT` says it was a deadlock (`kumiai.md` 0.4).
- **After success the project is reported as "waiting for human review"**, never as `done`, in the
  same session. It is frozen: the guild touches it no more (Step 5.4 says what the owner's Mark done
  and Send back do).
- **No retroactive move.** A project that was already `done` and documented before the server
  reached 4.1 is left as it is. This call is made only in the same step that stamps `documented_at`.

**A project whose finishing call was refused before** (Kumiai 4.1 or later). A refused call leaves
the project `done` and reviewed with `documented_at` empty, so it shows in `v_projects_to_document`
again in the next session. Its docs were already written, so a new librarian is not always needed.
The one rule is time: the librarian always writes after the review, so docs written after
`reviewed_at` belong to this project's documentation step, and only the finishing call was refused.
Read `reviewed_at` from the project row and `updated_at` from each doc row (both are ISO-8601 UTC
times: compare them as times, not as text; the doc rows are the first `list` read above). Then:

- **Skip the librarian** only when there is at least one doc, **every doc** of the project has an
  `updated_at` at or after the project's `reviewed_at`, and the three `list` reads above read back.
  Do not spawn the librarian again over them. Make the finishing call again, once in this session,
  under the same refusal rule: a second refusal is reported in the server's words, and there is no
  fallback to a plain `documented_at` stamp. Append the `CHANGELOG.md` line only when it is not
  already there for this project.
- **Spawn the librarian** as for a first documentation in every other case: no doc at all, or at least
  one doc with an `updated_at` before `reviewed_at`.
- **A project the owner sent back always gets the librarian.** This is the plain case, and it follows
  from the time rule: the Send back cleared `reviewed_at`, the fix round ended in a new review with a
  newer `reviewed_at`, and the docs of the first documentation are older than it. So the fix round
  ends with refreshed docs, and the old docs are never kept as they were. A project with a
  `sent-back` event newer than its docs gets the librarian for the same reason.

A refused call in this same session follows the refusal rule above and nothing more: it is reported,
there is no new retry, and no fallback. A local board and a 4.0.x server have no such refusal and keep
their flow.

**finish-as `done`** (a Kumiai 4.0.x server): the call stamps `documented_at` alone and the project
stays `done`, exactly as on a local board:

```text
update_project {"actor": "orchestrator", "key": "PROJ-002", "documented_at": "<now>"}
```

The server refuses `documented_at` on a project that was not reviewed. When the librarian reports that a new doc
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

**A cancel closes the issues of the cancelled work (close-as `close-issue`, contract 4.2.0 or
later).** In the same transaction, every issue that is `open` or `in-progress` and whose own project,
requirement or plan is cancelled (directly or through the cascade) becomes `wontfix`. It gets the
ordinary `moved` event and then a `closed` event `{reason, from, via: "cancel", by}`, where `by` is
the row you cancelled and the reason reads `<KEY> was cancelled: <reason>` (cut to 500 characters). A
goal closes none itself: its projects do, and an issue on a `done` project stays as it is. A `done` or
`wontfix` issue, one linked only by `fix_plan_id` to a cancelled plan, and a closed issue's
`fix_plan_id` and `fix_ref` are left as they are. Read `cascade.issues` of the answer: it is the number
of issues the cancel closed (left out when zero). **Do not close those issues again and do not plan
a fix for them.** A reopen of cancelled work reopens no issue. An issue filed after the cancel is not
closed: it stays `open`, `check_invariants` names it (`issue-open-on-cancelled-work`), and you close it
with a reason (below), instead of leaving it for the owner.

**On close-as `update-issue` (contract 4.0.x and 4.1.x)** a cancel closes no issue and the answer has
no `issues` count: do not expect any. An issue left on the cancelled work stays open on the board,
and the views that list open issues leave out an issue whose project, requirement or plan is
cancelled, so it is not work to do. Close it with the old way below only when the user says to.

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
A live row cannot be created or moved under a cancelled parent (`kumiai.md` 4.25). A reopen of
cancelled work reopens no issue: an issue a cancel closed stays `wontfix` until it is reopened by hand
(below).

## Close or reopen an issue

Two moves, written once here. The local equivalents are in `board-sql.md` § *Close or reopen an
issue*, in the same words, so the two backends read as one rule. Which call you make depends on the
session fact **close-as** (`kumiai.md` 0.6).

**close-as `close-issue` (contract 4.2.0 or later): `close_issue`.** It closes an `open` or
`in-progress` issue as `wontfix` with a required reason of 1 to 500 characters after trimming, with no
NUL character. The reason goes in the call and **never in the issue `body`**. Use `expect_status`
as a guard when you close an issue you just read.

```text
close_issue  {"actor": "orchestrator", "key": "ISSUE-007", "expect_status": "open",
              "reason": "The importer was dropped, so there is nothing to fix."}
```

The issue gets the ordinary `moved` event and a `closed` event `{reason, from, via: "hand"}` with the
actor. It keeps its `fix_plan_id` and `fix_ref`, and an issue on cancelled work can be closed too. A
blank, missing or too long reason is `VALIDATION`. An issue that is `done` or `wontfix` is `CONFLICT`
and the message names its status. Report a refusal, never work around it.

**Reopen: `reopen_issue`.** It moves a `done` or `wontfix` issue to `open`. No reason is needed: the
history is the ordinary `moved` event, and a `done` issue keeps its `fix_plan_id` and `fix_ref`. An
`open` or `in-progress` issue is `CONFLICT`, naming its status. It is `CONFLICT` too, naming the row,
while the issue's own project, requirement or plan is cancelled: reopen that work first. Reopening
the work alone never reopens an issue.

```text
reopen_issue {"actor": "orchestrator", "key": "ISSUE-007", "expect_status": "wontfix"}
```

**An issue filed on cancelled work after the cancel stays open, and every list the guild reads
(`v_open_issues`, the brief) hides it: find it and close it with a reason.** The server does not
refuse such an issue, and a cancel closes only what is open when it happens. On close-as `close-issue`
the breach `issue-open-on-cancelled-work` of `check_invariants` names it (*Set up and report* and
*Shift* say when to read it). Close each one with `close_issue` and a reason such as `PLAN-014 is
cancelled: the issue was filed on cancelled work`.

**close-as `update-issue` (contract 4.0.x and 4.1.x): the old way.** The server has no `close_issue`
and no `reopen_issue`, so never call them. To drop an issue, move it with `update_issue` to `wontfix`
and put the reason in `body` (the reason is then not in a `closed` event, because the server writes
none). To take it back, `update_issue` to `open`.

```text
update_issue {"actor": "orchestrator", "key": "ISSUE-007", "expect_status": "open",
              "status": "wontfix", "body": "<the issue text, then: Dropped by the user: <reason>>"}
```

Never put the contract in a config key or guess it: close-as is the session fact of `kumiai.md` 0.6.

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

A goal that holds a project waiting for human review (Kumiai 4.1 or later) is not complete, so
`v_goals_complete` does not list it and Step 7 never offers to close it.

---

## Wrap up (Step 8)

```text
read_view v_projects_proposed
read_view v_goals_complete
read_view v_plans_stuck
read_view v_plans_blocked
read_view v_open_issues
read_view v_projects_for_human_review          only when finish-as is for-human-review
set_state {"actor": "orchestrator", "key": "last-checkin", "value": "<now>"}
```

On Kumiai 4.1 or later, name every project in `v_projects_for_human_review` by id and title and
say since when it waits (`waiting_since`) and its pull request address when it has one. They go
under what waits on the user, never in the count of finished projects, and the session summary line
gains `waiting for human review: {n}` beside `reviewed` and `documented`. On a 4.0.0 server do not read the view and
print no such line.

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

**Preflight: issues filed on cancelled work** (close-as `close-issue`, contract 4.2.0 or later). After
the reads of `v_brief`, call `check_invariants {"workspace": "<ws>"}` and take the rows of the breach
`issue-open-on-cancelled-work` (see *Set up and report*). Close each issue once, without asking, with
`close_issue` and a reason such as "PLAN-014 is cancelled: the issue was filed on cancelled work", and
list it in the morning report. Below 4.2.0 skip it.

**Close the shift:**

```text
record_event {"actor": "orchestrator", "verb": "ended", "subject_type": "shift",
              "subject_id": "<the started subject_id>",
              "payload": {"reason": "needs-user", "note": "<text>", "projects": 2, "minutes": 48}}
```

`reason` comes only from the table in `guild:shift`.

**The morning report** reads `v_recent_activity` where `ts >=` the `started` event's `ts`, then
`v_projects_proposed`, `v_plans_stuck`, `v_plans_blocked`, `v_open_issues` and `v_goals_complete`,
and, on Kumiai 4.1 or later, `v_projects_for_human_review`: a project that waits is named under what
waits on the user, since when, and is not counted as done.

---

## Check the board

After a step that should leave the board as it was, or at the end of a run:
`check_invariants {"workspace": "<ws>"}`, with `fingerprint` taken before and after
(`kumiai.md` 4.23). A failure is reported with its rows, never repaired by hand.
