-- =====================================================================================
-- guild: upgrade a LOCAL board from schema version 11 to version 12
-- =====================================================================================
-- Run only by skills/check-in/scripts/upgrade-11-to-12.sh, on a COPY of the board, never on
-- the live file. The runner has already checked the version, made the backup and
-- copied the board; after this file it applies schema-v12.sql to the copy (that recreates every
-- view, trigger and index), verifies the copy and only then swaps it in.
--
-- What it does, in order:
--   1. drops every view and trigger of version 11. This is a fixed list copied from the
--      version 11 schema, not read from the board, because `DROP TABLE issue` fails while a
--      view or trigger still names it.
--   2. records the upgrade in guild_state key `upgrade-v12` (JSON): how many events it
--      removes, and `event_gap`, how many of those sit below the newest kept event, which is
--      the gap docs/expectations.md G11 must accept.
--   3. rebuilds `issue` with the version 12 CHECK and turns each `qa` issue into a
--      `discovered` one. The rows are copied in ONE `INSERT ... SELECT`, so no trigger fires
--      and `updated_at` and every other column stay as they were.
--   4. deletes the events of the removed tables and drops the three tables.
--   5. sets the version to 12.
--
-- The `CREATE TABLE issue_v12` below must stay identical to `CREATE TABLE issue` in
-- schema-v12.sql (only the name differs). evals/board/upgrade-check.sh compares them.
-- Do not put a `;` at the end of a comment line: tursodb ends a statement there.
-- =====================================================================================

PRAGMA foreign_keys = OFF;

-- ---- 1. every view and trigger of version 11 ----------------------------------------
DROP VIEW IF EXISTS v_unfinished_deps;
DROP VIEW IF EXISTS v_plan_waits;
DROP VIEW IF EXISTS v_goals_without_projects;
DROP VIEW IF EXISTS v_projects_without_requirements;
DROP VIEW IF EXISTS v_requirements_without_plans;
DROP VIEW IF EXISTS v_plans_without_capabilities;
DROP VIEW IF EXISTS v_projects_to_propose;
DROP VIEW IF EXISTS v_projects_proposed;
DROP VIEW IF EXISTS v_projects_ready;
DROP VIEW IF EXISTS v_plans_ready;
DROP VIEW IF EXISTS v_plans_blocked;
DROP VIEW IF EXISTS v_plans_running;
DROP VIEW IF EXISTS v_plans_stuck;
DROP VIEW IF EXISTS v_projects_to_review;
DROP VIEW IF EXISTS v_projects_to_document;
DROP VIEW IF EXISTS v_goals_complete;
DROP VIEW IF EXISTS v_requirement_progress;
DROP VIEW IF EXISTS v_project_progress;
DROP VIEW IF EXISTS v_goal_progress;
DROP VIEW IF EXISTS v_open_issues;
DROP VIEW IF EXISTS v_issues_without_fix;
DROP VIEW IF EXISTS v_issue_mismatch;
DROP VIEW IF EXISTS v_review_conflicts;
DROP VIEW IF EXISTS v_plans_out_of_turn;
DROP VIEW IF EXISTS v_coverage_due;
DROP VIEW IF EXISTS v_doc_current;
DROP VIEW IF EXISTS v_doc_neighbors;
DROP VIEW IF EXISTS v_doc_related;
DROP VIEW IF EXISTS v_doc_tags;
DROP VIEW IF EXISTS v_recent_activity;
DROP VIEW IF EXISTS v_brief;
DROP VIEW IF EXISTS v_plans_pending_approval;

DROP TRIGGER IF EXISTS trg_goal_created;
DROP TRIGGER IF EXISTS trg_goal_moved;
DROP TRIGGER IF EXISTS trg_goal_touch;
DROP TRIGGER IF EXISTS trg_project_created;
DROP TRIGGER IF EXISTS trg_project_reviewer_independent;
DROP TRIGGER IF EXISTS trg_project_starts_goal;
DROP TRIGGER IF EXISTS trg_project_stopped;
DROP TRIGGER IF EXISTS trg_project_moved;
DROP TRIGGER IF EXISTS trg_project_approved;
DROP TRIGGER IF EXISTS trg_project_reviewed;
DROP TRIGGER IF EXISTS trg_project_documented;
DROP TRIGGER IF EXISTS trg_project_touch;
DROP TRIGGER IF EXISTS trg_requirement_created;
DROP TRIGGER IF EXISTS trg_requirement_starts_project;
DROP TRIGGER IF EXISTS trg_requirement_finishes_project;
DROP TRIGGER IF EXISTS trg_requirement_moved;
DROP TRIGGER IF EXISTS trg_requirement_touch;
DROP TRIGGER IF EXISTS trg_plan_created;
DROP TRIGGER IF EXISTS trg_plan_needs_approved_project;
DROP TRIGGER IF EXISTS trg_plan_starts_requirement;
DROP TRIGGER IF EXISTS trg_plan_finishes_requirement;
DROP TRIGGER IF EXISTS trg_plan_moved;
DROP TRIGGER IF EXISTS trg_plan_claimed;
DROP TRIGGER IF EXISTS trg_plan_touch;
DROP TRIGGER IF EXISTS trg_planlog_created;
DROP TRIGGER IF EXISTS trg_issue_created;
DROP TRIGGER IF EXISTS trg_issue_moved;
DROP TRIGGER IF EXISTS trg_issue_touch;
DROP TRIGGER IF EXISTS trg_coverage_inspected;
DROP TRIGGER IF EXISTS trg_inspection_moved;
DROP TRIGGER IF EXISTS trg_doc_created;
DROP TRIGGER IF EXISTS trg_doc_moved;
DROP TRIGGER IF EXISTS trg_doc_revised;
DROP TRIGGER IF EXISTS trg_doc_touch;
DROP TRIGGER IF EXISTS trg_doc_tagged;
DROP TRIGGER IF EXISTS trg_docedge_linked;
DROP TRIGGER IF EXISTS trg_docedge_unlinked;
DROP TRIGGER IF EXISTS trg_plan_decided;

-- ---- 2. the record of the upgrade ---------------------------------------------------
INSERT OR REPLACE INTO guild_state (key, value)
SELECT 'upgrade-v12',
       json_object('from', 11, 'to', 12,
                   'at', strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
                   'backup', '.guild/guild.v11.db',
                   'events_removed',
                   (SELECT COUNT(*) FROM event
                     WHERE subject_type IN ('coverage', 'inspection')),
                   'event_gap',
                   (SELECT COUNT(*) FROM event
                     WHERE subject_type IN ('coverage', 'inspection')
                       AND id < COALESCE((SELECT MAX(id) FROM event
                                           WHERE subject_type NOT IN ('coverage', 'inspection')), 0)),
                   'qa_issues_converted',
                   (SELECT COUNT(*) FROM issue WHERE source = 'qa'));

-- ---- 3. the issue table, with the version 12 CHECK ----------------------------------
CREATE TABLE issue_v12 (
  id             TEXT PRIMARY KEY,             -- ISSUE-001
  project_id     TEXT NOT NULL REFERENCES project(id),
  requirement_id TEXT REFERENCES requirement(id),
  plan_id        TEXT REFERENCES plan(id),
  source         TEXT NOT NULL
                 CHECK (source IN ('review', 'execution', 'discovered', 'requirement',
                                   'user')),
  severity       TEXT NOT NULL DEFAULT 'major'
                 CHECK (severity IN ('critical', 'major', 'minor', 'nit')),
  status         TEXT NOT NULL DEFAULT 'open'
                 CHECK (status IN ('open', 'in-progress', 'done', 'wontfix')),
  title          TEXT NOT NULL,
  body           TEXT NOT NULL DEFAULT '',
  file           TEXT,
  line           INTEGER,
  found_by       TEXT NOT NULL,                -- agent name or 'user'
  fix_plan_id    TEXT REFERENCES plan(id),
  fix_ref        TEXT NOT NULL DEFAULT '',
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL,
  -- an execution failure always names the plan that failed
  CHECK (source <> 'execution' OR plan_id IS NOT NULL),
  -- a requirement stop always names the requirement that is wrong
  CHECK (source <> 'requirement' OR requirement_id IS NOT NULL),
  -- a fixed issue says where the fix is
  CHECK (status <> 'done' OR fix_plan_id IS NOT NULL OR length(trim(fix_ref)) > 0)
) STRICT;

INSERT INTO issue_v12 (id, project_id, requirement_id, plan_id, source, severity, status,
                       title, body, file, line, found_by, fix_plan_id, fix_ref,
                       created_at, updated_at)
SELECT id, project_id, requirement_id, plan_id,
       CASE WHEN source = 'qa' THEN 'discovered' ELSE source END,
       severity, status, title,
       CASE WHEN source <> 'qa' THEN body
            WHEN length(trim(body)) = 0 THEN 'Found by a QA pass.'
            ELSE 'Found by a QA pass. ' || body END,
       file, line, found_by, fix_plan_id, fix_ref, created_at, updated_at
  FROM issue
 ORDER BY rowid;

DROP TABLE issue;
ALTER TABLE issue_v12 RENAME TO issue;

-- ---- 4. the testing rows and tables -------------------------------------------------
DELETE FROM event WHERE subject_type IN ('coverage', 'inspection');
DROP TABLE inspection_coverage;
DROP TABLE inspection;
DROP TABLE coverage;

-- ---- 5. the version -----------------------------------------------------------------
UPDATE schema_version SET version = 12,
       applied_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
 WHERE id = 1;

PRAGMA foreign_keys = ON;
