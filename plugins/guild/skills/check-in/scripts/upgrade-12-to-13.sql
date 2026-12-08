-- =====================================================================================
-- guild: upgrade a LOCAL board from schema version 12 to version 13
-- =====================================================================================
-- Run only by skills/check-in/scripts/upgrade-12-to-13.sh, on a COPY of the board, never on
-- the live file. The runner has already checked the version, made the backup and
-- copied the board; after this file it applies schema-v13.sql to the copy (that recreates every
-- view, trigger and index), verifies the copy and only then swaps it in.
--
-- What it does, in order:
--   1. drops every view and trigger of version 12. This is a fixed list copied from
--      skills/check-in/scripts/schema-v12.sql, not read from the board, because a view or
--      trigger that still names a table can stop that table being dropped.
--   2. records the upgrade in guild_state key `upgrade-v13` (JSON).
--   3. rebuilds `goal`, `project`, `requirement` and `plan` with the version 13 CHECK lists
--      (`cancelled` is a valid status, and a cancelled project may have no approval) and, for
--      `goal`, the new `auto_close` column. Each table is copied in ONE `INSERT ... SELECT` in
--      the old row order, so no trigger fires, no event is written, `updated_at` and every other
--      column stay as they were, and every goal gets the default `auto_close` 1. A goal that
--      was `done` stays done, and no goal is closed or reopened by the upgrade.
--   4. drops each old table and renames the new one to its name. Foreign keys are OFF, so the
--      tables that point at them (issue, doc, plan_capability, plan_dependency, project_dependency,
--      plan_log) keep their rows, and they find the new table by name.
--   5. sets the version to 13.
--
-- The four `CREATE TABLE <name>_v13` below must stay identical to `CREATE TABLE <name>` in
-- schema-v13.sql (only the name differs). evals/board/upgrade-check.sh compares them.
-- Do not put a `;` at the end of a comment line: tursodb ends a statement there.
-- =====================================================================================

PRAGMA foreign_keys = OFF;

-- ---- 1. every view and trigger of version 12 ----------------------------------------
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
SELECT 'upgrade-v13',
       json_object('from', 12, 'to', 13,
                   'at', strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
                   'backup', '.guild/guild.v12.db');

-- ---- 3.1 goal ------------------------------------------------------------------
CREATE TABLE goal_v13 (
  id               TEXT PRIMARY KEY,           -- GOAL-001
  title            TEXT NOT NULL,              -- 'Build a CMS system'
  body             TEXT NOT NULL DEFAULT '',
  -- How to tell the goal is met. A number with a target ('p95 page load under 1s') or a
  -- plain outcome ('editors can publish without a developer'). Never empty, because a
  -- goal nobody can check is a goal nobody can close.
  success_criteria TEXT NOT NULL CHECK (length(trim(success_criteria)) > 0),
  status           TEXT NOT NULL DEFAULT 'open'
                   -- STATUS LIST: a new goal status is added here
                   CHECK (status IN ('open', 'in-progress', 'done', 'cancelled')),
  priority         INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
  created_at       TEXT NOT NULL,
  updated_at       TEXT NOT NULL,
  -- 1 closes by itself when its work is finished. 0 is a standing goal that only the owner
  -- closes. Last in the table so the upgrade copies the columns in order.
  auto_close       INTEGER NOT NULL DEFAULT 1 CHECK (auto_close IN (0, 1))
) STRICT;

INSERT INTO goal_v13 (id, title, body, success_criteria, status, priority, created_at, updated_at)
SELECT id, title, body, success_criteria, status, priority, created_at, updated_at
  FROM goal
 ORDER BY rowid;

DROP TABLE goal;
ALTER TABLE goal_v13 RENAME TO goal;

-- ---- 3.2 project ------------------------------------------------------------------
CREATE TABLE project_v13 (
  id            TEXT PRIMARY KEY,              -- PROJ-001
  goal_id       TEXT NOT NULL REFERENCES goal(id),
  title         TEXT NOT NULL,                 -- 'Implement user registration'
  body          TEXT NOT NULL DEFAULT '',
  status        TEXT NOT NULL DEFAULT 'draft'
                -- STATUS LIST: a new project status is added here
                CHECK (status IN ('draft', 'proposed', 'approved', 'in-progress', 'done',
                                  'cancelled')),
  priority      INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
  approved_by   TEXT,
  approved_at   TEXT,
  shape         TEXT CHECK (shape IS NULL OR shape IN ('single', 'parallel', 'workflow')),
  reviewed_by   TEXT,
  reviewed_at   TEXT,
  review_rounds INTEGER NOT NULL DEFAULT 0 CHECK (review_rounds >= 0),
  documented_at TEXT,
  created_at    TEXT NOT NULL,
  updated_at    TEXT NOT NULL,
  -- approved, started and finished work carries who approved it and when. A cancelled
  -- project may never have been approved, so it is allowed without.
  -- STATUS LIST: a new project status that needs no approval is added to this list
  CHECK (status IN ('draft', 'proposed', 'cancelled')
         OR (approved_by IS NOT NULL AND approved_at IS NOT NULL)),
  -- a review names its reviewer
  CHECK ((reviewed_at IS NULL) = (reviewed_by IS NULL)),
  CHECK (documented_at IS NULL OR reviewed_at IS NOT NULL)
) STRICT;

INSERT INTO project_v13 (id, goal_id, title, body, status, priority, approved_by, approved_at, shape,
                        reviewed_by, reviewed_at, review_rounds, documented_at, created_at, updated_at)
SELECT id, goal_id, title, body, status, priority, approved_by, approved_at, shape,
                        reviewed_by, reviewed_at, review_rounds, documented_at, created_at, updated_at
  FROM project
 ORDER BY rowid;

DROP TABLE project;
ALTER TABLE project_v13 RENAME TO project;

-- ---- 3.3 requirement ------------------------------------------------------------------
CREATE TABLE requirement_v13 (
  id          TEXT PRIMARY KEY,                -- REQ-001
  project_id  TEXT NOT NULL REFERENCES project(id),
  title       TEXT NOT NULL,
  body        TEXT NOT NULL DEFAULT '',        -- the requirement, with acceptance criteria
  status      TEXT NOT NULL DEFAULT 'open'
              -- STATUS LIST: a new requirement status is added here
              CHECK (status IN ('open', 'in-progress', 'done', 'cancelled')),
  priority    INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
) STRICT;

INSERT INTO requirement_v13 (id, project_id, title, body, status, priority, created_at, updated_at)
SELECT id, project_id, title, body, status, priority, created_at, updated_at
  FROM requirement
 ORDER BY rowid;

DROP TABLE requirement;
ALTER TABLE requirement_v13 RENAME TO requirement;

-- ---- 3.4 plan ------------------------------------------------------------------
CREATE TABLE plan_v13 (
  id             TEXT PRIMARY KEY,             -- PLAN-001
  requirement_id TEXT NOT NULL REFERENCES requirement(id),
  kind           TEXT NOT NULL DEFAULT 'build'
                 CHECK (kind IN ('build', 'fix')),
  title          TEXT NOT NULL,
  body           TEXT NOT NULL DEFAULT '',     -- the plan itself
  files          TEXT NOT NULL DEFAULT '[]'
                 CHECK (json_valid(files) AND json_type(files) = 'array'),
  status         TEXT NOT NULL DEFAULT 'open'
                 -- STATUS LIST: a new plan status is added here
                 CHECK (status IN ('open', 'in-progress', 'done', 'cancelled')),
  priority       INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
  claimed_by     TEXT,
  started_at     TEXT,
  finished_at    TEXT,
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL
) STRICT;

INSERT INTO plan_v13 (id, requirement_id, kind, title, body, files, status, priority, claimed_by,
                     started_at, finished_at, created_at, updated_at)
SELECT id, requirement_id, kind, title, body, files, status, priority, claimed_by,
                     started_at, finished_at, created_at, updated_at
  FROM plan
 ORDER BY rowid;

DROP TABLE plan;
ALTER TABLE plan_v13 RENAME TO plan;

-- ---- 5. the version -----------------------------------------------------------------
UPDATE schema_version SET version = 13,
       applied_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
 WHERE id = 1;

PRAGMA foreign_keys = ON;
