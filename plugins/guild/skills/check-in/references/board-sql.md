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

The exact writes check-in and shift make. Every block starts with the same two lines,
because `foreign_keys` is per connection and the actor labels every event:

```sql
PRAGMA foreign_keys = ON;
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';
```

`<now>` means `strftime('%Y-%m-%dT%H:%M:%SZ', 'now')`. `<hex>` means free text sent as
`CAST(x'<hex>' AS TEXT)`, never as a quoted string.

---

## Next id

```sql
SELECT 'ISSUE-' || printf('%03d',
       COALESCE(MAX(CAST(substr(id, instr(id, '-') + 1) AS INTEGER)), 0) + 1)
  FROM issue;
```

The same form works for `GOAL-`, `PROJ-`, `REQ-` and `PLAN-`.

---

## Read back

After an agent reports, before you believe it:

```sql
SELECT id, goal_id, status, title FROM project WHERE goal_id = ?;
SELECT id, project_id, title FROM requirement WHERE project_id = ?;
SELECT pl.id, pl.requirement_id, pl.kind, pl.title,
       COALESCE((SELECT group_concat(capability, '+') FROM plan_capability WHERE plan_id = pl.id), '') AS needs
  FROM plan pl JOIN requirement r ON r.id = pl.requirement_id WHERE r.project_id = ?;
```

---

## Project card

What Step 3 shows for one proposed project:

```sql
SELECT json_object('id', p.id, 'title', p.title, 'goal', g.id || ' ' || g.title,
                   'body', p.body,
                   'depends_on', COALESCE((SELECT group_concat(depends_on, ', ')
                                             FROM project_dependency WHERE project_id = p.id), ''))
  FROM project p JOIN goal g ON g.id = p.goal_id WHERE p.id = 'PROJ-002';

SELECT json_object('id', r.id, 'title', r.title, 'acceptance', r.body)
  FROM requirement r WHERE r.project_id = 'PROJ-002' ORDER BY r.priority, r.created_at, r.id;

SELECT json_object('id', pl.id, 'requirement', pl.requirement_id, 'title', pl.title,
       'needs', COALESCE((SELECT group_concat(capability, ' + ') FROM plan_capability
                           WHERE plan_id = pl.id), ''),
       'files', json(pl.files),
       'depends_on', COALESCE((SELECT group_concat(depends_on, ', ') FROM plan_dependency
                                WHERE plan_id = pl.id), ''))
  FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
 WHERE r.project_id = 'PROJ-002' ORDER BY pl.priority, pl.created_at, pl.id;

-- a project that came back from a stopped run
SELECT id, requirement_id, title, body FROM issue
 WHERE project_id = 'PROJ-002' AND source = 'requirement' AND status IN ('open', 'in-progress');
```

For the card show only the first paragraph of each plan body. Show everything when the user asks
to see a plan.

---

## Propose, approve, send back

```sql
-- a fully written draft, roster checked
UPDATE project SET status = 'proposed' WHERE id = 'PROJ-002' AND status = 'draft'
RETURNING id, status;

-- approve (check-in: 'user'. shift: 'orchestrator')
UPDATE project SET status = 'approved', approved_by = 'user', approved_at = <now>
 WHERE id = 'PROJ-002' AND status = 'proposed'
RETURNING id, status, approved_by;

-- the approval answers any stop issues
UPDATE issue SET status = 'done', fix_ref = 'user approved'
 WHERE project_id = 'PROJ-002' AND source = 'requirement' AND status IN ('open', 'in-progress')
RETURNING id, status;

-- request changes: back to the writers
UPDATE project SET status = 'draft' WHERE id = 'PROJ-002' AND status = 'proposed'
RETURNING id, status;
```

If the user's changes alter requirements, send them to the project-manager. If they alter plans,
send them to the strategist. A project that goes back to `draft` must have a plan under every
requirement and a capability on every plan before it can be proposed again.

---

## Start a run

Record the shape when you start. The builders then move their own plans:

```sql
UPDATE project SET shape = 'single' WHERE id = 'PROJ-002' AND status IN ('approved', 'in-progress')
RETURNING id, shape;
```

---

## Reset a plan

A plan nobody is running goes back to `open`. Only plans that are `in-progress`:

```sql
UPDATE plan SET status = 'open', claimed_by = NULL, started_at = NULL
 WHERE id = 'PLAN-014' AND status = 'in-progress'
RETURNING id, status;
```

---

## File an issue

When a plan fails. The agent's reason goes in `body`, and `found_by` is the agent that failed:

```sql
INSERT INTO issue (id, project_id, requirement_id, plan_id, source, severity,
                   title, body, found_by, created_at, updated_at)
SELECT (SELECT 'ISSUE-' || printf('%03d',
               COALESCE(MAX(CAST(substr(id, instr(id, '-') + 1) AS INTEGER)), 0) + 1) FROM issue),
       r.project_id, pl.requirement_id, pl.id, 'execution', 'major',
       CAST(x'<hex of: PLAN-014 failed: {short reason}>' AS TEXT),
       CAST(x'<hex of the agent report>' AS TEXT),
       COALESCE(pl.claimed_by, 'unknown'), <now>, <now>
  FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
 WHERE pl.id = 'PLAN-014'
RETURNING id;
```

Selecting from `plan` means a wrong plan id inserts nothing, instead of an issue pointing nowhere.

---

## Requirement stop

The builder files its own `requirement` issue. If it ended without one, file it for it, then:

```sql
-- 1. every plan still running goes back to open (plans that are done stay done)
UPDATE plan SET status = 'open', claimed_by = NULL, started_at = NULL
 WHERE status = 'in-progress'
   AND requirement_id IN (SELECT id FROM requirement WHERE project_id = 'PROJ-002')
RETURNING id;

-- 2. the project goes back to the user
UPDATE project SET status = 'proposed'
 WHERE id = 'PROJ-002' AND status IN ('approved', 'in-progress')
RETURNING id, status;
```

A requirement stuck `in-progress` is fine: the triggers move it on again when a plan restarts.

---

## Link a fix plan

```sql
UPDATE issue SET fix_plan_id = 'PLAN-031', status = 'in-progress'
 WHERE id IN ('ISSUE-004', 'ISSUE-007') AND status = 'open'
RETURNING id, status, fix_plan_id;
```

When the fix plan reaches `done`, close its issues:

```sql
UPDATE issue SET status = 'done'
 WHERE fix_plan_id = 'PLAN-031' AND status = 'in-progress'
RETURNING id, status;
```

An issue the user wants to drop is closed with a reason: see **Close or reopen an issue** below.
Check-in only.

---

## Review scope

The requirements of a finished project, each with the files of its done plans:

```sql
SELECT r.id, r.title,
       (SELECT json_group_array(DISTINCT f.value)
          FROM plan p, json_each(p.files) f
         WHERE p.requirement_id = r.id AND p.status = 'done') AS files
  FROM requirement r
 WHERE r.project_id = 'PROJ-002'
 ORDER BY r.priority, r.created_at, r.id;

-- how many plans and capability groups, for the reviewer split
SELECT COUNT(*) AS plans,
       (SELECT COUNT(DISTINCT capability) FROM plan_capability c JOIN plan p ON p.id = c.plan_id
         JOIN requirement r ON r.id = p.requirement_id WHERE r.project_id = 'PROJ-002') AS capabilities
  FROM plan p JOIN requirement r ON r.id = p.requirement_id WHERE r.project_id = 'PROJ-002';
```

---

## Filing the merged findings

One statement per merged finding, all in one script. `found_by` names every lens that reported
it.

```sql
INSERT INTO issue (id, project_id, requirement_id, plan_id, source, severity,
                   title, body, file, line, found_by, created_at, updated_at)
SELECT (SELECT 'ISSUE-' || printf('%03d',
               COALESCE(MAX(CAST(substr(id, instr(id, '-') + 1) AS INTEGER)), 0) + 1) FROM issue),
       p.id, 'REQ-004', 'PLAN-011', 'review', 'major',
       CAST(x'<hex title>' AS TEXT), CAST(x'<hex body>' AS TEXT),
       'src/lib/server/users.ts', 42, 'reviewer:edge-cases+security',
       <now>, <now>
  FROM project p
 WHERE p.id = 'PROJ-002'
   AND EXISTS (SELECT 1 FROM requirement r WHERE r.id = 'REQ-004' AND r.project_id = p.id)
   AND EXISTS (SELECT 1 FROM plan pl WHERE pl.id = 'PLAN-011' AND pl.requirement_id = 'REQ-004')
RETURNING id, severity, title;
```

The two `EXISTS` lines stop a finding from pointing at a requirement or plan of another project.
Drop the one whose value is `NULL`, and write `NULL` in its column. No row back means the finding
named something outside the project: file it again with that field `NULL`.

---

## Close a review

```sql
UPDATE project SET reviewed_by = 'reviewer', reviewed_at = <now>,
                   review_rounds = review_rounds + 1
 WHERE id = 'PROJ-002' AND status = 'done' AND reviewed_at IS NULL
RETURNING id, reviewed_by, review_rounds;
```

The database refuses it when `reviewed_by` names an agent that built a plan in the project.

## Reopen for fixes

After the fix plans exist and are linked. They need no approval. **A fix plan cannot start while
its project is `done`** (the database refuses a plan that starts in a project that is not approved
or in progress), so move the project back to `in-progress` first and clear the three review and
documentation marks, as on Kumiai:

```sql
UPDATE requirement SET status = 'open'
 WHERE id IN (SELECT requirement_id FROM plan WHERE id IN ('PLAN-031', 'PLAN-032'))
   AND status = 'done'
RETURNING id;

UPDATE project SET status = 'in-progress', reviewed_by = NULL, reviewed_at = NULL, documented_at = NULL
 WHERE id = 'PROJ-002' AND status = 'done'
RETURNING id, status;
```

`review_rounds` is kept, so the next review knows it is the second.

## Close the documentation

Check the librarian's work first:

```sql
SELECT slug, kind, status, title FROM doc WHERE project_id = 'PROJ-002';
SELECT slug, group_concat(tag, ' ') FROM doc_tag
 WHERE slug IN (SELECT slug FROM doc WHERE project_id = 'PROJ-002') GROUP BY slug;
SELECT from_slug, rel, to_slug FROM doc_edge
 WHERE from_slug IN (SELECT slug FROM doc WHERE project_id = 'PROJ-002');
```

No doc at all means the documentation did not happen. Do not set `documented_at`. Report it.

```sql
UPDATE project SET documented_at = <now>
 WHERE id = 'PROJ-002' AND reviewed_at IS NOT NULL AND documented_at IS NULL
RETURNING id, documented_at;
```

When the librarian reports that a new doc replaces an old one, the `supersedes` edge is its write
and the old doc's status is yours:

```sql
UPDATE doc SET status = 'superseded'
 WHERE slug = 'old-users' AND status = 'current'
   AND EXISTS (SELECT 1 FROM doc_edge WHERE rel = 'supersedes' AND to_slug = 'old-users')
RETURNING slug, status;
```

---

## Cancel work

Work that will not be built is cancelled with a reason, never renamed and never left open. The
reason is 1 to 500 characters after trimming (spaces, tabs, line breaks and the other Unicode
spaces, such as the no-break space), with no NUL. It is kept in the `cancelled` event of every row
that was cancelled. Only the orchestrator, or the user, cancels. Write the reason in the same script,
just before the move. The key must be the id of the row you cancel:

```sql
PRAGMA foreign_keys = ON;
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';
INSERT OR REPLACE INTO guild_state (key, value)
VALUES ('cancel', json_object('key', 'PROJ-003', 'reason', CAST(x'<hex>' AS TEXT)));
UPDATE project SET status = 'cancelled'
 WHERE id = 'PROJ-003' AND status NOT IN ('done', 'cancelled')
RETURNING id, status;
DELETE FROM guild_state WHERE key = 'cancel';
```

The last line is harmless when the board already deleted the reason. It matters when the cancel
changed nothing: a refused cancel leaves its reason behind, and a later cancel would reuse it.

Use the table of the level: `goal`, `project`, `requirement` or `plan`. Zero rows back, or an error
line, means nothing was cancelled (a done row, a cancelled row, or a reason the database refused).

- **Cancel a whole project at the project.** The cascade cancels its requirements and plans that
  are not done, in one step. Never cancel them one by one. A goal cancels its projects the same way.
- **A cancel closes the issues of the cancelled work (version 14).** In the same statement, every
  issue that is `open` or `in-progress` and whose own project, requirement or plan is cancelled
  (directly or through the cascade) becomes `wontfix`. It gets the ordinary `moved` event and then a
  `closed` event `{reason, from, via: "cancel", by}`, where `by` is the row you cancelled and the
  reason reads `<KEY> was cancelled: <reason>` (cut to 500 characters). A goal closes none itself:
  its projects do, and an issue on a `done` project stays as it is. A `done` or `wontfix` issue, one
  linked only by `fix_plan_id` to a cancelled plan, and a closed issue's `fix_plan_id` and
  `fix_ref` are left as they are. A cancel that changes nothing closes nothing. Do not close these
  issues again and do not plan a fix for them. An issue filed after the cancel is not closed: it
  stays `open`, `guild:validate` names it (`issue-open-on-cancelled-work`), and you close it with a
  reason (below).
- **Read what it did** from the events of the direct row (`cascaded` counts the rows by level,
  `issues` is the number of issues closed, left out when zero) and of the rows cancelled with it
  (`by` names the direct row):

```sql
SELECT subject_type, subject_id, json_extract(payload, '$.reason') AS reason,
       json_extract(payload, '$.cascaded') AS cascaded, json_extract(payload, '$.by') AS by
  FROM event
 WHERE verb = 'cancelled' AND (subject_id = 'PROJ-003' OR json_extract(payload, '$.by') = 'PROJ-003')
 ORDER BY id;
```

- **Plans that wait.** A plan or project that depends on cancelled work stays blocked
  (`v_unfinished_deps` has `dep_status` `cancelled`). Tell the user, then remove the dependency or
  reopen the cancelled row.

## Bring cancelled work back

Reopen with the reopen word of the level (`open` for a goal, requirement or plan, `draft` for a
project), parent first. A child is refused while its parent is cancelled or done, and a reopen
moves nothing below the row. A reopened project loses its approval: propose it (Step 2.1) and have
it approved again (Step 3). A reopen of cancelled work reopens no issue: an issue a cancel closed
stays `wontfix` until it is reopened by hand (below).

```sql
UPDATE project SET status = 'draft' WHERE id = 'PROJ-003' AND status = 'cancelled'
RETURNING id, status;
```

## Close or reopen an issue

Two moves, written once here. They are the local equivalent of `close_issue` and of `reopen_issue`
on a Kumiai 4.2.0 or later server, with the same guards and the same events. The Kumiai page
(`board-kumiai.md`) says the same rule in the same words.

**Close with a reason: the local equivalent of `close_issue`.** It closes an `open` or
`in-progress` issue as `wontfix` with a required reason of 1 to 500 characters after trimming
(spaces, tabs, line breaks and the other Unicode spaces), with no NUL character. Write the reason in
the same script, just before the move, as for a cancel. The key must be the issue you close. The
issue keeps its `fix_plan_id` and `fix_ref`, and an issue on cancelled work can be closed too.

```sql
PRAGMA foreign_keys = ON;
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';
INSERT OR REPLACE INTO guild_state (key, value)
VALUES ('close', json_object('key', 'ISSUE-007', 'reason', CAST(x'<hex>' AS TEXT)));
UPDATE issue SET status = 'wontfix' WHERE id = 'ISSUE-007'
RETURNING id, status;
DELETE FROM guild_state WHERE key = 'close';
```

The issue gets the ordinary `moved` event and a `closed` event `{reason, from, via: "hand"}` with
the actor label. The board deletes the `close` row when the close happens. A refused close leaves it
behind, so the last line deletes it: a later close would reuse it.

- A blank, all-space, missing, over-long or NUL reason is refused, and nothing is written. The error
  line says the close needs a reason.
- An issue that is `done` or `wontfix` is refused, and the error line names its status
  (`ISSUE-007 is done: only an open or in-progress issue can be closed`).
- An error line, or zero rows back (no such issue), means nothing was closed. Do not add a status test to the
  `WHERE`: the board's refusal is what names the status.
- Never put the reason in the issue `body` for this. A plain `UPDATE issue SET status = 'wontfix'`
  with no `close` row stays possible, as `update_issue` allows on Kumiai, and its `closed` event
  then has no reason. Do not use it to drop an issue.
- A move to `done` is unchanged: it needs a fix plan or a fix reference.

**Reopen: the local equivalent of `reopen_issue`.** It moves a `done` or `wontfix` issue to `open`.
No reason is needed: the history is the ordinary `moved` event, and a `done` issue keeps its
`fix_plan_id` and `fix_ref`. An `open` or `in-progress` issue is refused, naming its status. The `reopen` row is what tells the board this move is a reopen, so an ordinary move of an
open or in-progress issue is never refused:

```sql
PRAGMA foreign_keys = ON;
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';
INSERT OR REPLACE INTO guild_state (key, value) VALUES ('reopen', json_object('key', 'ISSUE-007'));
UPDATE issue SET status = 'open' WHERE id = 'ISSUE-007'
RETURNING id, status;
DELETE FROM guild_state WHERE key = 'reopen';
```

A `done` or `wontfix` issue is refused while the issue's own project, requirement or plan is `cancelled`,
however it is moved, and the error line names the row: reopen that work first (`issue ISSUE-007 cannot be
reopened: its plan PLAN-014 is cancelled, reopen the plan first`). Reopen the work (Bring cancelled
work back), then the issue. Reopening the work alone never reopens an issue.

**An issue filed on cancelled work after the cancel stays open, and every list the guild reads
(`v_open_issues`, the brief) hides it: find it and close it with a reason.** The board does not
refuse such an issue, and a cancel closes only what is open when it happens. This read lists them
(the invariant `issue-open-on-cancelled-work` of `${CLAUDE_PLUGIN_ROOT}/docs/expectations.md` names the same issues).
Close each row with the statements above, with a reason such as `PLAN-014 is cancelled: the issue
was filed on cancelled work`:

```sql
SELECT i.id, i.status, w.level, w.row_id, w.cancelled_key, i.title
  FROM v_issue_cancelled_row w JOIN issue i ON i.id = w.issue_id
 WHERE i.status IN ('open', 'in-progress') ORDER BY i.id;
```

## Standing goal

A goal that must stay open has `auto_close` 0, so the board never closes it. Set it when the goal
is made, or later. Setting it closes nothing and writes no event:

```sql
UPDATE goal SET auto_close = 0 WHERE id = 'GOAL-003' RETURNING id, auto_close;
SELECT id, title FROM goal WHERE auto_close = 0;
```
