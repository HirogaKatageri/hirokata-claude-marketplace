-- Frozen fixture for upgrade-check.sh: the schema version 11 file, copied unchanged from plugin 11.1.0 (commit 1a2f71f). Do not edit.
-- =====================================================================================
-- guild — THE SCHEMA IS THE TOOL                                   (schema version 11)
-- =====================================================================================
--
-- APPLY IT
--
--   export PATH="$HOME/.turso:$PATH"
--   tursodb .guild/guild.db < schema.sql
--
-- It is IDEMPOTENT. Tables are `CREATE TABLE IF NOT EXISTS`, so data survives. Views and
-- triggers are DROPPED AND RECREATED every time, so re-applying the file is how a rule
-- changes. Seed rows are guarded by `WHERE NOT EXISTS`.
--
-- VERSION 11 IS A FRESH START. It does not migrate version 10. Plan approval, plan pins,
-- worktree isolation and the goal and requirement dependency tables are gone, and no script
-- converts an old board. A board reporting `SELECT version FROM schema_version` below 11
-- must be archived (rename it to `guild.v10.db`) and a new `.guild/guild.db` created from
-- this file. Applying this file over an old board leaves old tables beside the new ones.
--
-- ------------------------------------------------------------------------------------
-- THE MODEL, TOP TO BOTTOM
--
--   goal         what the user wants to achieve. Its `success_criteria` says how to tell.
--   project      a piece that one agent can build in its context. THE USER APPROVES A
--                PROJECT ONCE, with its requirements and plans together.
--   requirement  one thing the project must do, with acceptance criteria.
--   plan         HOW part of a requirement is built. It names the capabilities it needs,
--                and the orchestrator picks the agent whose frontmatter covers them.
--
--   issue        a problem found by a review, a failed plan, QA or the user, or a
--                requirement that turned out wrong. Always tied to a project.
--   doc          what was built and why, written after a project's review.
--
-- ------------------------------------------------------------------------------------
-- STATUS
--
--   goal, requirement, plan:   open -> in-progress -> done
--
--   project:  draft        requirements or plans are still being written
--             proposed     written, waiting for the user to approve it
--             approved     the user said yes. It may be built.
--             in-progress  a plan of it has started
--             done         every requirement is done
--
-- Approval is a project status, plus `approved_by` and `approved_at`. A plan has no
-- approval of its own: approving the project approves everything under it.
--
-- A REQUIREMENT STOP. When a builder finds that a requirement itself is wrong, it files an
-- issue with `source = 'requirement'`, the orchestrator stops the run and moves the project
-- back to `proposed`. `v_projects_proposed` shows it with the open stop issue. Plans that
-- are done stay done.
--
-- Status ROLLS UP by trigger, so nobody has to remember to do it:
--   * a plan going `in-progress` moves its requirement, then its approved project and its
--     goal, to `in-progress` when they are still waiting
--   * the last requirement of a project going `done` moves the project to `done`
--   * the last plan of a requirement going `done` moves the requirement to `done`
-- A GOAL NEVER CLOSES ITSELF. `v_goals_complete` lists goals whose projects are all done
-- and documented, for a person to rule on.
--
-- ------------------------------------------------------------------------------------
-- DEPENDENCIES
--
-- `project_dependency` orders projects, such as the second half of a project that was too
-- big for one agent. `plan_dependency` orders plans inside a project. A plan is READY when
-- its project is approved or in progress, it is `open`, and every plan it depends on and
-- every project its project depends on is done. `v_plans_ready` is the one definition.
--
-- ------------------------------------------------------------------------------------
-- WHAT THE SCHEMA ENFORCES THAT IS NEW IN VERSION 11
--
--   * a plan cannot leave `open` unless its project is approved or in progress
--   * a project cannot be approved, started or done without `approved_by` and `approved_at`
--   * a reviewer cannot review a project it built a plan for (`reviewed_by` is checked
--     against `plan.claimed_by`)
--
-- WHAT THIS FILE CANNOT ENFORCE
--
--   1. WHO MOVES A STATUS. SQL has no identity. `guild_state.actor` is a label. Only the
--      orchestrator moves a project, requirement or issue status and approves in a shift.
--      A BUILDER MOVES ONLY THE STATUS OF ITS OWN PLANS, so a crashed run resumes from the
--      board.
--   2. DEPENDENCY CYCLES. A self-dependency is refused, but A -> B -> A is not, because
--      tursodb has no `WITH RECURSIVE`. A cycle stalls every plan in it silently.
--      `v_plans_blocked` shows the plans waiting.
--   3. FILE DISJOINTNESS. `plan.files` lists what a plan touches. That plans running at
--      the same time touch different files is the orchestrator's check, and nothing here
--      verifies it.
--   4. CAPABILITY SPELLING. A misspelled capability inserts fine and matches nobody.
--      `v_projects_to_propose` holds a project back until every plan has a capability,
--      and the orchestrator checks the roster covers it.
--   5. HUMAN APPROVAL. `approved_by` is a column anyone can write. In a check-in the user
--      approves. In a shift the orchestrator approves and signs it.
--   6. ISSUE CONSISTENCY. `v_issue_mismatch` lists issues whose requirement or plan is not
--      under the issue's project.
--
-- ------------------------------------------------------------------------------------
-- ENGINE NOTES — tursodb
--
--   * No `WITH RECURSIVE`, no FTS5. Every view here is one hop.
--   * STRICT tables accept INT, INTEGER, REAL, TEXT, BLOB and ANY. Keep to TEXT and
--     INTEGER.
--   * The stdin splitter ends a statement at a `;` that ends a line, even inside a
--     string. Send free text as CAST(x'<hex>' AS TEXT). Nothing in this file has a `;`
--     inside a string or at the end of a comment line. Keep it that way.
--   * Widening a CHECK means rebuilding the table. Choose words you can live with.
--
-- TIMESTAMPS are UTC text to the SECOND everywhere, `%Y-%m-%dT%H:%M:%SZ`, including
-- `event.ts`. One format means plain text comparison is correct. Events in the same
-- second are ordered by `event.id`.
--
-- IDS are text with a prefix: GOAL-001, PROJ-001, REQ-001, PLAN-001, ISSUE-001. Views
-- never order by id alone, because 'PLAN-1000' sorts before 'PLAN-999' as text. They
-- order by priority, then `created_at`, then id.
-- =====================================================================================


-- =====================================================================================
-- PRAGMAS — `busy_timeout` and `foreign_keys` are per connection. Re-issue them at the
-- top of every script, or foreign keys are off for that session.
-- =====================================================================================
PRAGMA journal_mode = WAL;
PRAGMA busy_timeout = 5000;
PRAGMA foreign_keys = ON;


-- =====================================================================================
-- BOOKKEEPING — schema_version, guild_state
-- =====================================================================================
CREATE TABLE IF NOT EXISTS schema_version (
  id         INTEGER PRIMARY KEY CHECK (id = 1),
  version    INTEGER NOT NULL,
  applied_at TEXT
) STRICT;

INSERT INTO schema_version (id, version, applied_at)
SELECT 1, 11, strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
WHERE NOT EXISTS (SELECT 1 FROM schema_version WHERE id = 1);

-- Seeded keys:
--   last-checkin  when the last check-in or shift started. 'null' until the first one.
--   actor         who is writing right now. Every trigger copies it into `event.actor`.
CREATE TABLE IF NOT EXISTS guild_state (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL DEFAULT ''
) STRICT;

INSERT INTO guild_state (key, value)
SELECT 'last-checkin', 'null'
WHERE NOT EXISTS (SELECT 1 FROM guild_state WHERE key = 'last-checkin');

INSERT INTO guild_state (key, value)
SELECT 'actor', 'orchestrator'
WHERE NOT EXISTS (SELECT 1 FROM guild_state WHERE key = 'actor');


-- =====================================================================================
-- THE HIERARCHY — goal, project, requirement, plan
-- =====================================================================================
-- Priority is 1 (highest) to 5 (lowest) everywhere it appears.

CREATE TABLE IF NOT EXISTS goal (
  id               TEXT PRIMARY KEY,           -- GOAL-001
  title            TEXT NOT NULL,              -- 'Build a CMS system'
  body             TEXT NOT NULL DEFAULT '',
  -- How to tell the goal is met. A number with a target ('p95 page load under 1s') or a
  -- plain outcome ('editors can publish without a developer'). Never empty, because a
  -- goal nobody can check is a goal nobody can close.
  success_criteria TEXT NOT NULL CHECK (length(trim(success_criteria)) > 0),
  status           TEXT NOT NULL DEFAULT 'open'
                   CHECK (status IN ('open', 'in-progress', 'done')),
  priority         INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
  created_at       TEXT NOT NULL,
  updated_at       TEXT NOT NULL
) STRICT;

-- A project is the unit of approval, of execution and of review.
--
--   status        draft -> proposed -> approved -> in-progress -> done (see the header)
--   approved_by   'user' in a check-in, 'orchestrator' in a shift
--   shape         how the run is staffed, set by the orchestrator when it starts:
--                   single    one builder agent runs every plan. The default.
--                   parallel  several builders, on plans with separate files
--                   workflow  a dynamic workflow, for a large project
--   reviewed_by   the reviewer's name. It is never an agent that built a plan here.
--   review_rounds how many reviews have finished. Fixes after a review run without a new
--                 approval and are reviewed once more, then what is left goes to the user.
--   reviewed_at   and
--   documented_at mark the two steps after `done`: the review, which files issues, and
--                 the documentation, which writes docs.
CREATE TABLE IF NOT EXISTS project (
  id            TEXT PRIMARY KEY,              -- PROJ-001
  goal_id       TEXT NOT NULL REFERENCES goal(id),
  title         TEXT NOT NULL,                 -- 'Implement user registration'
  body          TEXT NOT NULL DEFAULT '',
  status        TEXT NOT NULL DEFAULT 'draft'
                CHECK (status IN ('draft', 'proposed', 'approved', 'in-progress', 'done')),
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
  -- approved, started and finished work carries who approved it and when
  CHECK (status IN ('draft', 'proposed')
         OR (approved_by IS NOT NULL AND approved_at IS NOT NULL)),
  -- a review names its reviewer
  CHECK ((reviewed_at IS NULL) = (reviewed_by IS NULL)),
  CHECK (documented_at IS NULL OR reviewed_at IS NOT NULL)
) STRICT;

-- `project_id` is REQUIRED. Every requirement traces to a project and a goal.
CREATE TABLE IF NOT EXISTS requirement (
  id          TEXT PRIMARY KEY,                -- REQ-001
  project_id  TEXT NOT NULL REFERENCES project(id),
  title       TEXT NOT NULL,
  body        TEXT NOT NULL DEFAULT '',        -- the requirement, with acceptance criteria
  status      TEXT NOT NULL DEFAULT 'open'
              CHECK (status IN ('open', 'in-progress', 'done')),
  priority    INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL
) STRICT;

-- ---- plan ---------------------------------------------------------------------------
-- HOW part of a requirement is built. A builder runs one plan or many, in order.
--
--   kind     build  writes or changes the product, tests included
--            fix    resolves one or more issues. Linked from `issue.fix_plan_id`.
--   files    a JSON array of the paths this plan touches
--   claimed_by  the agent that actually ran it. A reviewer never appears here.
--
-- A plan has NO approval. It runs when its project is approved.
--
-- A FAILED PLAN STAYS `in-progress`. The orchestrator files an issue with
-- `source = 'execution'` and this plan's id, and `v_plans_stuck` lists it. When that issue
-- is resolved the orchestrator sets the plan back to `open` to run again, or to `done`
-- when the fix covered it.
CREATE TABLE IF NOT EXISTS plan (
  id             TEXT PRIMARY KEY,             -- PLAN-001
  requirement_id TEXT NOT NULL REFERENCES requirement(id),
  kind           TEXT NOT NULL DEFAULT 'build'
                 CHECK (kind IN ('build', 'fix')),
  title          TEXT NOT NULL,
  body           TEXT NOT NULL DEFAULT '',     -- the plan itself
  files          TEXT NOT NULL DEFAULT '[]'
                 CHECK (json_valid(files) AND json_type(files) = 'array'),
  status         TEXT NOT NULL DEFAULT 'open'
                 CHECK (status IN ('open', 'in-progress', 'done')),
  priority       INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
  claimed_by     TEXT,
  started_at     TEXT,
  finished_at    TEXT,
  created_at     TEXT NOT NULL,
  updated_at     TEXT NOT NULL
) STRICT;

-- ---- plan_capability ----------------------------------------------------------------
-- What a plan needs, matched for EQUALITY against `capabilities:` in agent frontmatter.
-- Every row is required. Matching rule, applied by the orchestrator: an agent is eligible
-- when it covers EVERY capability of the plan. Rank by fewest declared capabilities (a
-- specialist beats a generalist), then name.
CREATE TABLE IF NOT EXISTS plan_capability (
  plan_id    TEXT NOT NULL REFERENCES plan(id) ON DELETE CASCADE,
  capability TEXT NOT NULL
             CHECK (length(capability) BETWEEN 1 AND 64
                    AND capability GLOB '[a-z]*'
                    AND NOT capability GLOB '*[^a-z0-9-]*'),
  PRIMARY KEY (plan_id, capability)
) STRICT;


-- =====================================================================================
-- DEPENDENCIES — one table per level, both ends a real foreign key
-- =====================================================================================
-- Read a row as "<id> depends on <depends_on>". Direct dependencies only.

CREATE TABLE IF NOT EXISTS project_dependency (
  project_id TEXT NOT NULL REFERENCES project(id) ON DELETE CASCADE,
  depends_on TEXT NOT NULL REFERENCES project(id) ON DELETE CASCADE,
  PRIMARY KEY (project_id, depends_on),
  CHECK (project_id <> depends_on)
) STRICT;

CREATE TABLE IF NOT EXISTS plan_dependency (
  plan_id    TEXT NOT NULL REFERENCES plan(id) ON DELETE CASCADE,
  depends_on TEXT NOT NULL REFERENCES plan(id) ON DELETE CASCADE,
  PRIMARY KEY (plan_id, depends_on),
  CHECK (plan_id <> depends_on)
) STRICT;


-- =====================================================================================
-- RECORDS — plan_log, issue
-- =====================================================================================

-- Append-only notes from the agent running a plan. Send `entry` as hex. This log is how
-- an interrupted run resumes.
CREATE TABLE IF NOT EXISTS plan_log (
  id      INTEGER PRIMARY KEY,
  plan_id TEXT NOT NULL REFERENCES plan(id),
  ts      TEXT NOT NULL,
  agent   TEXT NOT NULL,
  entry   TEXT NOT NULL
) STRICT;

-- ---- issue --------------------------------------------------------------------------
-- Every problem the guild knows about, from any source, ALWAYS tied to a project.
--
--   source    review      the project review found it
--             execution   a plan failed while running. `plan_id` is that plan, and the
--                         plan shows in `v_plans_stuck` until the issue is resolved.
--             discovered  an agent found it while running a plan, outside that plan's
--                         scope. The plan is NOT stuck.
--             requirement a builder found a requirement wrong. `requirement_id` names it.
--                         The project goes back to `proposed` for the user.
--             qa          a QA pass found it
--             user        the user reported it
--   status    open -> in-progress -> done, or wontfix
--   fix_plan_id  the `fix` plan resolving it, when the fix is guild work
--   fix_ref      a commit, PR or release, or 'user approved' for a requirement issue
--
-- A review never fixes anything. It writes issues and stops.
CREATE TABLE IF NOT EXISTS issue (
  id             TEXT PRIMARY KEY,             -- ISSUE-001
  project_id     TEXT NOT NULL REFERENCES project(id),
  requirement_id TEXT REFERENCES requirement(id),
  plan_id        TEXT REFERENCES plan(id),
  source         TEXT NOT NULL
                 CHECK (source IN ('review', 'execution', 'discovered', 'requirement',
                                   'qa', 'user')),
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


-- =====================================================================================
-- QUALITY AREAS — coverage, inspection, inspection_coverage
-- =====================================================================================
-- Unchanged from version 10. What the product is made of from a QA point of view, and
-- the passes that visit it. Defects a pass finds are `issue` rows with source 'qa'.

CREATE TABLE IF NOT EXISTS coverage (
  id                TEXT PRIMARY KEY,          -- 'checkout-flow'
  area              TEXT NOT NULL,
  risk              TEXT NOT NULL DEFAULT 'medium'
                    CHECK (risk IN ('high', 'medium', 'low')),
  spec_path         TEXT,
  last_inspected_at TEXT,
  notes             TEXT NOT NULL DEFAULT ''
) STRICT;

-- `trigger` is left open on purpose. Only 'manual' is written today.
CREATE TABLE IF NOT EXISTS inspection (
  id          TEXT PRIMARY KEY,                -- INSP-001
  scope       TEXT NOT NULL,
  "trigger"   TEXT NOT NULL DEFAULT 'manual',
  status      TEXT NOT NULL DEFAULT 'open'
              CHECK (status IN ('open', 'in-progress', 'done')),
  started_at  TEXT,
  finished_at TEXT
) STRICT;

CREATE TABLE IF NOT EXISTS inspection_coverage (
  inspection_id TEXT NOT NULL REFERENCES inspection(id),
  coverage_id   TEXT NOT NULL REFERENCES coverage(id),
  verdict       TEXT CHECK (verdict IS NULL
                            OR verdict IN ('pass', 'issues', 'not-reached')),
  PRIMARY KEY (inspection_id, coverage_id)
) STRICT;


-- =====================================================================================
-- THE LIBRARY — doc, doc_tag, doc_edge, doc_revision
-- =====================================================================================
-- A graph of documentation. Each `doc` is a NODE. Each `doc_edge` is a typed, directed
-- link between two docs. `doc_tag` holds the keywords that say what a doc is for, and two
-- docs sharing a tag are related even before anyone links them (`v_doc_related`).
--
-- After a project's review, the librarian writes what was done: one or more docs with
-- `project_id` set, tagged, and linked to the docs they build on.
--
--   kind    business   the domain's rules
--           technical  how a part of the system works now
--           decision   one choice, its reasons and the alternatives (an ADR)
--           research   an outside lookup worth keeping
--           runbook    steps for an operation
--           reference  anything else
--   status  draft | current | superseded | rejected. Superseded and rejected docs stay,
--           because they are how a reader learns why things changed.

CREATE TABLE IF NOT EXISTS doc (
  slug       TEXT PRIMARY KEY,                 -- 'user-registration-flow'
  project_id TEXT REFERENCES project(id),      -- the project it documents, if any
  title      TEXT NOT NULL,
  body       TEXT NOT NULL,
  kind       TEXT NOT NULL DEFAULT 'reference'
             CHECK (kind IN ('business', 'technical', 'decision',
                             'research', 'runbook', 'reference')),
  status     TEXT NOT NULL DEFAULT 'current'
             CHECK (status IN ('draft', 'current', 'superseded', 'rejected')),
  author     TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
) STRICT;

-- Same alphabet as capabilities: lowercase letters, digits and '-', so 'Auth' and 'auth'
-- cannot become two tags.
CREATE TABLE IF NOT EXISTS doc_tag (
  slug TEXT NOT NULL REFERENCES doc(slug) ON DELETE CASCADE,
  tag  TEXT NOT NULL
       CHECK (length(tag) BETWEEN 1 AND 64
              AND tag GLOB '[a-z0-9]*'
              AND NOT tag GLOB '*[^a-z0-9-]*'),
  PRIMARY KEY (slug, tag)
) STRICT;

-- One row is one claim: <from_slug> --rel--> <to_slug>.
--   relates-to   general connection
--   refines      a narrower topic under the other
--   depends-on   read the other first
--   supersedes   replaces the other. Only counts while the newer doc is `current`.
--   contradicts  the two disagree and someone should resolve it
CREATE TABLE IF NOT EXISTS doc_edge (
  from_slug  TEXT NOT NULL REFERENCES doc(slug) ON DELETE CASCADE,
  rel        TEXT NOT NULL
             CHECK (rel IN ('relates-to', 'refines', 'depends-on',
                            'supersedes', 'contradicts')),
  to_slug    TEXT NOT NULL REFERENCES doc(slug) ON DELETE CASCADE,
  note       TEXT NOT NULL DEFAULT '',
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (from_slug, rel, to_slug),
  CHECK (from_slug <> to_slug)
) STRICT;

-- The body as it was BEFORE each change, written by `trg_doc_revised`. No foreign key,
-- so history survives a deleted doc.
CREATE TABLE IF NOT EXISTS doc_revision (
  id          INTEGER PRIMARY KEY,
  slug        TEXT NOT NULL,
  title       TEXT NOT NULL,
  body        TEXT NOT NULL,
  status      TEXT NOT NULL,
  replaced_at TEXT NOT NULL
) STRICT;


-- =====================================================================================
-- HISTORY — event
-- =====================================================================================
-- Written by triggers. Never updated or deleted by hand. `subject_type` is the subject's
-- table name, except 'shift', which a shift writes by hand for its `started` and `ended`
-- events. `verb` is open on purpose. The triggers below emit:
--
--   created  moved  approved  rejected  deleted  claimed  logged  reported
--   reviewed  documented  linked  unlinked  tagged  inspected
--
-- `payload` is JSON. A status change is {"from":"open","to":"in-progress"}.
CREATE TABLE IF NOT EXISTS event (
  id           INTEGER PRIMARY KEY,
  ts           TEXT NOT NULL,
  actor        TEXT NOT NULL,
  verb         TEXT NOT NULL,
  subject_type TEXT NOT NULL,
  subject_id   TEXT NOT NULL,
  payload      TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(payload))
) STRICT;

-- =====================================================================================
-- INDEXES — optimization only. Every query is correct without them.
-- =====================================================================================
CREATE INDEX IF NOT EXISTS project_by_goal     ON project(goal_id, status);
CREATE INDEX IF NOT EXISTS req_by_project      ON requirement(project_id, status);
CREATE INDEX IF NOT EXISTS plan_by_req         ON plan(requirement_id, status);
CREATE INDEX IF NOT EXISTS plancap_by_cap      ON plan_capability(capability);
CREATE INDEX IF NOT EXISTS projdep_by_dep      ON project_dependency(depends_on);
CREATE INDEX IF NOT EXISTS plandep_by_dep      ON plan_dependency(depends_on);
CREATE INDEX IF NOT EXISTS planlog_by_plan     ON plan_log(plan_id, ts);
CREATE INDEX IF NOT EXISTS issue_by_project    ON issue(project_id, status);
CREATE INDEX IF NOT EXISTS issue_by_plan       ON issue(plan_id, status);
CREATE INDEX IF NOT EXISTS doc_by_project      ON doc(project_id);
CREATE INDEX IF NOT EXISTS doctag_by_tag       ON doc_tag(tag);
CREATE INDEX IF NOT EXISTS docedge_by_to       ON doc_edge(to_slug, rel);
CREATE INDEX IF NOT EXISTS revision_by_doc     ON doc_revision(slug, replaced_at);
CREATE INDEX IF NOT EXISTS event_recent        ON event(ts, id);
CREATE INDEX IF NOT EXISTS event_by_subject    ON event(subject_type, subject_id);


-- =====================================================================================
-- =====================================================================================
--  V I E W S   —   T H E   G U I L D ' S   R U L E S
-- =====================================================================================
-- =====================================================================================
-- Read the view instead of rewriting its logic.
--
-- INDEX OF VIEWS
--   blockers      v_unfinished_deps · v_plan_waits
--   define        v_goals_without_projects · v_projects_without_requirements ·
--                 v_requirements_without_plans · v_plans_without_capabilities ·
--                 v_projects_to_propose
--   approve       v_projects_proposed
--   execute       v_projects_ready · v_plans_ready · v_plans_blocked · v_plans_running ·
--                 v_plans_stuck
--   after work    v_projects_to_review · v_projects_to_document · v_goals_complete
--   progress      v_goal_progress · v_project_progress · v_requirement_progress
--   records       v_open_issues · v_issues_without_fix · v_issue_mismatch ·
--                 v_review_conflicts · v_plans_out_of_turn · v_coverage_due
--   the library   v_doc_current · v_doc_neighbors · v_doc_related · v_doc_tags
--   the feed      v_recent_activity · v_brief
--
-- Views that must ALWAYS be empty: v_issue_mismatch, v_review_conflicts,
-- v_plans_out_of_turn.


-- ------------------------------------------------------------------------------------
-- v_unfinished_deps — every dependency, at both levels, that is not done yet
-- ------------------------------------------------------------------------------------
DROP VIEW IF EXISTS v_unfinished_deps;
CREATE VIEW v_unfinished_deps AS
SELECT 'project' AS level, d.project_id AS id, d.depends_on AS depends_on, p.status AS dep_status
  FROM project_dependency d JOIN project p ON p.id = d.depends_on
 WHERE p.status <> 'done'
UNION ALL
SELECT 'plan', d.plan_id, d.depends_on, p.status
  FROM plan_dependency d JOIN plan p ON p.id = d.depends_on
 WHERE p.status <> 'done';


-- ------------------------------------------------------------------------------------
-- v_plan_waits — for each plan, the first reason it cannot run yet, if any
-- ------------------------------------------------------------------------------------
-- Checks the plan's own dependencies, then its project's. `wait` is NULL when nothing is
-- holding it. It does not look at approval: `v_plans_ready` does that.
DROP VIEW IF EXISTS v_plan_waits;
CREATE VIEW v_plan_waits AS
SELECT pl.id AS plan_id,
       CASE
         WHEN EXISTS (SELECT 1 FROM v_unfinished_deps u
                       WHERE u.level = 'plan' AND u.id = pl.id)
           THEN 'plan-deps:' || (SELECT group_concat(u.depends_on, ',') FROM v_unfinished_deps u
                                  WHERE u.level = 'plan' AND u.id = pl.id)
         WHEN EXISTS (SELECT 1 FROM v_unfinished_deps u
                       WHERE u.level = 'project' AND u.id = p.id)
           THEN 'project-deps:' || (SELECT group_concat(u.depends_on, ',') FROM v_unfinished_deps u
                                     WHERE u.level = 'project' AND u.id = p.id)
         ELSE NULL
       END AS wait
  FROM plan pl
  JOIN requirement r ON r.id = pl.requirement_id
  JOIN project p     ON p.id = r.project_id;


-- ------------------------------------------------------------------------------------
-- DEFINE — what the project manager and the strategist still owe
-- ------------------------------------------------------------------------------------

-- Open goals with no project yet. The project manager writes their projects.
DROP VIEW IF EXISTS v_goals_without_projects;
CREATE VIEW v_goals_without_projects AS
SELECT g.id, g.priority, g.title, g.success_criteria
  FROM goal g
 WHERE g.status <> 'done'
   AND NOT EXISTS (SELECT 1 FROM project p WHERE p.goal_id = g.id)
 ORDER BY g.priority, g.created_at, g.id;

-- Draft projects with no requirement. The project manager writes them, with the user.
DROP VIEW IF EXISTS v_projects_without_requirements;
CREATE VIEW v_projects_without_requirements AS
SELECT p.id, p.goal_id, p.priority, p.title
  FROM project p
 WHERE p.status = 'draft'
   AND NOT EXISTS (SELECT 1 FROM requirement r WHERE r.project_id = p.id)
 ORDER BY p.priority, p.created_at, p.id;

-- Requirements of a draft project with no plan. The strategist writes them.
DROP VIEW IF EXISTS v_requirements_without_plans;
CREATE VIEW v_requirements_without_plans AS
SELECT r.id, r.project_id, p.goal_id, r.priority, r.title
  FROM requirement r
  JOIN project p ON p.id = r.project_id
 WHERE p.status = 'draft'
   AND NOT EXISTS (SELECT 1 FROM plan pl WHERE pl.requirement_id = r.id)
 ORDER BY r.priority, r.created_at, r.id;

-- Plans of a draft project that name no capability, so nobody could be picked to run them.
DROP VIEW IF EXISTS v_plans_without_capabilities;
CREATE VIEW v_plans_without_capabilities AS
SELECT pl.id, pl.requirement_id, r.project_id, pl.title
  FROM plan pl
  JOIN requirement r ON r.id = pl.requirement_id
  JOIN project p     ON p.id = r.project_id
 WHERE p.status = 'draft'
   AND NOT EXISTS (SELECT 1 FROM plan_capability c WHERE c.plan_id = pl.id)
 ORDER BY pl.priority, pl.created_at, pl.id;

-- Draft projects that are fully written: at least one requirement, a plan under every
-- requirement and a capability on every plan. The orchestrator moves each to `proposed`.
DROP VIEW IF EXISTS v_projects_to_propose;
CREATE VIEW v_projects_to_propose AS
SELECT p.id, p.goal_id, p.priority,
       (SELECT COUNT(*) FROM requirement r WHERE r.project_id = p.id) AS requirements,
       (SELECT COUNT(*) FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
         WHERE r.project_id = p.id) AS plans,
       p.title
  FROM project p
 WHERE p.status = 'draft'
   AND EXISTS (SELECT 1 FROM requirement r WHERE r.project_id = p.id)
   AND NOT EXISTS (SELECT 1 FROM v_requirements_without_plans w WHERE w.project_id = p.id)
   AND NOT EXISTS (SELECT 1 FROM v_plans_without_capabilities w WHERE w.project_id = p.id)
 ORDER BY p.priority, p.created_at, p.id;


-- ------------------------------------------------------------------------------------
-- APPROVE — the one decision the user makes
-- ------------------------------------------------------------------------------------
-- Projects waiting for the user. `stop_issues` counts open requirement issues: above 0
-- means a builder stopped the run because a requirement was wrong, and the user must read
-- those issues before approving again.
DROP VIEW IF EXISTS v_projects_proposed;
CREATE VIEW v_projects_proposed AS
SELECT p.id, p.goal_id, p.priority,
       (SELECT COUNT(*) FROM requirement r WHERE r.project_id = p.id) AS requirements,
       (SELECT COUNT(*) FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
         WHERE r.project_id = p.id) AS plans,
       (SELECT COUNT(*) FROM issue i
         WHERE i.project_id = p.id AND i.source = 'requirement'
           AND i.status IN ('open', 'in-progress')) AS stop_issues,
       p.created_at, p.title
  FROM project p
 WHERE p.status = 'proposed'
 ORDER BY p.priority, p.created_at, p.id;


-- ------------------------------------------------------------------------------------
-- EXECUTE
-- ------------------------------------------------------------------------------------

-- Approved or running projects whose own dependencies are done: the ones to build now.
DROP VIEW IF EXISTS v_projects_ready;
CREATE VIEW v_projects_ready AS
SELECT p.id, p.goal_id, p.priority, p.status, COALESCE(p.shape, '-') AS shape,
       (SELECT COUNT(*) FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
         WHERE r.project_id = p.id AND pl.status = 'open')        AS plans_open,
       (SELECT COUNT(*) FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
         WHERE r.project_id = p.id AND pl.status = 'in-progress') AS plans_running,
       (SELECT COUNT(*) FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
         WHERE r.project_id = p.id AND pl.status = 'done')        AS plans_done,
       p.title
  FROM project p
 WHERE p.status IN ('approved', 'in-progress')
   AND NOT EXISTS (SELECT 1 FROM v_unfinished_deps u WHERE u.level = 'project' AND u.id = p.id)
 ORDER BY p.priority, p.created_at, p.id;

-- THE DISPATCH SET. Open plans of an approved or running project with nothing holding
-- them. `needs` lists the capabilities for the orchestrator's agent match. Whether several
-- of these may run at once is the orchestrator's file check against `files`.
DROP VIEW IF EXISTS v_plans_ready;
CREATE VIEW v_plans_ready AS
SELECT pl.id, pl.requirement_id, r.project_id, p.goal_id, pl.kind, pl.priority,
       COALESCE((SELECT group_concat(c.capability, '+')
                   FROM (SELECT capability FROM plan_capability
                          WHERE plan_id = pl.id ORDER BY capability) c), '-') AS needs,
       pl.files, pl.title
  FROM plan pl
  JOIN requirement r ON r.id = pl.requirement_id
  JOIN project p     ON p.id = r.project_id
  JOIN v_plan_waits w ON w.plan_id = pl.id
 WHERE p.status IN ('approved', 'in-progress')
   AND pl.status = 'open'
   AND w.wait IS NULL
 ORDER BY pl.priority, pl.created_at, pl.id;

-- Open plans of an approved or running project that are waiting, and on what.
DROP VIEW IF EXISTS v_plans_blocked;
CREATE VIEW v_plans_blocked AS
SELECT pl.id, pl.requirement_id, r.project_id, w.wait, pl.title
  FROM plan pl
  JOIN requirement r ON r.id = pl.requirement_id
  JOIN project p     ON p.id = r.project_id
  JOIN v_plan_waits w ON w.plan_id = pl.id
 WHERE p.status IN ('approved', 'in-progress')
   AND pl.status = 'open'
   AND w.wait IS NOT NULL
 ORDER BY pl.priority, pl.created_at, pl.id;

-- In-progress plans with no open execution issue: an agent should be on them.
-- `minutes` grows on every read. A large number usually means the agent died.
DROP VIEW IF EXISTS v_plans_running;
CREATE VIEW v_plans_running AS
SELECT pl.id, pl.requirement_id, COALESCE(pl.claimed_by, '-') AS claimed_by,
       COALESCE(pl.started_at, pl.updated_at) AS since,
       CAST((julianday('now') - julianday(COALESCE(pl.started_at, pl.updated_at)))
            * 1440 AS INTEGER) AS minutes,
       pl.title
  FROM plan pl
 WHERE pl.status = 'in-progress'
   AND NOT EXISTS (SELECT 1 FROM issue i
                    WHERE i.plan_id = pl.id AND i.source = 'execution'
                      AND i.status IN ('open', 'in-progress'))
 ORDER BY pl.priority, pl.created_at, pl.id;

-- In-progress plans that failed: an execution issue is still open against them.
DROP VIEW IF EXISTS v_plans_stuck;
CREATE VIEW v_plans_stuck AS
SELECT pl.id, pl.requirement_id, i.id AS issue_id, i.severity, i.status AS issue_status,
       i.title AS issue_title, pl.title
  FROM plan pl
  JOIN issue i ON i.plan_id = pl.id AND i.source = 'execution'
              AND i.status IN ('open', 'in-progress')
 WHERE pl.status = 'in-progress'
 ORDER BY pl.priority, pl.created_at, pl.id;


-- ------------------------------------------------------------------------------------
-- AFTER THE WORK — review, documentation, goal sign-off
-- ------------------------------------------------------------------------------------

-- Done projects nobody has reviewed. The review files issues and sets `reviewed_at` and
-- `reviewed_by`. `review_rounds` says whether this is the first review or the re-review.
DROP VIEW IF EXISTS v_projects_to_review;
CREATE VIEW v_projects_to_review AS
SELECT p.id, p.goal_id, p.priority, p.review_rounds, p.updated_at AS done_at, p.title
  FROM project p
 WHERE p.status = 'done' AND p.reviewed_at IS NULL
 ORDER BY p.priority, p.updated_at, p.id;

-- Reviewed projects nobody has documented. The librarian writes docs and the orchestrator
-- sets `documented_at`. `open_issues` rides along so the docs can name what is still wrong.
DROP VIEW IF EXISTS v_projects_to_document;
CREATE VIEW v_projects_to_document AS
SELECT p.id, p.goal_id, p.priority, p.reviewed_at,
       (SELECT COUNT(*) FROM issue i
         WHERE i.project_id = p.id AND i.status IN ('open', 'in-progress')) AS open_issues,
       p.title
  FROM project p
 WHERE p.status = 'done' AND p.reviewed_at IS NOT NULL AND p.documented_at IS NULL
 ORDER BY p.priority, p.reviewed_at, p.id;

-- Open goals whose projects are all done and documented. A person checks the goal's
-- `success_criteria` and either closes it or asks for more projects.
DROP VIEW IF EXISTS v_goals_complete;
CREATE VIEW v_goals_complete AS
SELECT g.id, g.priority, g.success_criteria, g.title
  FROM goal g
 WHERE g.status <> 'done'
   AND EXISTS (SELECT 1 FROM project p WHERE p.goal_id = g.id)
   AND NOT EXISTS (SELECT 1 FROM project p
                    WHERE p.goal_id = g.id
                      AND (p.status <> 'done' OR p.documented_at IS NULL))
 ORDER BY g.priority, g.created_at, g.id;


-- ------------------------------------------------------------------------------------
-- PROGRESS
-- ------------------------------------------------------------------------------------
DROP VIEW IF EXISTS v_requirement_progress;
CREATE VIEW v_requirement_progress AS
SELECT r.id, r.project_id, r.status, r.priority,
       COUNT(pl.id) AS plans_total,
       COALESCE(SUM(CASE WHEN pl.status = 'done' THEN 1 ELSE 0 END), 0) AS plans_done,
       r.title
  FROM requirement r
  LEFT JOIN plan pl ON pl.requirement_id = r.id
 GROUP BY r.id, r.project_id, r.status, r.priority, r.title
 ORDER BY CASE r.status WHEN 'in-progress' THEN 1 WHEN 'open' THEN 2 ELSE 3 END,
          r.priority, r.created_at, r.id;

DROP VIEW IF EXISTS v_project_progress;
CREATE VIEW v_project_progress AS
SELECT p.id, p.goal_id, p.status, p.priority, COALESCE(p.shape, '-') AS shape,
       (SELECT COUNT(*) FROM requirement r WHERE r.project_id = p.id) AS requirements_total,
       (SELECT COUNT(*) FROM requirement r
         WHERE r.project_id = p.id AND r.status = 'done')            AS requirements_done,
       (SELECT COUNT(*) FROM issue i
         WHERE i.project_id = p.id AND i.status IN ('open', 'in-progress')) AS open_issues,
       CASE WHEN p.documented_at IS NOT NULL THEN 'documented'
            WHEN p.reviewed_at   IS NOT NULL THEN 'reviewed'
            ELSE '-' END                                              AS after_done,
       p.title
  FROM project p
 ORDER BY CASE p.status WHEN 'in-progress' THEN 1 WHEN 'approved' THEN 2
                        WHEN 'proposed' THEN 3 WHEN 'draft' THEN 4 ELSE 5 END,
          p.priority, p.created_at, p.id;

DROP VIEW IF EXISTS v_goal_progress;
CREATE VIEW v_goal_progress AS
SELECT g.id, g.status, g.priority,
       (SELECT COUNT(*) FROM project p WHERE p.goal_id = g.id)                      AS projects_total,
       (SELECT COUNT(*) FROM project p WHERE p.goal_id = g.id AND p.status = 'done') AS projects_done,
       g.success_criteria, g.title
  FROM goal g
 ORDER BY CASE g.status WHEN 'in-progress' THEN 1 WHEN 'open' THEN 2 ELSE 3 END,
          g.priority, g.created_at, g.id;


-- ------------------------------------------------------------------------------------
-- RECORDS
-- ------------------------------------------------------------------------------------
DROP VIEW IF EXISTS v_open_issues;
CREATE VIEW v_open_issues AS
SELECT i.id, i.project_id, i.requirement_id, i.plan_id, i.source, i.severity,
       CASE i.severity WHEN 'critical' THEN 1 WHEN 'major' THEN 2
                       WHEN 'minor' THEN 3 ELSE 4 END AS severity_rank,
       i.status, i.found_by, i.fix_plan_id, i.file, i.line, i.created_at, i.title
  FROM issue i
 WHERE i.status IN ('open', 'in-progress')
 ORDER BY severity_rank, i.created_at, i.id;

-- Open issues that need a fix plan. A requirement issue is not one: the user answers it
-- by approving the project again.
DROP VIEW IF EXISTS v_issues_without_fix;
CREATE VIEW v_issues_without_fix AS
SELECT i.id, i.project_id, i.requirement_id, i.source, i.severity, i.title
  FROM issue i
 WHERE i.status = 'open' AND i.fix_plan_id IS NULL AND i.source <> 'requirement'
 ORDER BY CASE i.severity WHEN 'critical' THEN 1 WHEN 'major' THEN 2
                          WHEN 'minor' THEN 3 ELSE 4 END, i.created_at, i.id;

-- Issues whose requirement or plan is not under the issue's project. Must be empty.
DROP VIEW IF EXISTS v_issue_mismatch;
CREATE VIEW v_issue_mismatch AS
SELECT i.id, i.project_id,
       r.project_id  AS requirement_project,
       pr.project_id AS plan_project
  FROM issue i
  LEFT JOIN requirement r   ON r.id = i.requirement_id
  LEFT JOIN plan pl         ON pl.id = i.plan_id
  LEFT JOIN requirement pr  ON pr.id = pl.requirement_id
 WHERE (i.requirement_id IS NOT NULL AND r.project_id  <> i.project_id)
    OR (i.plan_id        IS NOT NULL AND pr.project_id <> i.project_id);

-- Projects reviewed by an agent that built a plan in them. Must be empty. The trigger
-- `trg_project_reviewer_independent` refuses to write one.
DROP VIEW IF EXISTS v_review_conflicts;
CREATE VIEW v_review_conflicts AS
SELECT p.id AS project_id, p.reviewed_by, pl.id AS plan_id
  FROM project p
  JOIN requirement r ON r.project_id = p.id
  JOIN plan pl       ON pl.requirement_id = r.id
 WHERE p.reviewed_by IS NOT NULL AND pl.claimed_by = p.reviewed_by;

-- Plans that moved while their project could not be building: any plan past `open` in a
-- draft project, or running in a proposed one. Must be empty. A requirement stop resets
-- running plans to `open` before it moves the project back to `proposed`.
DROP VIEW IF EXISTS v_plans_out_of_turn;
CREATE VIEW v_plans_out_of_turn AS
SELECT pl.id AS plan_id, r.project_id, p.status AS project_status, pl.status AS plan_status
  FROM plan pl
  JOIN requirement r ON r.id = pl.requirement_id
  JOIN project p     ON p.id = r.project_id
 WHERE (p.status = 'draft'    AND pl.status <> 'open')
    OR (p.status = 'proposed' AND pl.status = 'in-progress');

-- Quality areas past their interval: high 14 days, medium 30, low 90.
DROP VIEW IF EXISTS v_coverage_due;
CREATE VIEW v_coverage_due AS
SELECT c.id, c.risk, c.spec_path, c.last_inspected_at,
       CASE c.risk WHEN 'high' THEN 14 WHEN 'low' THEN 90 ELSE 30 END AS interval_days,
       CASE WHEN COALESCE(c.last_inspected_at, '') = '' THEN NULL
            ELSE CAST(julianday('now') - julianday(c.last_inspected_at) AS INTEGER)
       END AS days_since,
       c.area, c.notes
  FROM coverage c
 WHERE COALESCE(c.last_inspected_at, '') = ''
    OR (julianday('now') - julianday(c.last_inspected_at))
       >= CASE c.risk WHEN 'high' THEN 14 WHEN 'low' THEN 90 ELSE 30 END
 ORDER BY CASE c.risk WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, c.id;


-- ------------------------------------------------------------------------------------
-- THE LIBRARY
-- ------------------------------------------------------------------------------------

-- Live docs. A doc is hidden when it is superseded or rejected, or when a CURRENT doc
-- claims to supersede it. A draft or rejected doc claiming to replace it does not count.
DROP VIEW IF EXISTS v_doc_current;
CREATE VIEW v_doc_current AS
SELECT d.slug, d.project_id, d.kind, d.status, d.author, d.created_at, d.updated_at,
       COALESCE((SELECT group_concat(t.tag, ' ')
                   FROM (SELECT tag FROM doc_tag WHERE slug = d.slug ORDER BY tag) t), '') AS tags,
       (SELECT COUNT(*) FROM doc_edge e WHERE e.from_slug = d.slug OR e.to_slug = d.slug) AS edges,
       d.title
  FROM doc d
 WHERE d.status IN ('draft', 'current')
   AND NOT EXISTS (SELECT 1 FROM doc_edge e
                     JOIN doc n ON n.slug = e.from_slug
                    WHERE e.rel = 'supersedes' AND e.to_slug = d.slug
                      AND n.status = 'current')
 ORDER BY d.kind, d.slug;

-- One hop in both directions:  SELECT * FROM v_doc_neighbors WHERE slug = 'x'
DROP VIEW IF EXISTS v_doc_neighbors;
CREATE VIEW v_doc_neighbors AS
SELECT e.from_slug AS slug, 'out' AS direction, e.rel, e.to_slug AS other_slug,
       o.title AS other_title, o.status AS other_status, e.note
  FROM doc_edge e JOIN doc o ON o.slug = e.to_slug
UNION ALL
SELECT e.to_slug, 'in', e.rel, e.from_slug, o.title, o.status, e.note
  FROM doc_edge e JOIN doc o ON o.slug = e.from_slug;

-- Docs that share tags, strongest first. Use it to find what a new doc should link to.
--   SELECT * FROM v_doc_related WHERE slug = 'x'
DROP VIEW IF EXISTS v_doc_related;
CREATE VIEW v_doc_related AS
SELECT a.slug AS slug, b.slug AS other_slug, COUNT(*) AS shared_tags,
       group_concat(a.tag, ' ') AS tags
  FROM doc_tag a
  JOIN doc_tag b ON b.tag = a.tag AND b.slug <> a.slug
 GROUP BY a.slug, b.slug
 ORDER BY a.slug, shared_tags DESC, b.slug;

-- Every tag and how many live docs carry it. The vocabulary, so a writer reuses words.
DROP VIEW IF EXISTS v_doc_tags;
CREATE VIEW v_doc_tags AS
SELECT t.tag, COUNT(*) AS docs
  FROM doc_tag t JOIN doc d ON d.slug = t.slug
 WHERE d.status IN ('draft', 'current')
 GROUP BY t.tag
 ORDER BY docs DESC, t.tag;



-- ------------------------------------------------------------------------------------
-- THE FEED AND THE BRIEF
-- ------------------------------------------------------------------------------------
DROP VIEW IF EXISTS v_recent_activity;
CREATE VIEW v_recent_activity AS
SELECT e.id, e.ts, e.actor, e.verb, e.subject_type, e.subject_id,
       COALESCE(
         (SELECT s.title FROM goal        s WHERE e.subject_type = 'goal'        AND s.id   = e.subject_id),
         (SELECT s.title FROM project     s WHERE e.subject_type = 'project'     AND s.id   = e.subject_id),
         (SELECT s.title FROM requirement s WHERE e.subject_type = 'requirement' AND s.id   = e.subject_id),
         (SELECT s.title FROM plan        s WHERE e.subject_type = 'plan'        AND s.id   = e.subject_id),
         (SELECT s.title FROM issue       s WHERE e.subject_type = 'issue'       AND s.id   = e.subject_id),
         (SELECT s.title FROM doc         s WHERE e.subject_type = 'doc'         AND s.slug = e.subject_id),
         (SELECT s.area  FROM coverage    s WHERE e.subject_type = 'coverage'    AND s.id   = e.subject_id),
         (SELECT s.scope FROM inspection  s WHERE e.subject_type = 'inspection'  AND s.id   = e.subject_id),
         '') AS subject_title,
       CASE WHEN json_valid(e.payload)
             AND COALESCE(CAST(json_extract(e.payload, '$.to') AS TEXT), '') <> ''
            THEN COALESCE(CAST(json_extract(e.payload, '$.from') AS TEXT), '?')
                 || ' -> ' || CAST(json_extract(e.payload, '$.to') AS TEXT)
            ELSE '' END AS phrase,
       e.payload
  FROM event e
 ORDER BY e.ts DESC, e.id DESC;


--   SELECT fact, value FROM v_brief
DROP VIEW IF EXISTS v_brief;
CREATE VIEW v_brief AS
SELECT  1 AS ord, 'generated_at' AS fact, strftime('%Y-%m-%dT%H:%M:%SZ', 'now') AS value
UNION ALL SELECT  2, 'actor',        COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator')
UNION ALL SELECT  3, 'last_checkin', COALESCE((SELECT value FROM guild_state WHERE key = 'last-checkin'), 'null')
UNION ALL SELECT  4, 'goals_open',                CAST((SELECT COUNT(*) FROM goal WHERE status <> 'done') AS TEXT)
UNION ALL SELECT  5, 'goals_without_projects',    CAST((SELECT COUNT(*) FROM v_goals_without_projects) AS TEXT)
UNION ALL SELECT  6, 'goals_complete',            CAST((SELECT COUNT(*) FROM v_goals_complete) AS TEXT)
UNION ALL SELECT  7, 'projects_open',             CAST((SELECT COUNT(*) FROM project WHERE status <> 'done') AS TEXT)
UNION ALL SELECT  8, 'projects_draft',            CAST((SELECT COUNT(*) FROM project WHERE status = 'draft') AS TEXT)
UNION ALL SELECT  9, 'projects_to_propose',       CAST((SELECT COUNT(*) FROM v_projects_to_propose) AS TEXT)
UNION ALL SELECT 10, 'projects_proposed',         CAST((SELECT COUNT(*) FROM v_projects_proposed) AS TEXT)
UNION ALL SELECT 11, 'projects_stopped',          CAST((SELECT COUNT(*) FROM v_projects_proposed WHERE stop_issues > 0) AS TEXT)
UNION ALL SELECT 12, 'projects_ready',            CAST((SELECT COUNT(*) FROM v_projects_ready) AS TEXT)
UNION ALL SELECT 13, 'projects_to_review',        CAST((SELECT COUNT(*) FROM v_projects_to_review) AS TEXT)
UNION ALL SELECT 14, 'projects_to_document',      CAST((SELECT COUNT(*) FROM v_projects_to_document) AS TEXT)
UNION ALL SELECT 15, 'requirements_open',         CAST((SELECT COUNT(*) FROM requirement WHERE status <> 'done') AS TEXT)
UNION ALL SELECT 16, 'requirements_without_plans', CAST((SELECT COUNT(*) FROM v_requirements_without_plans) AS TEXT)
UNION ALL SELECT 17, 'plans_ready',               CAST((SELECT COUNT(*) FROM v_plans_ready) AS TEXT)
UNION ALL SELECT 18, 'plans_blocked',             CAST((SELECT COUNT(*) FROM v_plans_blocked) AS TEXT)
UNION ALL SELECT 19, 'plans_running',             CAST((SELECT COUNT(*) FROM v_plans_running) AS TEXT)
UNION ALL SELECT 20, 'plans_stuck',               CAST((SELECT COUNT(*) FROM v_plans_stuck) AS TEXT)
UNION ALL SELECT 21, 'plans_done',                CAST((SELECT COUNT(*) FROM plan WHERE status = 'done') AS TEXT)
UNION ALL SELECT 22, 'issues_open',               CAST((SELECT COUNT(*) FROM v_open_issues) AS TEXT)
UNION ALL SELECT 23, 'issues_critical',           CAST((SELECT COUNT(*) FROM v_open_issues WHERE severity = 'critical') AS TEXT)
UNION ALL SELECT 24, 'issues_without_fix',        CAST((SELECT COUNT(*) FROM v_issues_without_fix) AS TEXT)
UNION ALL SELECT 25, 'coverage_due',              CAST((SELECT COUNT(*) FROM v_coverage_due) AS TEXT)
UNION ALL SELECT 26, 'docs_current',              CAST((SELECT COUNT(*) FROM v_doc_current) AS TEXT)
UNION ALL SELECT 27, 'events_since_checkin',
  CAST((SELECT COUNT(*) FROM event
         WHERE ts >= COALESCE(NULLIF((SELECT value FROM guild_state WHERE key = 'last-checkin'), 'null'), '')) AS TEXT)
 ORDER BY ord;


-- ------------------------------------------------------------------------------------
-- VERSION 10 VIEWS — dropped so a stray old view cannot answer with old rules
-- ------------------------------------------------------------------------------------
DROP VIEW IF EXISTS v_plans_pending_approval;



-- =====================================================================================
-- =====================================================================================
--  T R I G G E R S   —   T H E   R E C O R D   A N D   T H E   R O L L - U P
-- =====================================================================================
-- =====================================================================================
-- Four jobs:
--   1. every meaningful change writes an `event` row
--   2. `updated_at` is stamped when a row changes and the writer did not set it
--   3. plan status ROLLS UP to requirement, project and goal (see the header)
--   4. two rules are refused outright: a plan starting in a project that is not approved,
--      and a reviewer reviewing a project it built
--
-- The touch triggers cannot recurse: their own UPDATE changes `updated_at`, so the
-- `WHEN new.updated_at IS old.updated_at` guard is false on re-entry. The roll-up
-- triggers only ever move a parent forward and only when it is not already there, so a
-- chain of them ends after one pass up the hierarchy. tursodb fires the most recently
-- created trigger first, so each roll-up trigger is declared BEFORE its table's `moved`
-- trigger. That keeps the feed in cause-then-effect order.
--
-- The actor is `guild_state.actor` unless the row names its own author.


-- ---- goal ---------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_goal_created;
CREATE TRIGGER trg_goal_created AFTER INSERT ON goal
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'created', 'goal', new.id, json_object('priority', new.priority));
END;

DROP TRIGGER IF EXISTS trg_goal_moved;
CREATE TRIGGER trg_goal_moved AFTER UPDATE OF status ON goal
WHEN old.status IS NOT new.status
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'moved', 'goal', new.id, json_object('from', old.status, 'to', new.status));
END;

DROP TRIGGER IF EXISTS trg_goal_touch;
CREATE TRIGGER trg_goal_touch AFTER UPDATE ON goal
WHEN new.updated_at IS old.updated_at
BEGIN
  UPDATE goal SET updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = new.id;
END;


-- ---- project ------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_project_created;
CREATE TRIGGER trg_project_created AFTER INSERT ON project
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'created', 'project', new.id, json_object('goal_id', new.goal_id));
END;

-- A reviewer never reviews what it built. Refused, not just reported.
DROP TRIGGER IF EXISTS trg_project_reviewer_independent;
CREATE TRIGGER trg_project_reviewer_independent BEFORE UPDATE OF reviewed_by ON project
WHEN new.reviewed_by IS NOT NULL
 AND EXISTS (SELECT 1 FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
              WHERE r.project_id = new.id AND pl.claimed_by = new.reviewed_by)
BEGIN
  SELECT RAISE(ABORT, 'the reviewer built a plan in this project');
END;

-- roll-up: a project starting starts its goal
DROP TRIGGER IF EXISTS trg_project_starts_goal;
CREATE TRIGGER trg_project_starts_goal AFTER UPDATE OF status ON project
WHEN new.status = 'in-progress'
BEGIN
  UPDATE goal SET status = 'in-progress' WHERE id = new.goal_id AND status = 'open';
END;

-- A run stopped because a requirement was wrong: approved or running, back to proposed.
DROP TRIGGER IF EXISTS trg_project_stopped;
CREATE TRIGGER trg_project_stopped AFTER UPDATE OF status ON project
WHEN new.status = 'proposed' AND old.status IN ('approved', 'in-progress')
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'stopped', 'project', new.id,
          json_object('from', old.status,
                      'stop_issues', (SELECT COUNT(*) FROM issue
                                       WHERE project_id = new.id AND source = 'requirement'
                                         AND status IN ('open', 'in-progress'))));
END;

DROP TRIGGER IF EXISTS trg_project_moved;
CREATE TRIGGER trg_project_moved AFTER UPDATE OF status ON project
WHEN old.status IS NOT new.status
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'moved', 'project', new.id,
          json_object('from', old.status, 'to', new.status, 'goal_id', new.goal_id));
END;

-- Approval is the project event a person (or, in a shift, the orchestrator) is behind.
-- The approver is the actor.
DROP TRIGGER IF EXISTS trg_project_approved;
CREATE TRIGGER trg_project_approved AFTER UPDATE OF approved_at ON project
WHEN new.approved_at IS NOT NULL AND new.approved_at IS NOT old.approved_at
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE(NULLIF(new.approved_by, ''),
                   (SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'approved', 'project', new.id,
          json_object('requirements', (SELECT COUNT(*) FROM requirement WHERE project_id = new.id),
                      'plans', (SELECT COUNT(*) FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
                                 WHERE r.project_id = new.id)));
END;

DROP TRIGGER IF EXISTS trg_project_reviewed;
CREATE TRIGGER trg_project_reviewed AFTER UPDATE OF reviewed_at ON project
WHEN old.reviewed_at IS NULL AND new.reviewed_at IS NOT NULL
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'reviewed', 'project', new.id,
          json_object('reviewer', new.reviewed_by,
                      'issues_open', (SELECT COUNT(*) FROM issue
                                       WHERE project_id = new.id
                                         AND status IN ('open', 'in-progress'))));
END;

DROP TRIGGER IF EXISTS trg_project_documented;
CREATE TRIGGER trg_project_documented AFTER UPDATE OF documented_at ON project
WHEN old.documented_at IS NULL AND new.documented_at IS NOT NULL
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'documented', 'project', new.id,
          json_object('docs', (SELECT COUNT(*) FROM doc WHERE project_id = new.id)));
END;

DROP TRIGGER IF EXISTS trg_project_touch;
CREATE TRIGGER trg_project_touch AFTER UPDATE ON project
WHEN new.updated_at IS old.updated_at
BEGIN
  UPDATE project SET updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = new.id;
END;


-- ---- requirement --------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_requirement_created;
CREATE TRIGGER trg_requirement_created AFTER INSERT ON requirement
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'created', 'requirement', new.id, json_object('project_id', new.project_id));
END;

-- roll-up: a requirement starting starts its approved project
DROP TRIGGER IF EXISTS trg_requirement_starts_project;
CREATE TRIGGER trg_requirement_starts_project AFTER UPDATE OF status ON requirement
WHEN new.status = 'in-progress'
BEGIN
  UPDATE project SET status = 'in-progress' WHERE id = new.project_id AND status = 'approved';
END;

-- roll-up: the last requirement of a project finishing finishes the project
DROP TRIGGER IF EXISTS trg_requirement_finishes_project;
CREATE TRIGGER trg_requirement_finishes_project AFTER UPDATE OF status ON requirement
WHEN new.status = 'done'
BEGIN
  UPDATE project SET status = 'done'
   WHERE id = new.project_id AND status IN ('approved', 'in-progress')
     AND NOT EXISTS (SELECT 1 FROM requirement r
                      WHERE r.project_id = new.project_id AND r.status <> 'done');
END;

DROP TRIGGER IF EXISTS trg_requirement_moved;
CREATE TRIGGER trg_requirement_moved AFTER UPDATE OF status ON requirement
WHEN old.status IS NOT new.status
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'moved', 'requirement', new.id,
          json_object('from', old.status, 'to', new.status, 'project_id', new.project_id));
END;

DROP TRIGGER IF EXISTS trg_requirement_touch;
CREATE TRIGGER trg_requirement_touch AFTER UPDATE ON requirement
WHEN new.updated_at IS old.updated_at
BEGIN
  UPDATE requirement SET updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = new.id;
END;


-- ---- plan ---------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_plan_created;
CREATE TRIGGER trg_plan_created AFTER INSERT ON plan
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'created', 'plan', new.id,
          json_object('requirement_id', new.requirement_id, 'kind', new.kind));
END;

-- A plan cannot start before its project is approved. Refused, not just reported.
DROP TRIGGER IF EXISTS trg_plan_needs_approved_project;
CREATE TRIGGER trg_plan_needs_approved_project BEFORE UPDATE OF status ON plan
WHEN old.status = 'open' AND new.status <> 'open'
 AND NOT EXISTS (SELECT 1 FROM requirement r JOIN project p ON p.id = r.project_id
                  WHERE r.id = new.requirement_id
                    AND p.status IN ('approved', 'in-progress'))
BEGIN
  SELECT RAISE(ABORT, 'the project of this plan is not approved');
END;

-- roll-up: a plan starting starts its requirement
DROP TRIGGER IF EXISTS trg_plan_starts_requirement;
CREATE TRIGGER trg_plan_starts_requirement AFTER UPDATE OF status ON plan
WHEN new.status = 'in-progress'
BEGIN
  UPDATE requirement SET status = 'in-progress'
   WHERE id = new.requirement_id AND status = 'open';
END;

-- roll-up: the last plan of a requirement finishing finishes the requirement
DROP TRIGGER IF EXISTS trg_plan_finishes_requirement;
CREATE TRIGGER trg_plan_finishes_requirement AFTER UPDATE OF status ON plan
WHEN new.status = 'done'
BEGIN
  UPDATE requirement SET status = 'done'
   WHERE id = new.requirement_id AND status <> 'done'
     AND NOT EXISTS (SELECT 1 FROM plan p
                      WHERE p.requirement_id = new.requirement_id AND p.status <> 'done');
END;

DROP TRIGGER IF EXISTS trg_plan_moved;
CREATE TRIGGER trg_plan_moved AFTER UPDATE OF status ON plan
WHEN old.status IS NOT new.status
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'moved', 'plan', new.id,
          json_object('from', old.status, 'to', new.status,
                      'agent', new.claimed_by,
                      'requirement_id', new.requirement_id));
END;

DROP TRIGGER IF EXISTS trg_plan_claimed;
CREATE TRIGGER trg_plan_claimed AFTER UPDATE OF claimed_by ON plan
WHEN old.claimed_by IS NOT new.claimed_by AND new.claimed_by IS NOT NULL
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'claimed', 'plan', new.id, json_object('agent', new.claimed_by));
END;

DROP TRIGGER IF EXISTS trg_plan_touch;
CREATE TRIGGER trg_plan_touch AFTER UPDATE ON plan
WHEN new.updated_at IS old.updated_at
BEGIN
  UPDATE plan SET updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = new.id;
END;


-- ---- plan_log -----------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_planlog_created;
CREATE TRIGGER trg_planlog_created AFTER INSERT ON plan_log
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (new.ts, new.agent, 'logged', 'plan', new.plan_id, json_object('entry', new.entry));
END;

-- ---- issue --------------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_issue_created;
CREATE TRIGGER trg_issue_created AFTER INSERT ON issue
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), new.found_by,
          'reported', 'issue', new.id,
          json_object('project_id', new.project_id, 'plan_id', new.plan_id,
                      'source', new.source, 'severity', new.severity));
END;

DROP TRIGGER IF EXISTS trg_issue_moved;
CREATE TRIGGER trg_issue_moved AFTER UPDATE OF status ON issue
WHEN old.status IS NOT new.status
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'moved', 'issue', new.id,
          json_object('from', old.status, 'to', new.status,
                      'fix_plan_id', new.fix_plan_id, 'fix_ref', new.fix_ref));
END;

DROP TRIGGER IF EXISTS trg_issue_touch;
CREATE TRIGGER trg_issue_touch AFTER UPDATE ON issue
WHEN new.updated_at IS old.updated_at
BEGIN
  UPDATE issue SET updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = new.id;
END;

-- ---- coverage and inspection --------------------------------------------------------
DROP TRIGGER IF EXISTS trg_coverage_inspected;
CREATE TRIGGER trg_coverage_inspected AFTER UPDATE OF last_inspected_at ON coverage
WHEN old.last_inspected_at IS NOT new.last_inspected_at
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'inspected', 'coverage', new.id,
          json_object('from', old.last_inspected_at, 'to', new.last_inspected_at));
END;

DROP TRIGGER IF EXISTS trg_inspection_moved;
CREATE TRIGGER trg_inspection_moved AFTER UPDATE OF status ON inspection
WHEN old.status IS NOT new.status
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'moved', 'inspection', new.id, json_object('from', old.status, 'to', new.status));
END;


-- ---- the library --------------------------------------------------------------------
DROP TRIGGER IF EXISTS trg_doc_created;
CREATE TRIGGER trg_doc_created AFTER INSERT ON doc
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE(NULLIF(new.author, ''),
                   (SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'documented', 'doc', new.slug,
          json_object('kind', new.kind, 'project_id', new.project_id));
END;

DROP TRIGGER IF EXISTS trg_doc_moved;
CREATE TRIGGER trg_doc_moved AFTER UPDATE OF status ON doc
WHEN old.status IS NOT new.status
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'moved', 'doc', new.slug, json_object('from', old.status, 'to', new.status));
END;

-- Stores the OLD body. The live text is in `doc`.
DROP TRIGGER IF EXISTS trg_doc_revised;
CREATE TRIGGER trg_doc_revised AFTER UPDATE OF body ON doc
WHEN old.body IS NOT new.body
BEGIN
  INSERT INTO doc_revision (slug, title, body, status, replaced_at)
  VALUES (old.slug, old.title, old.body, old.status, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'));
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE(NULLIF(new.author, ''),
                   (SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'documented', 'doc', new.slug, json_object('revised', 1));
END;

DROP TRIGGER IF EXISTS trg_doc_touch;
CREATE TRIGGER trg_doc_touch AFTER UPDATE ON doc
WHEN new.updated_at IS old.updated_at
BEGIN
  UPDATE doc SET updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE slug = new.slug;
END;

DROP TRIGGER IF EXISTS trg_doc_tagged;
CREATE TRIGGER trg_doc_tagged AFTER INSERT ON doc_tag
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'tagged', 'doc', new.slug, json_object('tag', new.tag));
END;

DROP TRIGGER IF EXISTS trg_docedge_linked;
CREATE TRIGGER trg_docedge_linked AFTER INSERT ON doc_edge
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), new.created_by,
          'linked', 'doc', new.from_slug,
          json_object('rel', new.rel, 'to_slug', new.to_slug));
END;

DROP TRIGGER IF EXISTS trg_docedge_unlinked;
CREATE TRIGGER trg_docedge_unlinked AFTER DELETE ON doc_edge
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'unlinked', 'doc', old.from_slug,
          json_object('rel', old.rel, 'to_slug', old.to_slug));
END;


-- ---- version 10 triggers ------------------------------------------------------------
-- Dropped so an old trigger cannot fire against a column this version no longer has.
DROP TRIGGER IF EXISTS trg_plan_decided;


-- =====================================================================================
-- END. Re-apply this file any time. It is idempotent.
-- =====================================================================================
