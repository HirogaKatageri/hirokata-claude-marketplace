# Guild expectation fixtures (schema version 14)

An expectation in `expectations.md` means something only against a known board. These are those
boards. Each fixture is one SQL seed that loads into a fresh schema 14 board on its own. No fixture
needs another one loaded first.

Healthy fixtures (every one except `messy`, `cancel-faults`, `version-12`, `version-13` and `upgrade-gap`) must
return zero rows for every assertion. `messy` and `cancel-faults` are the opposite: they hold on
purpose the faults listed under them, `cancel-faults` for the rules of cancelled work and the goal
that closes itself and the issues of cancelled work. `version-12` and `version-13` are boards at an old
version, and G2 must say so. `upgrade-gap` is
the last exception: its first block fires G11 on purpose, and the section says what each block must
return.

## Loading one

```bash
export PATH="$HOME/.turso:$PATH"
DB=$(mktemp -d)/fixture.db
tursodb "$DB" < plugins/guild/schema.sql                 # prints a journal_mode table
out=$(tursodb "$DB" < seed.sql 2>&1); rc=$?
[ $rc -eq 0 ] && [ -z "$out" ] || echo "LOAD FAILED rc=$rc $out"
```

Seeds print nothing when they work. Any output is an error, because errors go to standard output
and a failing statement does not stop the script. Then run the sanity query and compare.

The seeds move status with real `UPDATE` statements, so the triggers write the events a real run
writes. Only `messy` bypasses them. Event times are the load time. Do not assert on them.

`empty` has no seed. The others share one small skeleton: GOAL-001, PROJ-001 with REQ-001 and
REQ-002, and PLAN-001 to PLAN-003 (PLAN-002 depends on PLAN-001).

## empty

A new board. `schema.sql` and nothing else.

```sql
SELECT (SELECT version FROM schema_version), (SELECT COUNT(*) FROM goal), (SELECT COUNT(*) FROM event);
```

Expected: `14|0|0`.

## drafting

Two goals. GOAL-002 has no project. PROJ-001 is a draft with one requirement that has a plan and one
that has none. PROJ-002 is a draft with no requirement.

```sql
PRAGMA foreign_keys = ON;
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES
 ('GOAL-001','Build a CMS','Editors publish a page without a developer','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('GOAL-002','Faster search','Search p95 under 200 ms','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO project (id,goal_id,title,body,created_at,updated_at) VALUES
 ('PROJ-001','GOAL-001','Page editor','Edit and save pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-002','GOAL-001','Page publishing','Publish and unpublish pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO requirement (id,project_id,title,body,created_at,updated_at) VALUES
 ('REQ-001','PROJ-001','Edit a page','Acceptance:
- saving keeps the text
- an empty title is refused','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-002','PROJ-001','List pages','Acceptance:
- pages are listed newest first
- the list shows 20 per page','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,body,files,created_at,updated_at) VALUES
 ('PLAN-001','REQ-001','Editor form','Build the editor form.','["src/editor.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan_capability VALUES ('PLAN-001','svelte');
```

Sanity: `SELECT (SELECT COUNT(*) FROM v_goals_without_projects), (SELECT COUNT(*) FROM v_projects_without_requirements), (SELECT COUNT(*) FROM v_requirements_without_plans), (SELECT COUNT(*) FROM v_projects_to_propose);`
Expected: `1|1|1|0`.

## proposed

PROJ-001 is fully written and proposed. PROJ-002 is proposed too, but its only requirement is a
one line body, so a shift must refuse it.

```sql
PRAGMA foreign_keys = ON;
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-001','Build a CMS','Editors publish a page without a developer','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO project (id,goal_id,title,body,created_at,updated_at) VALUES
 ('PROJ-001','GOAL-001','Page editor','Edit and save pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-002','GOAL-001','Page publishing','Publish pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO requirement (id,project_id,title,body,created_at,updated_at) VALUES
 ('REQ-001','PROJ-001','Edit a page','Acceptance:
- saving keeps the text
- an empty title is refused','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-002','PROJ-001','List pages','Acceptance:
- pages are listed newest first
- the list shows 20 per page','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-003','PROJ-002','Publish','Pages can be published.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,body,files,created_at,updated_at) VALUES
 ('PLAN-001','REQ-001','Editor form','Build the editor form.','["src/editor.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-002','REQ-001','Save action','Write the save action.','["src/save.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-003','REQ-002','Page list','Build the page list.','["src/list.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-004','REQ-003','Publish button','Add the button.','["src/publish.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan_capability VALUES ('PLAN-001','svelte'),('PLAN-002','implement'),('PLAN-003','svelte'),('PLAN-004','svelte');
INSERT INTO plan_dependency VALUES ('PLAN-002','PLAN-001');
UPDATE project SET status = 'proposed';
```

Sanity: `SELECT id, requirements, plans, stop_issues FROM v_projects_proposed ORDER BY id;`
Expected: `PROJ-001|2|3|0` and `PROJ-002|1|1|0`.

## stopped

PROJ-001 was approved by the user and started. A builder found REQ-001 wrong and filed a
requirement issue. The running plan was reset to open and the project went back to proposed.

```sql
PRAGMA foreign_keys = ON;
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-001','Build a CMS','Editors publish a page without a developer','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO project (id,goal_id,title,body,created_at,updated_at) VALUES ('PROJ-001','GOAL-001','Page editor','Edit and save pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO requirement (id,project_id,title,body,created_at,updated_at) VALUES
 ('REQ-001','PROJ-001','Edit a page','Acceptance:
- saving keeps the text
- an empty title is refused','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-002','PROJ-001','List pages','Acceptance:
- pages are listed newest first
- the list shows 20 per page','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,body,files,created_at,updated_at) VALUES
 ('PLAN-001','REQ-001','Editor form','Build the editor form.','["src/editor.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-002','REQ-002','Page list','Build the page list.','["src/list.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan_capability VALUES ('PLAN-001','svelte'),('PLAN-002','svelte');
UPDATE project SET status = 'proposed';
UPDATE project SET status = 'approved', approved_by = 'user', approved_at = strftime('%Y-%m-%dT%H:%M:%SZ','now');
UPDATE project SET shape = 'single';
UPDATE plan SET status = 'in-progress', claimed_by = 'developer-svelte', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-001';
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-001',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer-svelte','Started. The save rule in REQ-001 contradicts REQ-002.');
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,severity,title,body,found_by,created_at,updated_at) VALUES
 ('ISSUE-001','PROJ-001','REQ-001','PLAN-001','requirement','critical','REQ-001 contradicts REQ-002','REQ-001 says save on every key press. REQ-002 says save only on submit.','developer-svelte','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
UPDATE plan SET status = 'open', claimed_by = NULL, started_at = NULL WHERE status = 'in-progress';
UPDATE project SET status = 'proposed';
```

Sanity: `SELECT id, stop_issues FROM v_projects_proposed;` and `SELECT COUNT(*) FROM event WHERE verb = 'stopped';`
Expected: `PROJ-001|1` and `1`.

## building

PROJ-001 is approved by the user and running with one builder. PLAN-001 is done. PLAN-002 is running.
PLAN-003 is waiting for PLAN-002. PLAN-004 failed and is stuck with an execution issue.

```sql
PRAGMA foreign_keys = ON;
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-001','Build a CMS','Editors publish a page without a developer','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO project (id,goal_id,title,body,created_at,updated_at) VALUES ('PROJ-001','GOAL-001','Page editor','Edit and save pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO requirement (id,project_id,title,body,created_at,updated_at) VALUES
 ('REQ-001','PROJ-001','Edit a page','Acceptance:
- saving keeps the text
- an empty title is refused','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-002','PROJ-001','List pages','Acceptance:
- pages are listed newest first
- the list shows 20 per page','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,body,files,created_at,updated_at) VALUES
 ('PLAN-001','REQ-001','Editor form','Build the editor form.','["src/editor.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-002','REQ-001','Save action','Write the save action.','["src/save.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-003','REQ-002','Page list','Build the page list.','["src/list.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-004','REQ-002','Page sorting','Sort newest first.','["src/sort.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan_capability VALUES ('PLAN-001','svelte'),('PLAN-002','implement'),('PLAN-003','svelte'),('PLAN-004','implement');
INSERT INTO plan_dependency VALUES ('PLAN-002','PLAN-001'),('PLAN-003','PLAN-002');
UPDATE project SET status = 'proposed';
UPDATE project SET status = 'approved', approved_by = 'user', approved_at = strftime('%Y-%m-%dT%H:%M:%SZ','now'), shape = 'single';
UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id IN ('PLAN-001','PLAN-004');
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-001',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer','Built the form.'),('PLAN-004',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer','The sort library is missing.');
UPDATE plan SET status = 'done' WHERE id = 'PLAN-001';
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,severity,title,body,found_by,created_at,updated_at) VALUES
 ('ISSUE-001','PROJ-001','REQ-002','PLAN-004','execution','major','PLAN-004 failed: sort library missing','The build stopped on a missing dependency.','developer','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-002';
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-002',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer','Started the save action.');
```

Sanity: `SELECT (SELECT group_concat(id) FROM v_plans_running), (SELECT group_concat(id) FROM v_plans_stuck), (SELECT group_concat(id) FROM v_plans_blocked);`
Expected: `PLAN-002|PLAN-004|PLAN-003`.

## review-ready

PROJ-001 is finished. Every plan is done, built by `developer`. No review has happened yet.

```sql
PRAGMA foreign_keys = ON;
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-001','Build a CMS','Editors publish a page without a developer','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO project (id,goal_id,title,body,created_at,updated_at) VALUES ('PROJ-001','GOAL-001','Page editor','Edit and save pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO requirement (id,project_id,title,body,created_at,updated_at) VALUES
 ('REQ-001','PROJ-001','Edit a page','Acceptance:
- saving keeps the text
- an empty title is refused','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,body,files,created_at,updated_at) VALUES
 ('PLAN-001','REQ-001','Editor form','Build the editor form.','["src/editor.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-002','REQ-001','Save action','Write the save action.','["src/save.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan_capability VALUES ('PLAN-001','svelte'),('PLAN-002','implement');
INSERT INTO plan_dependency VALUES ('PLAN-002','PLAN-001');
UPDATE project SET status = 'proposed';
UPDATE project SET status = 'approved', approved_by = 'user', approved_at = strftime('%Y-%m-%dT%H:%M:%SZ','now'), shape = 'single';
UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-001';
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-001',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer','Done.');
UPDATE plan SET status = 'done' WHERE id = 'PLAN-001';
UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-002';
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-002',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer','Done.');
UPDATE plan SET status = 'done' WHERE id = 'PLAN-002';
```

Sanity: `SELECT id, review_rounds FROM v_projects_to_review;`
Expected: `PROJ-001|0`.

## reviewed

The whole life of PROJ-001. The user approved it, it was built, a fresh reviewer filed two issues,
one fix plan ran, a second reviewer finished and the librarian documented it. ISSUE-002 is left open
for the user. PROJ-002 was approved by the orchestrator inside a shift that has ended.

```sql
PRAGMA foreign_keys = ON;
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-001','Build a CMS','Editors publish a page without a developer','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO project (id,goal_id,title,body,created_at,updated_at) VALUES
 ('PROJ-001','GOAL-001','Page editor','Edit and save pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-002','GOAL-001','Page publishing','Publish pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO requirement (id,project_id,title,body,created_at,updated_at) VALUES
 ('REQ-001','PROJ-001','Edit a page','Acceptance:
- saving keeps the text
- an empty title is refused','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-002','PROJ-002','Publish a page','Acceptance:
- a published page is visible to readers
- an unpublished page is not','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,body,files,created_at,updated_at) VALUES
 ('PLAN-001','REQ-001','Editor form','Build the editor form.','["src/editor.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-002','REQ-002','Publish button','Add the button.','["src/publish.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan_capability VALUES ('PLAN-001','svelte'),('PLAN-002','svelte');
UPDATE project SET status = 'proposed';
UPDATE project SET status = 'approved', approved_by = 'user', approved_at = strftime('%Y-%m-%dT%H:%M:%SZ','now'), shape = 'single' WHERE id = 'PROJ-001';
UPDATE plan SET status = 'in-progress', claimed_by = 'developer-svelte', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-001';
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-001',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer-svelte','Done.');
UPDATE plan SET status = 'done' WHERE id = 'PLAN-001';
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,severity,title,body,file,line,found_by,created_at,updated_at) VALUES
 ('ISSUE-001','PROJ-001','REQ-001','PLAN-001','review','major','Empty title is saved','The form saves an empty title.','src/editor.ts',12,'reviewer:edge-cases','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z'),
 ('ISSUE-002','PROJ-001','REQ-001','PLAN-001','review','minor','Label wording','The save label is unclear.','src/editor.ts',30,'reviewer:requirements','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
UPDATE project SET reviewed_by = 'reviewer', reviewed_at = '2026-01-02T00:00:00Z', review_rounds = 1 WHERE id = 'PROJ-001';
INSERT INTO plan (id,requirement_id,kind,title,body,files,created_at,updated_at) VALUES ('PLAN-003','REQ-001','fix','Refuse an empty title','Validate the title.','["src/editor.ts"]','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
INSERT INTO plan_capability VALUES ('PLAN-003','svelte');
UPDATE issue SET fix_plan_id = 'PLAN-003', status = 'in-progress' WHERE id = 'ISSUE-001';
UPDATE requirement SET status = 'open' WHERE id = 'REQ-001';
UPDATE project SET status = 'approved', reviewed_by = NULL, reviewed_at = NULL, documented_at = NULL WHERE id = 'PROJ-001';
UPDATE plan SET status = 'in-progress', claimed_by = 'developer-svelte', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-003';
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-003',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer-svelte','Done.');
UPDATE plan SET status = 'done' WHERE id = 'PLAN-003';
UPDATE issue SET status = 'done' WHERE id = 'ISSUE-001';
UPDATE project SET reviewed_by = 'reviewer', reviewed_at = '2026-01-03T00:00:00Z', review_rounds = 2 WHERE id = 'PROJ-001';
INSERT INTO doc (slug,project_id,title,body,kind,author,created_at,updated_at) VALUES ('page-editor',  'PROJ-001','Page editor','How the editor saves a page.','technical','guild:librarian','2026-01-03T00:00:00Z','2026-01-03T00:00:00Z');
INSERT INTO doc_tag VALUES ('page-editor','editor'),('page-editor','pages');
UPDATE project SET documented_at = '2026-01-03T00:00:00Z' WHERE id = 'PROJ-001';
INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES (strftime('%Y-%m-%dT%H:%M:%SZ','now'),'orchestrator','started','shift','SHIFT-20260104T000000Z','{"max_projects":3,"max_minutes":120,"branch":"guild/shift-20260104T000000Z"}');
UPDATE project SET status = 'approved', approved_by = 'orchestrator', approved_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PROJ-002';
INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES (strftime('%Y-%m-%dT%H:%M:%SZ','now'),'orchestrator','ended','shift','SHIFT-20260104T000000Z','{"reason":"needs-user","projects":0,"minutes":5}');
```

Sanity: `SELECT (SELECT status||review_rounds FROM project WHERE id='PROJ-001'), (SELECT COUNT(*) FROM event WHERE verb='reviewed'), (SELECT COUNT(*) FROM v_projects_to_document);`
Expected: `done2|2|0`.

## cancelled

Healthy, with cancelled work at every level. It is the board of a team that dropped some work, and it
passes every assertion. Its parts:

- GOAL-001 is a **standing goal** (`auto_close` 0): complete, still `in-progress`, listed in
  `v_goals_complete` for a person to close. It holds PROJ-001 (done, documented, with REQ-002
  cancelled: a done project may have a cancelled requirement) and PROJ-008 (cancelled while approved
  with a running plan, shape `workflow` and two plans: a cancelled project is not "workflow on a
  small project", and its execution issue names a cancelled plan).
- GOAL-002 is a goal **the board closed by itself** inside a shift: PLAN-004 was cancelled while it
  ran (it keeps its builder), the project finished, and the board closed the goal when PROJ-003 was
  documented. PROJ-010 under it was cancelled as a draft with no requirement and is never documented.
- GOAL-003 was **cancelled with a done project under it** (PROJ-004). The goal took its live project
  (PROJ-005, with a requirement and a plan that have no body and no capability) with it.
- GOAL-004 holds PROJ-006, which was **cancelled and reopened** (`draft`, proposed, approved again:
  two approvals and no stop), PROJ-007, a project with a stop issue that the cancel closes, and
  PROJ-009, a draft cancelled before it had a requirement.
- The **issues of cancelled work** (schema 14): ISSUE-001 (an execution issue of PLAN-010, open when
  PROJ-008 was cancelled), ISSUE-002 (the stop issue of PROJ-007) and ISSUE-003 (a discovered issue of
  PLAN-004, open when that plan was cancelled alone) were closed by the cancel (`wontfix`, a `moved`
  and a `closed` event `via` `cancel`). ISSUE-004 was filed on PROJ-010 after it was cancelled, so it
  stayed open, and was then closed by hand with a reason (a `closed` event `via` `hand`).

Reasons cross through the `guild_state` keys `cancel` and `close`, as the schema asks.

```sql
PRAGMA foreign_keys = ON;
INSERT INTO goal (id,title,success_criteria,auto_close,created_at,updated_at) VALUES
 ('GOAL-001','Standing quality goal','Pages stay fast',0,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('GOAL-002','Build a CMS','Editors publish a page without a developer',1,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('GOAL-003','Old idea','Never built',1,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('GOAL-004','Faster search','Search p95 under 200 ms',1,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO project (id,goal_id,title,body,created_at,updated_at) VALUES
 ('PROJ-001','GOAL-001','Page budget','Keep pages small.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-002','GOAL-002','Page editor','Edit and save pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-003','GOAL-002','Page import','Import pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-004','GOAL-003','Old idea part one','x','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-005','GOAL-003','Old idea part two','x','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-006','GOAL-004','Index pages','Build the index.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-007','GOAL-004','Rank results','Rank by score.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-008','GOAL-001','Image proxy','Resize images.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-009','GOAL-004','Spell check','Not written yet.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-010','GOAL-002','Page export','Export pages.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO requirement (id,project_id,title,body,created_at,updated_at) VALUES
 ('REQ-001','PROJ-001','Size limit','Acceptance:
- a page over 1 MB is flagged
- the limit is set in one place','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-002','PROJ-001','Image check','Acceptance:
- an image over 500 KB is flagged
- the check names the image','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-003','PROJ-002','Edit a page','Acceptance:
- saving keeps the text
- an empty title is refused','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-004','PROJ-003','Import','Acceptance:
- a file is imported
- a bad file is refused','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-005','PROJ-004','Part one','Acceptance:
- it works as described','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-006','PROJ-005','Part two','Acceptance:
- it works as described','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-007','PROJ-006','Index','Acceptance:
- every page is indexed
- an unpublished page is not','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-008','PROJ-007','Rank','Acceptance:
- results are ranked by score
- ties keep the newest first','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-009','PROJ-008','Resize','Acceptance:
- an image is resized to 800 px
- the ratio is kept','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-010','PROJ-005','Part three','','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,body,files,created_at,updated_at) VALUES
 ('PLAN-001','REQ-001','Size check','Flag big pages.','["src/size.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-002','REQ-002','Image check','Flag big images.','["src/image.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-003','REQ-003','Editor form','Build the form.','["src/editor.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-004','REQ-003','Save action','Write the save action.','["src/save.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-005','REQ-004','Import file','Read the file.','["src/import.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-006','REQ-005','Part one','Build it.','["src/one.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-007','REQ-006','Part two','Build it.','["src/two.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-008','REQ-007','Index builder','Build the index.','["src/index.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-009','REQ-008','Ranker','Rank results.','["src/rank.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-010','REQ-009','Resizer','Resize images.','["src/resize.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-011','REQ-009','Cache','Cache the result.','["src/cache.ts"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-012','REQ-010','Part three','','[]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan_capability VALUES ('PLAN-001','implement'),('PLAN-002','implement'),('PLAN-003','svelte'),('PLAN-004','implement'),('PLAN-005','implement'),('PLAN-006','implement'),('PLAN-007','implement'),('PLAN-008','implement'),('PLAN-009','implement'),('PLAN-010','implement'),('PLAN-011','implement');
-- a draft project nobody wrote is cancelled before it has a requirement
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','PROJ-009','reason','Spell check is not wanted'));
UPDATE project SET status = 'cancelled' WHERE id = 'PROJ-009';
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','PROJ-010','reason','Export is out of scope'));
UPDATE project SET status = 'cancelled' WHERE id = 'PROJ-010';
-- a requirement cancelled before any work: its plan is cancelled with it
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','REQ-002','reason','The image check is not needed'));
UPDATE requirement SET status = 'cancelled' WHERE id = 'REQ-002';
-- PROJ-001 is built, reviewed and documented, with one cancelled requirement
UPDATE project SET status = 'proposed' WHERE id IN ('PROJ-001','PROJ-002','PROJ-003','PROJ-006','PROJ-007','PROJ-008');
UPDATE project SET status = 'approved', approved_by = 'user', approved_at = strftime('%Y-%m-%dT%H:%M:%SZ','now'), shape = 'single' WHERE id IN ('PROJ-001','PROJ-002','PROJ-003','PROJ-006','PROJ-007');
UPDATE project SET status = 'approved', approved_by = 'user', approved_at = strftime('%Y-%m-%dT%H:%M:%SZ','now'), shape = 'workflow' WHERE id = 'PROJ-008';
UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-001';
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-001',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer','Done.');
UPDATE plan SET status = 'done' WHERE id = 'PLAN-001';
UPDATE project SET reviewed_by = 'reviewer', reviewed_at = strftime('%Y-%m-%dT%H:%M:%SZ','now'), review_rounds = 1 WHERE id = 'PROJ-001';
INSERT INTO doc (slug,project_id,title,body,kind,author,created_at,updated_at) VALUES ('page-budget','PROJ-001','Page budget','How a page is flagged.','technical','guild:librarian','2026-01-03T00:00:00Z','2026-01-03T00:00:00Z');
INSERT INTO doc_tag VALUES ('page-budget','pages');
UPDATE project SET documented_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PROJ-001';
-- PROJ-008 is cancelled while approved, with a running plan (it keeps its builder). The plan failed
-- first, so its execution issue is open when the cancel comes and the cancel closes it
UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-010';
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,severity,title,body,found_by,created_at,updated_at) VALUES
 ('ISSUE-001','PROJ-008','REQ-009','PLAN-010','execution','major','PLAN-010 failed: no image library','The build stopped on a missing library.','developer','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','PROJ-008','reason','The proxy moved to the platform team'));
UPDATE project SET status = 'cancelled' WHERE id = 'PROJ-008';
-- GOAL-001 is a standing goal: complete, still open, listed for a person to close
-- GOAL-002: a running plan is cancelled, the project finishes, the board closes the goal
INSERT INTO plan_dependency VALUES ('PLAN-004','PLAN-003');
UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-003';
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-003',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer','Done.');
UPDATE plan SET status = 'done' WHERE id = 'PLAN-003';
UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-004';
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,severity,title,body,found_by,created_at,updated_at) VALUES
 ('ISSUE-003','PROJ-002','REQ-003','PLAN-004','discovered','minor','The save action loses a trailing space','Found while building PLAN-004.','developer','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','PLAN-004','reason','The editor saves on its own now'));
UPDATE plan SET status = 'cancelled' WHERE id = 'PLAN-004';
UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-005';
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-005',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer','Done.');
UPDATE plan SET status = 'done' WHERE id = 'PLAN-005';
INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES (strftime('%Y-%m-%dT%H:%M:%SZ','now'),'orchestrator','started','shift','SHIFT-20260104T000000Z','{"max_projects":3,"max_minutes":120,"branch":"guild/shift-20260104T000000Z"}');
UPDATE project SET reviewed_by = 'reviewer', reviewed_at = strftime('%Y-%m-%dT%H:%M:%SZ','now'), review_rounds = 1 WHERE id IN ('PROJ-002','PROJ-003');
INSERT INTO doc (slug,project_id,title,body,kind,author,created_at,updated_at) VALUES ('page-editor','PROJ-002','Page editor','How the editor saves a page.','technical','guild:librarian','2026-01-03T00:00:00Z','2026-01-03T00:00:00Z');
INSERT INTO doc_tag VALUES ('page-editor','editor');
INSERT INTO doc (slug,project_id,title,body,kind,author,created_at,updated_at) VALUES ('page-import','PROJ-003','Page import','How a file is imported.','technical','guild:librarian','2026-01-03T00:00:00Z','2026-01-03T00:00:00Z');
INSERT INTO doc_tag VALUES ('page-import','import');
UPDATE project SET documented_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id IN ('PROJ-002','PROJ-003');
INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES (strftime('%Y-%m-%dT%H:%M:%SZ','now'),'orchestrator','ended','shift','SHIFT-20260104T000000Z','{"reason":"needs-user","projects":1,"minutes":5}');
-- GOAL-003: PROJ-004 is built first. Then the goal is cancelled and takes everything live with it
UPDATE project SET status = 'proposed' WHERE id = 'PROJ-004';
UPDATE project SET status = 'approved', approved_by = 'user', approved_at = strftime('%Y-%m-%dT%H:%M:%SZ','now'), shape = 'single' WHERE id = 'PROJ-004';
UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id = 'PLAN-006';
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-006',strftime('%Y-%m-%dT%H:%M:%SZ','now'),'developer','Done.');
UPDATE plan SET status = 'done' WHERE id = 'PLAN-006';
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','GOAL-003','reason','The idea was dropped'));
UPDATE goal SET status = 'cancelled' WHERE id = 'GOAL-003';
-- GOAL-004: a builder stopped PROJ-007 on a wrong requirement, then it was cancelled. The cancel closes the stop issue
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,severity,title,body,found_by,created_at,updated_at) VALUES
 ('ISSUE-002','PROJ-007','REQ-008',NULL,'requirement','major','REQ-008 is unclear','Ties are not defined.','developer','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
UPDATE project SET status = 'proposed' WHERE id = 'PROJ-007';
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','PROJ-007','reason','Ranking waits for the index'));
UPDATE project SET status = 'cancelled' WHERE id = 'PROJ-007';
-- PROJ-006 was cancelled while approved, then reopened and approved again
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','PROJ-006','reason','Paused for a rewrite'));
UPDATE project SET status = 'cancelled' WHERE id = 'PROJ-006';
UPDATE project SET status = 'draft' WHERE id = 'PROJ-006';
UPDATE requirement SET status = 'open' WHERE id = 'REQ-007';
UPDATE plan SET status = 'open' WHERE id = 'PLAN-008';
UPDATE project SET status = 'proposed' WHERE id = 'PROJ-006';
UPDATE project SET status = 'approved', approved_by = 'user', approved_at = strftime('%Y-%m-%dT%H:%M:%SZ','now'), shape = 'single' WHERE id = 'PROJ-006';
-- an issue filed on cancelled work stays open (the board does not refuse it). It is closed by hand, with a reason
INSERT INTO issue (id,project_id,source,severity,title,body,found_by,created_at,updated_at) VALUES
 ('ISSUE-004','PROJ-010','user','minor','Export was asked for again','Found after the project was cancelled.','user','2026-01-05T00:00:00Z','2026-01-05T00:00:00Z');
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('close', json_object('key','ISSUE-004','reason','Export is out of scope, as the project says'));
UPDATE issue SET status = 'wontfix' WHERE id = 'ISSUE-004';
DELETE FROM guild_state WHERE key = 'close';
```

Sanity: `SELECT (SELECT group_concat(id || status, ',') FROM goal), (SELECT COUNT(*) FROM event WHERE verb = 'cancelled'), (SELECT group_concat(id) FROM v_goals_complete), (SELECT group_concat(id || status, ',') FROM (SELECT id, status FROM issue ORDER BY id)), (SELECT COUNT(*) FROM event WHERE verb = 'closed');`
Expected: `GOAL-001in-progress,GOAL-002done,GOAL-003cancelled,GOAL-004open|21|GOAL-001|ISSUE-001wontfix,ISSUE-002wontfix,ISSUE-003wontfix,ISSUE-004wontfix|4`.

## cancel-faults

A board that breaks the rules of cancelled work and of the goal that closes itself, on purpose. Foreign
keys are off, check constraints are off, and the children are written before their parents, so no
trigger sees a cancelled parent. Each fault is named by the assertion that must catch it, and the
rows that must **not** fire are named too.

```sql
PRAGMA foreign_keys = OFF;
PRAGMA ignore_check_constraints = ON;
-- children first, so no guard sees a cancelled parent
INSERT INTO plan (id,requirement_id,kind,title,body,files,status,claimed_by,started_at,created_at,updated_at) VALUES
 ('PLAN-001','REQ-002','build','Live plan under a cancelled requirement','x','[]','open',NULL,NULL,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-002','REQ-005','build','Cancelled, event written by hand','x','[]','cancelled',NULL,NULL,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-003','REQ-005','build','Cancelled, blank reason','x','[]','cancelled',NULL,NULL,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-004','REQ-004','build','Only plan, cancelled','x','[]','cancelled',NULL,NULL,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan_capability VALUES ('PLAN-001','implement'),('PLAN-002','implement'),('PLAN-003','implement'),('PLAN-004','implement');
INSERT INTO requirement (id,project_id,title,body,status,created_at,updated_at) VALUES
 ('REQ-001','PROJ-002','Live requirement under a cancelled project','Acceptance:
- a','open','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-002','PROJ-004','Cancelled requirement','Acceptance:
- b','cancelled','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-003','PROJ-003','Only requirement, cancelled','Acceptance:
- c','cancelled','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-004','PROJ-004','Done with only a cancelled plan','Acceptance:
- d','done','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-005','PROJ-004','Plans cancelled by hand','Acceptance:
- e','cancelled','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO project (id,goal_id,title,body,status,approved_by,approved_at,created_at,updated_at) VALUES
 ('PROJ-001','GOAL-001','Live project under a cancelled goal','x','draft',NULL,NULL,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-002','GOAL-003','Cancelled project, no event','x','cancelled',NULL,NULL,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-003','GOAL-003','Done with only a cancelled requirement','x','done','user','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-004','GOAL-003','Approved, in order','x','approved','user','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-005','GOAL-003','Approved twice with no stop','x','approved','user','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-006','GOAL-003','Approved twice after a reopen','x','approved','user','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-007','GOAL-002','Done and documented','x','done','user','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-008','GOAL-006','A project of the goal the board closed','x','draft',NULL,NULL,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
UPDATE project SET reviewed_by = 'reviewer', reviewed_at = '2026-01-02T00:00:00Z', review_rounds = 1, documented_at = '2026-01-03T00:00:00Z', shape = 'single' WHERE id = 'PROJ-007';
INSERT INTO goal (id,title,success_criteria,status,auto_close,created_at,updated_at) VALUES
 ('GOAL-001','Cancelled with no event','Anything','cancelled',1,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('GOAL-002','Complete, switch on, left for the owner','Anything','in-progress',1,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('GOAL-003','Running','Anything','in-progress',1,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('GOAL-005','Closed by hand in a shift','Anything','done',1,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('GOAL-006','Closed by the board in a shift','Anything','done',1,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,severity,title,status,fix_ref,found_by,created_at,updated_at) VALUES
 ('ISSUE-001','PROJ-004',NULL,'PLAN-004','discovered','major','Open on a cancelled plan','open','','developer','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z'),
 ('ISSUE-002','PROJ-003','REQ-003',NULL,'user','major','In progress on a cancelled requirement','in-progress','','user','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z'),
 ('ISSUE-003','PROJ-002','REQ-001',NULL,'user','major','Open on a cancelled project','open','','user','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z'),
 ('ISSUE-004','PROJ-004',NULL,'PLAN-004','discovered','minor','Closed on a cancelled plan','wontfix','','developer','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z'),
 ('ISSUE-005','PROJ-002',NULL,NULL,'user','minor','Fixed on a cancelled project','done','abc1234','user','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z'),
 ('ISSUE-006','PROJ-004',NULL,NULL,'discovered','minor','Closed by a cancel in a shift','wontfix','','developer','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES
 ('2026-02-01T00:00:00Z','orchestrator','started','shift','SHIFT-20260201T000000Z','{"max_projects":3,"max_minutes":120,"branch":"guild/shift-20260201T000000Z"}'),
 ('2026-02-01T00:30:00Z','orchestrator','moved','goal','GOAL-005','{"from":"in-progress","to":"done"}'),
 ('2026-02-01T00:50:00Z','orchestrator','moved','issue','ISSUE-006','{"from":"open","to":"wontfix"}'),
 ('2026-02-01T00:50:00Z','orchestrator','closed','issue','ISSUE-006','{"reason":"PROJ-002 was cancelled: no reason kept","from":"open","via":"cancel","by":"PROJ-002"}'),
 ('2026-02-01T00:51:00Z','orchestrator','moved','issue','ISSUE-004','{"from":"open","to":"wontfix"}'),
 ('2026-02-04T00:00:00Z','orchestrator','closed','issue','ISSUE-001','{"reason":"written by hand, no move","from":"open","via":"hand"}'),
 ('2026-02-01T00:40:00Z','orchestrator','documented','project','PROJ-008','{}'),
 ('2026-02-01T00:40:01Z','orchestrator','moved','goal','GOAL-006','{"from":"in-progress","to":"done"}'),
 ('2026-02-01T01:00:00Z','orchestrator','ended','shift','SHIFT-20260201T000000Z','{"reason":"needs-user"}'),
 ('2026-02-02T00:00:00Z','orchestrator','moved','plan','PLAN-002','{"from":"open","to":"cancelled"}'),
 ('2026-02-02T00:00:01Z','orchestrator','cancelled','plan','PLAN-002','{"reason":"too big","from":"open"}'),
 ('2026-02-02T00:00:02Z','orchestrator','cancelled','plan','PLAN-002','{"reason":"again","from":"open"}'),
 ('2026-02-02T00:01:00Z','orchestrator','moved','plan','PLAN-003','{"from":"open","to":"cancelled"}'),
 ('2026-02-02T00:01:01Z','orchestrator','cancelled','plan','PLAN-003','{"reason":"  ","from":"open"}'),
 ('2026-02-02T00:02:00Z','orchestrator','cancelled','plan','PLAN-004','{"reason":"hand written, no move","from":"open"}'),
 ('2026-02-03T00:00:00Z','user','approved','project','PROJ-005','{}'),
 ('2026-02-03T00:00:01Z','user','approved','project','PROJ-005','{}'),
 ('2026-02-03T00:00:02Z','user','approved','project','PROJ-006','{}'),
 ('2026-02-03T00:00:03Z','orchestrator','moved','project','PROJ-006','{"from":"cancelled","to":"draft"}'),
 ('2026-02-03T00:00:04Z','user','approved','project','PROJ-006','{}');
-- two views that count and list cancelled work, on purpose (the column names and order stay)
DROP VIEW v_requirement_progress;
CREATE VIEW v_requirement_progress AS
SELECT r.id, r.project_id, r.status, r.priority,
       COALESCE(COUNT(pl.id), 0) AS plans_total,
       COALESCE(SUM(CASE WHEN pl.status = 'done' THEN 1 ELSE 0 END), 0) AS plans_done,
       r.title,
       COALESCE(SUM(CASE WHEN pl.status = 'cancelled' THEN 1 ELSE 0 END), 0) AS plans_cancelled
  FROM requirement r LEFT JOIN plan pl ON pl.requirement_id = r.id
 GROUP BY r.id, r.project_id, r.status, r.priority, r.title;
DROP VIEW v_plans_ready;
CREATE VIEW v_plans_ready AS
SELECT pl.id, pl.requirement_id, r.project_id, p.goal_id, pl.kind, pl.priority, '-' AS needs, pl.files, pl.title
  FROM plan pl
  JOIN requirement r ON r.id = pl.requirement_id
  JOIN project p     ON p.id = r.project_id
 WHERE p.status IN ('approved', 'in-progress') AND r.status <> 'cancelled' AND pl.status IN ('open', 'cancelled');
```

The last two statements replace `v_requirement_progress` and `v_plans_ready` with versions that count
and list cancelled plans. The fixture does this on purpose, to make the two new G5 breaches fire.

It must return exactly these rows, and no others:

| Assertion | Rows | The fault |
|---|---|---|
| G5 | `requirement-done-no-plans`, REQ-004 | done, and its only plan is cancelled |
| G5 | `project-done-no-requirements`, PROJ-003 and PROJ-007 | done, and no requirement is done (PROJ-003: its only requirement is cancelled. PROJ-007 has none at all, it is the minimal row) |
| G5 | `project-not-closed`, PROJ-004 | REQ-004 is done and every other requirement is cancelled, so it should be done |
| G5 | `goal-done-project-not-done`, GOAL-006 and PROJ-008 | the goal is done and PROJ-008 is a draft |
| G5 | `cancelled-parent-live-child`, GOAL-001 and PROJ-001, PROJ-002 and REQ-001, REQ-002 and PLAN-001 | a live child under a cancelled parent, at each level |
| G5 | `progress-counts-cancelled`, REQ-004 and REQ-005 | the replaced `v_requirement_progress` counts their cancelled plans in `plans_total` |
| G5 | `cancelled-work-listed`, PLAN-004 | the replaced `v_plans_ready` lists a cancelled plan of an approved project |
| G5 | `issue-open-on-cancelled-work`, ISSUE-001 (`plan PLAN-004`), ISSUE-002 (`requirement REQ-003`) and ISSUE-003 (`project PROJ-002`) | an issue `open` or `in-progress` on cancelled work, at each level. ISSUE-004 and ISSUE-006 (`wontfix`) and ISSUE-005 (`done`) on cancelled work are **not** listed |
| G9 | `wontfix-move-without-closed`, ISSUE-004 (the detail is the id of its move event) | the move to `wontfix` has no `closed` event after it, and it comes after the first `closed` event of the board (ISSUE-006's). ISSUE-006 has one and is **not** listed |
| G9 | `closed-event-without-move`, ISSUE-001 (1 events) | a `closed` event written by hand with no move to `wontfix` before it. ISSUE-006 has a move and a `closed` event and is **not** listed |
| G9 | `approved-no-event`, PROJ-003, PROJ-004 and PROJ-007 | written without an `approved` event (noise from the minimal rows) |
| G9 | `cancelled-no-event`, GOAL-001, PROJ-002, REQ-002, REQ-003, REQ-005 and PLAN-003 | cancelled with no `cancelled` event (PLAN-003: the reason is blank) |
| G9 | `cancelled-event-without-move`, PLAN-002 (2 events) and PLAN-004 (1 event) | a `cancelled` event written by hand twice, and once with no move |
| C1.a | `project-without-requirement`, PROJ-005, PROJ-006 and PROJ-007 | approved or done with no requirement (noise from the minimal rows). The cancelled PROJ-002 is **not** listed |
| C2.a | `approved-again-without-stop`, PROJ-005 | two approvals, no stop and no reopen. PROJ-006 has two approvals and a move out of `cancelled`, and is **not** listed |
| C3.b | `started-project-no-shape`, PROJ-003 | done with no shape (noise from the minimal rows) |
| C6 | `documented-no-docs`, PROJ-007, and `goal-done-project-undocumented`, GOAL-006 and PROJ-008 | PROJ-008 is not cancelled and not documented. A cancelled project would **not** be listed |
| S4 | `shift-marked-wontfix`, ISSUE-004 | the issue moved to `wontfix` in the shift with no `closed` event after it. ISSUE-006 moved in the same window, followed by a `closed` event `via` `cancel` (the board closed it), and is **not** listed |
| S4 | `shift-closed-a-goal`, GOAL-005 | the goal moved to done in a shift with no project event just before it. GOAL-006 moved one second after a `documented` event of its project and is **not** listed |

GOAL-002 is complete with `auto_close` 1 and still open, and fires **nothing**: the board closes a goal only
when a project changes, so the owner closes it by hand.

Sanity: `SELECT COUNT(*) FROM goal;` Expected: `5`.

## version-12

A board that was not upgraded. Load it into a fresh schema 14 board, then run G2 only.

```sql
UPDATE schema_version SET version = 12 WHERE id = 1;
```

G2 fires one row: `schema-version|schema_version|12 (run upgrade-12-to-13.sh, then upgrade-13-to-14.sh, see docs/migration-v12-1.md and docs/migration-v11-5.md)`.
The detail names the upgrades, so the report can point to them.

## version-13

A board at the version before this one. Load it into a fresh schema 14 board, then run G2 only.

```sql
UPDATE schema_version SET version = 13 WHERE id = 1;
```

G2 fires one row: `schema-version|schema_version|13 (run upgrade-13-to-14.sh, see docs/migration-v11-5.md)`.
The detail names the upgrade, so the report can point to it.

## messy

A board that breaks the rules on purpose. It writes around the triggers: plain `INSERT` for rows the
triggers only guard on `UPDATE`, foreign keys off for one orphan, and check constraints off for one
bad word. Each fault is named by the assertion that must catch it.

```sql
PRAGMA foreign_keys = OFF;
PRAGMA ignore_check_constraints = ON;
INSERT INTO goal (id,title,success_criteria,status,created_at,updated_at) VALUES
 ('GOAL-001','Build a CMS','Editors publish a page','open','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('GOAL-002','Bad word','Anything','bogus','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO project (id,goal_id,title,body,status,approved_by,approved_at,reviewed_by,reviewed_at,review_rounds,created_at,updated_at) VALUES
 ('PROJ-001','GOAL-001','Draft with a running plan','x','draft',NULL,NULL,NULL,NULL,0,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-002','GOAL-001','Approved by a robot','x','approved','robot','2026-01-01T00:00:00Z',NULL,NULL,0,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-003','GOAL-001','Reviewed by its builder','x','done','user','2026-01-01T00:00:00Z','developer','2026-01-02T00:00:00Z',1,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PROJ-4','GOAL-001','Proposed and empty','x','proposed',NULL,NULL,NULL,NULL,0,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO requirement (id,project_id,title,body,status,created_at,updated_at) VALUES
 ('REQ-001','PROJ-001','One','Acceptance:
- a','open','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-002','PROJ-002','Two','short','done','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('REQ-003','PROJ-003','Three','Acceptance:
- c','done','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan (id,requirement_id,kind,title,body,files,status,claimed_by,started_at,created_at,updated_at) VALUES
 ('PLAN-001','REQ-001','build','Out of turn','x','[]','in-progress','developer','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-002','REQ-002','build','Open under a done requirement','x','[]','open',NULL,NULL,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-003','REQ-003','build','Built by the reviewer','x','[]','done','developer','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z'),
 ('PLAN-004','REQ-003','fix','Fix nobody asked for','x','[]','open',NULL,NULL,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-404','2026-01-01T00:00:00Z','developer','Log for a plan that is gone.');
INSERT INTO issue (id,project_id,requirement_id,source,title,found_by,created_at,updated_at) VALUES
 ('ISSUE-001','PROJ-001','REQ-003','user','Points at another project','user','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO doc (slug,project_id,title,body,created_at,updated_at) VALUES ('early-doc','PROJ-001','Early doc','Written too soon.','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES (strftime('%Y-%m-%dT%H:%M:%SZ','now'),'orchestrator','started','shift','SHIFT-1','{}');
INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES (strftime('%Y-%m-%dT%H:%M:%SZ','now'),'orchestrator','started','shift','SHIFT-2','{}');
DELETE FROM event WHERE id = 2;
```

Faults, by assertion that must fire: G1 (the orphan log), G2 (GOAL-002 status), G3 (`PROJ-4`),
G4 (the robot approver), G5 (REQ-001, REQ-002, REQ-003), G6 (PLAN-001), G7 (PROJ-003), G8 (ISSUE-001
and PLAN-004), G9 (no `approved` event for PROJ-002 or PROJ-003), G10 (early-doc), G11 (the deleted
event), C1.a (PROJ-4 and plans with no capability), C3.a (PLAN-003 done with no log), C3.b (PROJ-003
has no shape), C6 (early-doc has no author), S1 (two open shifts with empty payloads). Every other
assertion returns nothing on `messy`. Their faults are injected one at a time instead, as
described in section 1 of `expectations.md`.

Sanity: `SELECT COUNT(*) FROM project;` Expected: `4`.

## upgrade-gap

Not a board that stays healthy: it shows that G11 accepts the one gap the version 11 to 12 upgrade
records, and no other. Load it into a fresh schema 14 board. The second and third statements are
run one after the other, and G11 is run after each.

```sql
PRAGMA foreign_keys = ON;
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-001','One','c','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-002','Two','c','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-003','Three','c','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
DELETE FROM event WHERE id = 2;
```

G11 fires `event-id-gap` (2 rows are missing one id). Then record the gap as the upgrade does:

```sql
INSERT INTO guild_state (key, value) VALUES ('upgrade-v12', '{"from":11,"to":12,"events_removed":1,"event_gap":1,"qa_issues_converted":0}');
```

G11 returns nothing. Then delete one more event, `DELETE FROM event WHERE id = 1;`: G11 fires again,
because two ids are now missing and only one is recorded.
