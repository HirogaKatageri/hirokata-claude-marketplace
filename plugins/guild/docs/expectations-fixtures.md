# Guild expectation fixtures (schema version 12)

An expectation in `expectations.md` means something only against a known board. These are those
boards. Each fixture is one SQL seed that loads into a fresh schema 12 board on its own. No fixture
needs another one loaded first.

Healthy fixtures (every one except `messy` and `upgrade-gap`) must return zero rows for every
assertion. `messy` is the opposite: it holds on purpose the faults listed under it. `upgrade-gap` is
the second exception: its first block fires G11 on purpose, and the section says what each block
must return.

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

Expected: `12|0|0`.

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
records, and no other. Load it into a fresh schema 12 board. The second and third statements are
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
