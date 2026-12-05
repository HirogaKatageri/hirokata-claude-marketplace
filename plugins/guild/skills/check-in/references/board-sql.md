# Board SQL for the orchestrator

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

An issue the user wants to drop: `status = 'wontfix'`, with the reason in its `body`.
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

After the fix plans exist and are linked. They need no approval:

```sql
UPDATE requirement SET status = 'open'
 WHERE id IN (SELECT requirement_id FROM plan WHERE id IN ('PLAN-031', 'PLAN-032'))
   AND status = 'done'
RETURNING id;

UPDATE project SET status = 'approved', reviewed_by = NULL, reviewed_at = NULL, documented_at = NULL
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
