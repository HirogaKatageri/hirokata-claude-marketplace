# The canonical queries

**Contents**

- 0. The preamble
- 1. Create
- 2. Move through status
- 3. The daily reads
- 4. The library
- 5. The roster
- 6. Things not to do

Copy from here. Every statement was run against `tursodb` with `schema.sql` (version 14)
applied. This page is for a local board. The statuses of every level are listed once, in
`schema.md` (section Statuses). This page does not repeat that list. Read a view before you write your own version of its
rule.

`<now>` means `strftime('%Y-%m-%dT%H:%M:%SZ', 'now')`. `<hex>` means free text sent as
`CAST(x'<hex of the text>' AS TEXT)`.

---

## 0. The preamble

Every script that writes starts with:

```sql
PRAGMA foreign_keys = ON;
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';
```

`foreign_keys` is per connection and defaults to off. `actor` is the label every trigger copies
into `event.actor`. A builder writes its own agent name there.

Free text crosses as hex:

```bash
export PATH="$HOME/.turso:$PATH"
hex=$(printf '%s' "$title" | xxd -p | tr -d '\n')      # from a variable
hex=$(xxd -p < body.md | tr -d '\n')                   # from a file, better
```

Use `printf '%s'`, never `echo`. Never pass the value itself through `$( )`, which removes
trailing newlines. An empty string is `''`. Ids, enum words, agent names, capabilities and
timestamps you made are safe as plain quoted text.

Read one value byte for byte by selecting one column: `SELECT body FROM requirement WHERE id = 'REQ-001';`

---

## 1. Create

### The next id

```sql
SELECT 'PLAN-' || printf('%03d',
       COALESCE(MAX(CAST(substr(id, instr(id, '-') + 1) AS INTEGER)), 0) + 1)
  FROM plan;
```

The same form works for `goal` (`GOAL-`), `project` (`PROJ-`), `requirement` (`REQ-`) and
`issue` (`ISSUE-`). Put the SQL in a quoted heredoc so the shell cannot eat the `%`.

### Goal, project, requirement

```sql
INSERT INTO goal (id, title, body, success_criteria, priority, created_at, updated_at)
VALUES ('GOAL-001', <hex>, <hex>, <hex>, 2, <now>, <now>) RETURNING id;

-- always `draft`. The user approves it later (section 2)
INSERT INTO project (id, goal_id, title, body, priority, created_at, updated_at)
SELECT 'PROJ-001', g.id, <hex>, <hex>, 2, <now>, <now>
  FROM goal g WHERE g.id = 'GOAL-001' RETURNING id, status;

INSERT INTO requirement (id, project_id, title, body, priority, created_at, updated_at)
SELECT 'REQ-001', p.id, <hex>, <hex>, 2, <now>, <now>
  FROM project p WHERE p.id = 'PROJ-001' RETURNING id;
```

`success_criteria` may not be empty. `FROM parent WHERE ...` is the check: a wrong parent id
writes nothing and prints nothing.

### Plan, with capabilities and files

```sql
INSERT INTO plan (id, requirement_id, kind, title, body, files, priority, created_at, updated_at)
SELECT 'PLAN-001', r.id, 'build', <hex>, <hex>,
       '["src/lib/users.ts","src/lib/users.test.ts"]', 2, <now>, <now>
  FROM requirement r WHERE r.id = 'REQ-001' RETURNING id, kind, status;

INSERT INTO plan_capability (plan_id, capability)
SELECT p.id, 'implement' FROM plan p WHERE p.id = 'PLAN-001' RETURNING plan_id, capability;
```

`kind` is `build` or `fix`. `files` is a JSON array. A capability is lowercase letters, digits
and `-`, and starts with a letter. A plan has no agent column: the orchestrator picks the agent
whose frontmatter covers every capability (section 5).

### Dependencies

```sql
-- PLAN-002 waits for PLAN-001. Both plans must exist
INSERT INTO plan_dependency (plan_id, depends_on)
SELECT a.id, b.id FROM plan a, plan b WHERE a.id = 'PLAN-002' AND b.id = 'PLAN-001'
RETURNING plan_id, depends_on;

-- PROJ-002 waits for PROJ-001
INSERT INTO project_dependency (project_id, depends_on)
SELECT a.id, b.id FROM project a, project b WHERE a.id = 'PROJ-002' AND b.id = 'PROJ-001'
RETURNING project_id, depends_on;
```

The database refuses a self dependency. It does not see a loop (A to B to A), so check by
reading `v_plans_blocked`: a plan that waits forever may be in one.

### Issue, work log

```sql
INSERT INTO issue (id, project_id, requirement_id, plan_id, source, severity, title, body,
                   found_by, created_at, updated_at)
SELECT 'ISSUE-001', r.project_id, r.id, pl.id, 'discovered', 'minor', <hex>, <hex>,
       'developer', <now>, <now>
  FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
 WHERE pl.id = 'PLAN-001' RETURNING id;

INSERT INTO plan_log (plan_id, ts, agent, entry)
SELECT p.id, <now>, 'developer', <hex> FROM plan p WHERE p.id = 'PLAN-001' RETURNING id;
```

`source` is `review`, `execution`, `discovered`, `requirement` or `user`. An `execution`
issue must name a plan, and a `requirement` issue must name a requirement. An issue marked
`done` needs `fix_plan_id` or a `fix_ref`.

---

## 2. Move through status

Who moves what. A builder moves only the status of its own plan. The orchestrator moves
everything else. Check-in approves with `user`, and shift with `orchestrator`.

### Propose and approve a project

```sql
SELECT id, requirements, plans, title FROM v_projects_to_propose;

UPDATE project SET status = 'proposed' WHERE id = 'PROJ-001' AND status = 'draft'
RETURNING id, status;

UPDATE project SET status = 'approved', approved_by = 'user', approved_at = <now>
 WHERE id = 'PROJ-001' AND status = 'proposed' RETURNING id, status, approved_by;
```

Send changes back with `SET status = 'draft' WHERE status = 'proposed'`. Setting `approved`
without `approved_by` and `approved_at` is refused.

### A builder runs a plan

```sql
SELECT id, needs, files, title FROM v_plans_ready;

UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = <now>
 WHERE id = 'PLAN-001' AND status = 'open' RETURNING id, status;

UPDATE plan SET status = 'done', finished_at = <now>
 WHERE id = 'PLAN-001' AND status = 'in-progress' RETURNING id, status;
```

A plan cannot leave `open` while its project is not approved or in progress: the database
stops it. Starting the first plan moves its requirement, its project and its goal to
`in-progress`. Finishing the last plan of a requirement moves the requirement to `done`, and
finishing the last requirement moves the project to `done`. Nobody writes those moves.

### A plan fails

The plan stays `in-progress`. The orchestrator files an `execution` issue:

```sql
INSERT INTO issue (id, project_id, requirement_id, plan_id, source, severity, title, body,
                   found_by, created_at, updated_at)
SELECT 'ISSUE-002', r.project_id, r.id, pl.id, 'execution', 'major', <hex>, <hex>,
       COALESCE(pl.claimed_by, 'unknown'), <now>, <now>
  FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
 WHERE pl.id = 'PLAN-001' RETURNING id;

SELECT id, issue_id, issue_title FROM v_plans_stuck;
```

To run it again, reset the plan and close the issue:

```sql
UPDATE plan SET status = 'open', claimed_by = NULL, started_at = NULL
 WHERE id = 'PLAN-001' AND status = 'in-progress' RETURNING id, status;

UPDATE issue SET status = 'done', fix_ref = 'plan reset' WHERE id = 'ISSUE-002' RETURNING id;
```

### A requirement is wrong: stop the run

The builder files an issue with `source = 'requirement'`. Then the orchestrator resets running
plans (done plans stay done) and gives the project back to the user:

```sql
UPDATE plan SET status = 'open', claimed_by = NULL, started_at = NULL
 WHERE status = 'in-progress'
   AND requirement_id IN (SELECT id FROM requirement WHERE project_id = 'PROJ-001')
RETURNING id;

UPDATE project SET status = 'proposed'
 WHERE id = 'PROJ-001' AND status IN ('approved', 'in-progress') RETURNING id, status;
```

`v_projects_proposed` shows it with `stop_issues` above 0. The new approval answers the issue:

```sql
UPDATE issue SET status = 'done', fix_ref = 'user approved'
 WHERE project_id = 'PROJ-001' AND source = 'requirement' AND status IN ('open', 'in-progress')
RETURNING id;
```

### Cancel work, and bring it back

Dropped work is cancelled with a reason of 1 to 500 characters. It is never renamed and never left
open. Write the reason first (in the same script), then move the status. The rules are in
`schema.md` (Cancelled work). On Kumiai the same move is
`update_*` with `status: cancelled` and `reason` (`kumiai.md` 4.24).

```sql
INSERT OR REPLACE INTO guild_state (key, value)
VALUES ('cancel', json_object('key', 'PROJ-001', 'reason', <hex>));

UPDATE project SET status = 'cancelled'
 WHERE id = 'PROJ-001' AND status NOT IN ('done', 'cancelled') RETURNING id, status;

DELETE FROM guild_state WHERE key = 'cancel';
```

The last line keeps a refused cancel from leaving its reason behind (`board-sql.md`, *Cancel work*).
Cancelling a project cancels its requirements and plans (do not cancel them one by one). Read
what it did from the `cancelled` events:

```sql
SELECT subject_type, subject_id, payload FROM event
 WHERE verb = 'cancelled' AND (subject_id = 'PROJ-001' OR json_extract(payload, '$.by') = 'PROJ-001')
 ORDER BY id;
```

Bring it back with the reopen word of its level (goal, requirement and plan: `open`, project:
`draft`). Reopen the parent first. A reopened project needs approval again.

```sql
UPDATE project SET status = 'draft' WHERE id = 'PROJ-001' AND status = 'cancelled' RETURNING id, status;
```

Read the cancelled work and its reason:

```sql
SELECT subject_type, subject_id, subject_title, phrase, json_extract(payload, '$.reason') AS reason
  FROM v_recent_activity WHERE verb = 'cancelled' LIMIT 50;

-- the reason of one row is the reason of its LATEST cancelled event
SELECT json_extract(payload, '$.reason') FROM event
 WHERE verb = 'cancelled' AND subject_type = 'plan' AND subject_id = 'PLAN-001'
 ORDER BY id DESC LIMIT 1;

-- how much of each kind is cancelled
SELECT id, projects_cancelled FROM v_goal_progress WHERE projects_cancelled > 0;
SELECT id, requirements_cancelled FROM v_project_progress WHERE requirements_cancelled > 0;
SELECT id, plans_cancelled FROM v_requirement_progress WHERE plans_cancelled > 0;
```

### Staffing, review, fixes, documentation, goal

```sql
-- when the run starts. shape is single, parallel or workflow
UPDATE project SET shape = 'single' WHERE id = 'PROJ-001' AND status IN ('approved', 'in-progress')
RETURNING id, shape;

SELECT id, review_rounds, title FROM v_projects_to_review;

-- the reviewer is refused when it built a plan in this project
UPDATE project SET reviewed_by = 'reviewer', reviewed_at = <now>, review_rounds = review_rounds + 1
 WHERE id = 'PROJ-001' AND status = 'done' AND reviewed_at IS NULL
RETURNING id, reviewed_by, review_rounds;

-- a fix plan resolves issues: link it, then reopen the project
UPDATE issue SET fix_plan_id = 'PLAN-009', status = 'in-progress'
 WHERE id = 'ISSUE-003' AND status = 'open' RETURNING id, fix_plan_id;

UPDATE requirement SET status = 'open'
 WHERE id = (SELECT requirement_id FROM plan WHERE id = 'PLAN-009') AND status = 'done'
RETURNING id;

-- fix plans cannot run on a done project: move it back to in-progress and clear the three stamps
UPDATE project SET status = 'in-progress', reviewed_by = NULL, reviewed_at = NULL, documented_at = NULL
 WHERE id = 'PROJ-001' AND status = 'done' RETURNING id, status;

-- when the fix plan is done, close its issues
UPDATE issue SET status = 'done' WHERE fix_plan_id = 'PLAN-009' AND status = 'in-progress'
RETURNING id;

-- after the librarian has written docs
UPDATE project SET documented_at = <now>
 WHERE id = 'PROJ-001' AND reviewed_at IS NOT NULL AND documented_at IS NULL
RETURNING id, documented_at;

-- the board closes a complete goal when a project changes. A complete goal still listed waits for a person
-- (a standing goal, or one the board has not closed). Zero rows back: it was already closed or cancelled
SELECT id, success_criteria, auto_close FROM v_goals_complete;
UPDATE goal SET status = 'done' WHERE id = 'GOAL-001' AND status IN ('open', 'in-progress') RETURNING id, status;

-- a standing goal that is never finished by itself
UPDATE goal SET auto_close = 0 WHERE id = 'GOAL-001' RETURNING id, auto_close;
```

Fix plans need no new approval. `review_rounds` is kept when a project reopens. Close an issue
you will not fix with a reason, and take it back, as `board-sql.md` § *Close or reopen an issue* says:
the reason goes in a `close` request row, never in `body`.

---

## 3. The daily reads

```sql
SELECT fact, value FROM v_brief;
SELECT * FROM v_goal_progress;
SELECT * FROM v_project_progress;
SELECT * FROM v_projects_proposed;   -- waits for the user. stop_issues > 0 means a stopped run
SELECT * FROM v_projects_ready;      -- approved or running, dependencies done
SELECT * FROM v_plans_ready;         -- the dispatch set
SELECT * FROM v_plans_blocked;       -- open plans that wait, and on what
SELECT * FROM v_plans_running;       -- a large `minutes` means the agent died
SELECT * FROM v_plans_stuck;         -- failed plans
SELECT * FROM v_open_issues;
SELECT * FROM v_issues_without_fix;
SELECT * FROM v_projects_to_review;
SELECT * FROM v_projects_to_document;
```

What still needs writing: `v_goals_without_projects`, `v_projects_without_requirements`,
`v_requirements_without_plans`, `v_plans_without_capabilities`. All of them, and the dispatch,
proposal and "open" views, leave cancelled work out. These three must always be
empty: `v_issue_mismatch`, `v_review_conflicts`, `v_plans_out_of_turn`.

What moved since the last check-in:

```sql
SELECT ts, actor, verb, subject_type, subject_id, subject_title, phrase
  FROM v_recent_activity
 WHERE ts >= COALESCE(NULLIF((SELECT value FROM guild_state WHERE key = 'last-checkin'), 'null'), '')
 LIMIT 50;
```

Start a session by writing the time back:

```sql
UPDATE guild_state SET value = <now> WHERE key = 'last-checkin' RETURNING value;
```

Flatten free text in a list read, or use `json_object`. See `tursodb-gotchas.md` section 3.

---

## 4. The library

A `doc` is a node. A `doc_edge` is a typed link between two docs. A `doc_tag` is a keyword. The
librarian writes docs, tags and edges. The orchestrator retires a superseded doc.

### Write a doc

```sql
INSERT INTO doc (slug, project_id, title, body, kind, status, author, created_at, updated_at)
VALUES ('user-registration', 'PROJ-001', <hex>, <hex>, 'technical', 'current', 'librarian', <now>, <now>)
ON CONFLICT(slug) DO UPDATE SET
  title = excluded.title, body = excluded.body, kind = excluded.kind,
  author = excluded.author, updated_at = <now>
RETURNING slug;
```

`kind` is `business`, `technical`, `decision`, `research`, `runbook` or `reference`. A rewrite
copies the old body into `doc_revision` by trigger. `status` and `created_at` are left out of the
update on purpose: a lifecycle move is deliberate, and a birth date is never reset. `project_id`
may be `NULL` for a doc that belongs to no project.

### Tag

```sql
INSERT INTO doc_tag (slug, tag)
SELECT d.slug, 'auth' FROM doc d WHERE d.slug = 'user-registration'
ON CONFLICT(slug, tag) DO NOTHING RETURNING slug, tag;

SELECT * FROM v_doc_tags;        -- the vocabulary: reuse these words
```

A tag is lowercase letters, digits and `-`.

### Link

```sql
INSERT INTO doc_edge (from_slug, rel, to_slug, note, created_by, created_at)
SELECT a.slug, 'relates-to', b.slug, <hex>, 'librarian', <now>
  FROM doc a, doc b WHERE a.slug = 'password-reset' AND b.slug = 'user-registration'
RETURNING from_slug, rel, to_slug;
```

`rel` is `relates-to`, `refines`, `depends-on`, `supersedes` or `contradicts`. Read an edge
`from --rel--> to`. A doc cannot link to itself. Both slugs are real foreign keys. With a missing
slug, a plain `VALUES` insert fails with an error, and the `SELECT` form above writes nothing and
prints nothing. Keep `RETURNING` so you can tell.

To find what a new doc should link to, look at docs that share its tags:

```sql
SELECT other_slug, shared_tags, tags FROM v_doc_related WHERE slug = 'password-reset';
```

### Supersede

Never edit an old decision to say it is over. Write the new doc, link it, then retire the old
one. The librarian does the first two. The orchestrator does the third.

```sql
INSERT INTO doc (slug, project_id, title, body, kind, status, author, created_at, updated_at)
VALUES ('session-store-v2', 'PROJ-001', <hex>, <hex>, 'decision', 'current', 'librarian', <now>, <now>)
RETURNING slug;

INSERT INTO doc_edge (from_slug, rel, to_slug, note, created_by, created_at)
SELECT a.slug, 'supersedes', b.slug, <hex>, 'librarian', <now>
  FROM doc a, doc b WHERE a.slug = 'session-store-v2' AND b.slug = 'user-registration'
RETURNING from_slug, rel, to_slug;

UPDATE doc SET status = 'superseded'
 WHERE slug = 'user-registration' AND status = 'current'
   AND EXISTS (SELECT 1 FROM doc_edge WHERE rel = 'supersedes' AND to_slug = 'user-registration')
RETURNING slug, status;
```

`v_doc_current` already hides a doc that a current doc supersedes, so readers are safe even
before the third write. The old doc stays, because it is how a reader learns why things changed.

### Neighbors, orphans, history

```sql
-- one hop, both directions
SELECT direction, rel, other_slug, other_title, other_status, note
  FROM v_doc_neighbors WHERE slug = 'password-reset' ORDER BY direction, rel;

SELECT slug, kind, tags, title FROM v_doc_current;
SELECT slug, title FROM v_doc_current WHERE edges = 0;       -- linked to nothing

-- the older text. The live text is in `doc`
SELECT id, replaced_at, title FROM doc_revision WHERE slug = 'password-reset' ORDER BY id DESC;
SELECT body FROM doc_revision WHERE id = 1;
```

There is no `WITH RECURSIVE`. To follow a chain, ask one hop at a time from the caller, stop after
about 20 steps, and stop when you see a slug twice. A chain may loop, since `depends-on` and
`contradicts` can run both ways.

### Search

No full text search exists. Escape the wildcards, backslash first:

```sql
SELECT slug, kind, title FROM doc
 WHERE status <> 'rejected'
   AND lower(title) || char(10) || lower(body) LIKE
       '%' || replace(replace(replace(lower('fail()'), '\', '\\'), '%', '\%'), '_', '\_') || '%'
       ESCAPE '\'
 ORDER BY kind, slug;
```

Refuse an empty query: it matches every row.

---

## 5. The roster

The roster is not in the database. It is the `capabilities:` list in each agent file. For a
plan, read its `needs` from `v_plans_ready`, then pick the agent that covers every capability,
with the fewest capabilities of its own, then by name. `guild:check-in` holds the one definition
of that match. If nobody covers a plan, report the gap. Never change the capabilities to fit.

---

## 6. Things not to do

- Do not write your own version of a rule a view holds.
- Do not move a status that is not yours. A builder moves only its own plan.
- Do not set `approved_by` unless the user approved, or a shift approved as `orchestrator`.
- Do not delete rows. Close an issue with `wontfix` and a reason. Retire a doc with `superseded`.
- Do not build SQL with a shell `printf`. Use a quoted heredoc.
- Do not trust a script that printed no error. Read the row back.
