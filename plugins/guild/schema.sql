-- =====================================================================================
-- guild — THE SCHEMA IS THE TOOL                                   (schema version 14)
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
-- VERSION 14 CHANGES VERSION 13 IN ONE WAY. A cancel closes the `open` and `in-progress` issues of
-- the cancelled work, as `wontfix`, and every move of an issue to `wontfix` writes a `closed`
-- event (see CANCELLED WORK and THE EVENT below). Version 14 adds no table and no column. A
-- version 13 board must be upgraded first with
--   bash "<plugin>/skills/check-in/scripts/upgrade-13-to-14.sh"
-- which check-in offers (see docs/migration-v11-5.md). It also closes the issues that are already
-- open on cancelled work. NEVER APPLY THIS FILE TO A VERSION 13 BOARD BEFORE THAT: the triggers
-- would be replaced, but the issues open on cancelled work would stay open, and the version would
-- stay at 13. The frozen version 13 schema is skills/check-in/scripts/schema-v13.sql (the 12-to-13
-- upgrade applies it), and the frozen version 12 schema is schema-v12.sql.
-- The local board still has no project status for human review: that status is Kumiai only.
--
-- VERSION 13 CHANGED VERSION 12 IN TWO WAYS. Goal, project, requirement and plan can be
-- `cancelled`, with a reason, a cascade and rules to reopen. A goal has a switch,
-- `auto_close`, and the board closes a goal by itself when its work is finished. A version 12
-- board must be upgraded first with
--   bash "<plugin>/skills/check-in/scripts/upgrade-12-to-13.sh"
-- which check-in offers (see docs/migration-v11-3.md) and then upgrade-13-to-14.sh. NEVER APPLY
-- THIS FILE TO A VERSION 12 BOARD BEFORE THAT: tursodb does not stop on an error, and the old
-- tables would keep their old CHECK lists, so `cancelled` would be refused and half of the rules
-- would be missing. Read `SELECT version FROM schema_version` first.
-- A board at version 11 is upgraded by hand with the 11-to-12 script (docs/migration-v11-2.md)
-- and then by check-in. A board below 11 is a fresh start (docs/migration-v11.md): archive it
-- and create a new one from this file.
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
--   issue        a problem found by a review, a failed plan or the user, or a
--                requirement that turned out wrong. Always tied to a project.
--   doc          what was built and why, written after a project's review.
--
-- ------------------------------------------------------------------------------------
-- STATUS
--
--   goal, requirement, plan:   open -> in-progress -> done, or cancelled
--
--   project:  draft        requirements or plans are still being written
--             proposed     written, waiting for the user to approve it
--             approved     the user said yes. It may be built.
--             in-progress  a plan of it has started
--             done         every requirement is done or cancelled, and one is done
--             cancelled    dropped on purpose (see CANCELLED WORK below)
--
-- Approval is a project status, plus `approved_by` and `approved_at`. A plan has no
-- approval of its own: approving the project approves everything under it.
--
-- WORDS THE RULES USE. A row is LIVE when its status is not `done` and not `cancelled`.
-- Every guard below is written with those two terminal words (NOT IN ('done','cancelled'))
-- and never with a list of live words, so a new live status is one edit in the CHECK.
--
-- ADDING A STATUS. Search this file for "STATUS LIST": every place that spells out project
-- statuses carries that marker, and nothing else needs an edit. They are:
--   1. the `status` CHECK of `project`, and its approval CHECK
--   2. the views v_projects_ready, v_plans_ready and v_plans_blocked (they name the statuses
--      that may build), v_plans_out_of_turn (the ones that may not) and v_project_progress
--      (its sort order)
--   3. the triggers trg_plan_needs_approved_project (may build), trg_requirement_starts_project
--      (may start), trg_requirement_finishes_project (may finish), trg_project_stopped (may be
--      stopped) and trg_goal_reopened (running or done)
-- The goal, requirement and plan CHECKs carry the same marker. The prose list of statuses is
-- skills/warehouse/references/schema.md (section Statuses).
--
-- A REQUIREMENT STOP. When a builder finds that a requirement itself is wrong, it files an
-- issue with `source = 'requirement'`, the orchestrator stops the run and moves the project
-- back to `proposed`. `v_projects_proposed` shows it with the open stop issue. Plans that
-- are done stay done.
--
-- Status ROLLS UP by trigger, so nobody has to remember to do it:
--   * a plan going `in-progress` moves its requirement, then its approved project and its
--     goal, to `in-progress` when they are still waiting
--   * the last plan of a requirement going `done` or `cancelled` moves the requirement to
--     `done` (at least one plan done, every plan done or cancelled)
--   * the last requirement of a project going `done` or `cancelled` moves the project to
--     `done` by the same rule
--   * a project going `done` or `cancelled`, or getting `documented_at`, closes its goal
--     when the goal is complete (see A GOAL CLOSES ITSELF below)
-- A roll-up never cancels a row and never moves a cancelled one. Children that are all
-- cancelled finish nothing.
--
-- CANCELLED WORK. A goal, project, requirement or plan that will not be built is cancelled,
-- not deleted and not renamed. Its history stays.
--   * HOW. Write the reason first, then move the status:
--       INSERT OR REPLACE INTO guild_state (key, value)
--       VALUES ('cancel', json_object('key', '<ROW-ID>', 'reason', CAST(x'<hex>' AS TEXT)))
--       UPDATE <table> SET status = 'cancelled' WHERE id = '<ROW-ID>'
--     A reason is 1 to 500 characters after trimming (the whitespace JavaScript `trim()`
--     removes, the no-break space and the other Unicode spaces too) and holds no NUL character. A
--     missing, blank, long or NUL reason, or a key for another row, refuses the cancel.
--     The board deletes the `cancel` row when the cancel happens. A cancel that changes no
--     row (a done or cancelled row, a refused reason) leaves it behind, so the caller deletes
--     it in the same script: DELETE FROM guild_state WHERE key = 'cancel';
--     Always write a new reason before a cancel.
--   * WHICH ROWS. A done row cannot be cancelled and a cancelled row cannot be cancelled
--     again. Anything else can: a running plan is cancelled and keeps its claim.
--   * AN INSERT AS `cancelled`. A row can still be inserted with the status `cancelled`: the
--     board refuses a live child under a cancelled parent, not a cancelled insert. Such a row
--     has no reason and no `cancelled` event. Never do it: create the row live and cancel it.
--     `guild:validate` reports it (`cancelled-no-event`, G9).
--   * CASCADE. Cancelling a goal cancels every project of it that is not done or
--     cancelled, and what is below them. A project cancels its requirements and plans, a
--     requirement its plans. Done children stay done. It is one statement: all or nothing.
--   * ISSUES (version 14). A cancel of a project, requirement or plan (a goal through its
--     projects) moves the `open` and `in-progress` issues of that work to `wontfix`, in the same
--     statement: the issues whose own `project_id`, `requirement_id` or `plan_id` is the row being
--     cancelled, directly or through the cascade. Each gets the ordinary `moved` event and then a
--     `closed` event (see THE EVENT). An issue that is `done` or `wontfix`, one linked only by
--     `fix_plan_id` to a cancelled plan, and one on a project that is `done` under a cancelled goal
--     are not touched. A closed issue keeps its `fix_plan_id` and `fix_ref`. A reopen of cancelled
--     work reopens no issue. An issue filed afterwards on cancelled work is not refused and stays
--     open: `guild:validate` names it (`issue-open-on-cancelled-work`, G5), and it is closed by hand.
--     A stale close or reopen request row (a refused close or reopen that was not deleted) does not
--     stop a cancel: the close and reopen guards step aside for the update a cancel makes, and the
--     issue reads as closed by the cancel (see the issue triggers below).
--   * THE EVENT. Every row that becomes cancelled gets one `cancelled` event, after its own
--     `moved` event. The payload is {reason, from}. The row cancelled directly adds
--     `cascaded` (the count by level: `projects`, `requirements`, `plans` and `issues`, zero counts
--     left out). Each row cancelled with it adds `by` (the id of the row cancelled directly). Only
--     this file writes that event. Each issue a cancel closes also gets a `closed` event, after
--     its `moved` event: {reason, from, via: "cancel", by}, where `by` is the row cancelled
--     directly and `reason` reads '<KEY> was cancelled: <reason>' (cut to 500 characters), with
--     KEY the row cancelled directly. Only this file writes the `closed` event too, and SQL has no
--     identity: its actor is the label in guild_state key actor.
--   * REOPEN. A cancelled goal, requirement or plan moves only to `open`, a cancelled
--     project only to `draft`. A done goal may move to `open` too. A reopen is refused while
--     the parent is cancelled or done, and the message names the parent to reopen first.
--     Reopening a plan clears its claim and its times. Reopening a project clears
--     `approved_by`, `approved_at`, `reviewed_by`, `reviewed_at` and `documented_at`, so it
--     needs approval again. A goal ends `open`, or `in-progress` when a project of it runs
--     or is done. A reopen reopens nothing below the row.
--   * A GOAL IN PROGRESS NEVER MOVES BACK TO `open`.
--   * A CANCELLED PARENT TAKES NO LIVE CHILD. A live project cannot be created or moved
--     under a cancelled goal, a live requirement under a cancelled project, a live plan
--     under a cancelled requirement or under a requirement of a cancelled project. Done and
--     cancelled children may sit there.
--   * A CANCELLED DEPENDENCY STILL BLOCKS. A plan cannot start while a plan it depends on,
--     or a project its project depends on, is cancelled. `v_unfinished_deps` lists it with
--     `dep_status` `cancelled`. Remove the dependency or reopen the row.
--   * PROGRESS. Counts and roll-ups leave cancelled work out. The progress views show it in
--     their own `*_cancelled` column.
--   * RAISE messages here name the row and its parent where tursodb allows an expression.
--
-- A GOAL CLOSES ITSELF. A goal is COMPLETE when it has at least one done project, every
-- project is done or cancelled and every done project is documented (`documented_at`
-- is set). A goal whose projects are all cancelled is not complete, and neither is a goal
-- with no project. The board moves a complete goal with `auto_close` true from `open` or
-- `in-progress` to `done` when a project becomes `done` or `cancelled`, or gets
-- `documented_at`. `auto_close` false is a standing goal: only the owner closes it, and
-- `v_goals_complete` still lists it so a person can close it by hand. `v_goals_complete`
-- is the one definition of complete and the trigger reads it. Setting `auto_close` changes
-- no status and writes no event. The owner can close any goal by hand with `done`.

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
-- NEW IN VERSION 13
--
--   * a cancel needs a reason and a live row, and it cascades (see CANCELLED WORK)
--   * a cancelled row moves only to its reopen word, and only under a parent that is neither
--     cancelled nor done
--   * a cancelled parent takes no live child, and a plan cannot start on a cancelled
--     dependency
--   * a goal in progress cannot move back to `open`
--   * a complete goal with `auto_close` true closes by itself
--   * LIMIT: a RAISE message can name the row where tursodb allows an expression. Every
--     message below does, so no message is a fixed text only.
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
SELECT 1, 14, strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
WHERE NOT EXISTS (SELECT 1 FROM schema_version WHERE id = 1);

-- Seeded keys:
--   last-checkin  when the last check-in or shift started. 'null' until the first one.
--   actor         who is writing right now. Every trigger copies it into `event.actor`.
--   cancel        NOT seeded. The reason for the cancel about to be written, as
--                 json_object('key', '<ROW-ID>', 'reason', CAST(x'<hex>' AS TEXT)). The
--                 caller writes it in the same script just before the UPDATE that sets
--                 `cancelled`, and the board deletes it when the cancel happens (a cancel
--                 that changes no row leaves it, so the caller deletes it). Absent means "no
--                 reason", and a cancel is refused. See the view v_cancel_request.
--   upgrade-v12   written only by the 11 to 12 upgrade. JSON with the fields from, to, at (when),
--                 backup (the backup file), events_removed (testing events deleted), event_gap
--                 (how many of them sat below the newest kept event; G11 accepts exactly that gap)
--                 and qa_issues_converted. A new board has no such row.
--   upgrade-v13   written only by the 12 to 13 upgrade. JSON with the fields from, to, at (when)
--                 and backup (the backup file). A new board has no such row.
--   upgrade-v14   written only by the 13 to 14 upgrade. JSON with the fields from, to, at (when),
--                 backup (the backup file) and issues_closed (the issues it closed on cancelled
--                 work). A new board has no such row.
--   close-on-upgrade  NOT seeded. Set and deleted by upgrade-13-to-14.sql around the one statement
--                 that closes the issues already open on cancelled work: while it exists, the
--                 trigger trg_issue_closed words the reason from the cancelled row. Never write it
--                 by hand, and a board is never left with it.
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
                   -- STATUS LIST: a new goal status is added here
                   CHECK (status IN ('open', 'in-progress', 'done', 'cancelled')),
  priority         INTEGER NOT NULL DEFAULT 3 CHECK (priority BETWEEN 1 AND 5),
  created_at       TEXT NOT NULL,
  updated_at       TEXT NOT NULL,
  -- 1 closes by itself when its work is finished. 0 is a standing goal that only the owner
  -- closes. Last in the table so the upgrade copies the columns in order.
  auto_close       INTEGER NOT NULL DEFAULT 1 CHECK (auto_close IN (0, 1))
) STRICT;

-- A project is the unit of approval, of execution and of review.
--
--   status        draft -> proposed -> approved -> in-progress -> done, or cancelled (see the
--                 header)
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

-- `project_id` is REQUIRED. Every requirement traces to a project and a goal.
CREATE TABLE IF NOT EXISTS requirement (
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
                 -- STATUS LIST: a new plan status is added here
                 CHECK (status IN ('open', 'in-progress', 'done', 'cancelled')),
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
--   reviewed  documented  linked  unlinked  tagged  stopped  cancelled  closed
--
-- `payload` is JSON. A status change is {"from":"open","to":"in-progress"}. A `cancelled`
-- event follows the `moved` event of the same row: {"reason","from"}, plus `cascaded` on the
-- row cancelled directly and `by` on a row cancelled with it. A `closed` event (subject `issue`)
-- follows the `moved` event of an issue that goes from `open` or `in-progress` to `wontfix`:
-- {"from","via"} with `via` `hand` or `cancel`, plus `reason` when one was given and `by` with
-- `cancel`. Nothing but the triggers of this file may write either event, and `guild:validate`
-- (G9) catches one written by hand.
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
--   requests      v_request_reason · v_cancel_request · v_close_request · v_reopen_request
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
--                 v_issue_cancelled_row · v_review_conflicts · v_plans_out_of_turn
--   the library   v_doc_current · v_doc_neighbors · v_doc_related · v_doc_tags
--   the feed      v_recent_activity · v_brief
--
-- Views that must ALWAYS be empty: v_issue_mismatch, v_review_conflicts,
-- v_plans_out_of_turn.


-- ------------------------------------------------------------------------------------
-- v_request_reason — the reason waiting in guild_state key cancel or close
-- ------------------------------------------------------------------------------------
-- One definition of a valid reason, shared by the cancel and the close of an issue. `request` is
-- the guild_state key (`cancel` or `close`). `key` is the row the caller named. `reason` is trimmed
-- of the whitespace that JavaScript `trim()` removes (space, tab, line breaks, vertical tab, form
-- feed, the no-break space and the other Unicode spaces, and the byte order mark), so a reason of
-- only no-break spaces is blank, as on Kumiai. The set is written once, as `ws`. `ok` is 1 when
-- the reason is 1 to 500 characters and holds no NUL character. One row per request, or none when
-- the key is absent or its value is not JSON. The `cancelled` and `closed` events keep the trimmed
-- `reason`. Read it through v_cancel_request and v_close_request.
DROP VIEW IF EXISTS v_request_reason;
CREATE VIEW v_request_reason AS
SELECT request,
       json_extract(j, '$.key') AS key,
       trim(CAST(json_extract(j, '$.reason') AS TEXT), ws) AS reason,
       CASE WHEN json_type(j, '$.reason') = 'text'
             AND instr(CAST(json_extract(j, '$.reason') AS TEXT), char(0)) = 0
             AND length(trim(CAST(json_extract(j, '$.reason') AS TEXT), ws)) BETWEEN 1 AND 500
            THEN 1 ELSE 0 END AS ok
  FROM (SELECT key AS request,
               CASE WHEN json_valid(value) THEN value END AS j,
               ' ' || char(9) || char(10) || char(11) || char(12) || char(13) || char(160) || char(5760)
               || char(8192) || char(8193) || char(8194) || char(8195) || char(8196) || char(8197)
               || char(8198) || char(8199) || char(8200) || char(8201) || char(8202) || char(8232)
               || char(8233) || char(8239) || char(8287) || char(12288) || char(65279) AS ws
          FROM guild_state WHERE key IN ('cancel', 'close'))
 WHERE j IS NOT NULL;


-- ------------------------------------------------------------------------------------
-- v_cancel_request — the reason waiting in guild_state key cancel, read by the cancel guards
-- ------------------------------------------------------------------------------------
-- `key` is the row the caller named. The guards refuse a cancel with no ok row for the row (or its
-- cancelled ancestor). The reason rule is v_request_reason.
DROP VIEW IF EXISTS v_cancel_request;
CREATE VIEW v_cancel_request AS
SELECT key, reason, ok FROM v_request_reason WHERE request = 'cancel';


-- ------------------------------------------------------------------------------------
-- v_close_request — the reason waiting in guild_state key close, read by the issue guards
-- ------------------------------------------------------------------------------------
-- `key` is the issue the caller named. The same reason rule as a cancel. A close request that names
-- an issue makes every status update of that issue a close by hand: it is refused unless the reason
-- is ok, the issue is `open` or `in-progress` and the new status is `wontfix`.
DROP VIEW IF EXISTS v_close_request;
CREATE VIEW v_close_request AS
SELECT key, reason, ok FROM v_request_reason WHERE request = 'close';


-- ------------------------------------------------------------------------------------
-- v_reopen_request — the issue waiting in guild_state key reopen, read by the issue guards
-- ------------------------------------------------------------------------------------
-- guild_state key reopen is json_object('key', '<ISSUE-ID>'). It has no reason. A reopen request
-- that names an issue makes the status update of that issue a reopen: it is refused unless the
-- issue is `done` or `wontfix` and the new status is `open`.
DROP VIEW IF EXISTS v_reopen_request;
CREATE VIEW v_reopen_request AS
SELECT json_extract(j, '$.key') AS key
  FROM (SELECT CASE WHEN json_valid(value) THEN value END AS j FROM guild_state WHERE key = 'reopen')
 WHERE j IS NOT NULL;


-- ------------------------------------------------------------------------------------
-- v_unfinished_deps — every dependency, at both levels, that is not done yet
-- ------------------------------------------------------------------------------------
-- A CANCELLED dependency is not done: it is listed with `dep_status` `cancelled` and it holds
-- the plan until someone removes the dependency or reopens the row. Nothing ever removes it.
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

-- The four views below leave cancelled work out on both sides. A cancelled goal, project,
-- requirement or plan is never missing work, and it does not count as the child that is
-- missing: a goal whose projects are all cancelled still waits for a project.
--
-- Open goals with no project yet. The project manager writes their projects.
DROP VIEW IF EXISTS v_goals_without_projects;
CREATE VIEW v_goals_without_projects AS
SELECT g.id, g.priority, g.title, g.success_criteria
  FROM goal g
 WHERE g.status NOT IN ('done', 'cancelled')
   AND NOT EXISTS (SELECT 1 FROM project p WHERE p.goal_id = g.id AND p.status <> 'cancelled')
 ORDER BY g.priority, g.created_at, g.id;

-- Draft projects with no requirement. The project manager writes them, with the user.
DROP VIEW IF EXISTS v_projects_without_requirements;
CREATE VIEW v_projects_without_requirements AS
SELECT p.id, p.goal_id, p.priority, p.title
  FROM project p
 WHERE p.status = 'draft'
   AND NOT EXISTS (SELECT 1 FROM requirement r WHERE r.project_id = p.id AND r.status <> 'cancelled')
 ORDER BY p.priority, p.created_at, p.id;

-- Requirements of a draft project with no plan. The strategist writes them.
DROP VIEW IF EXISTS v_requirements_without_plans;
CREATE VIEW v_requirements_without_plans AS
SELECT r.id, r.project_id, p.goal_id, r.priority, r.title
  FROM requirement r
  JOIN project p ON p.id = r.project_id
 WHERE p.status = 'draft'
   AND r.status <> 'cancelled'
   AND NOT EXISTS (SELECT 1 FROM plan pl WHERE pl.requirement_id = r.id AND pl.status <> 'cancelled')
 ORDER BY r.priority, r.created_at, r.id;

-- Plans of a draft project that name no capability, so nobody could be picked to run them.
DROP VIEW IF EXISTS v_plans_without_capabilities;
CREATE VIEW v_plans_without_capabilities AS
SELECT pl.id, pl.requirement_id, r.project_id, pl.title
  FROM plan pl
  JOIN requirement r ON r.id = pl.requirement_id
  JOIN project p     ON p.id = r.project_id
 WHERE p.status = 'draft'
   AND r.status <> 'cancelled' AND pl.status <> 'cancelled'
   AND NOT EXISTS (SELECT 1 FROM plan_capability c WHERE c.plan_id = pl.id)
 ORDER BY pl.priority, pl.created_at, pl.id;

-- Draft projects that are fully written: at least one requirement, a plan under every
-- requirement and a capability on every plan. Cancelled requirements and plans are left out,
-- so a project whose requirements are all cancelled is not fully written. The orchestrator
-- moves each to `proposed`.
DROP VIEW IF EXISTS v_projects_to_propose;
CREATE VIEW v_projects_to_propose AS
SELECT p.id, p.goal_id, p.priority,
       (SELECT COUNT(*) FROM requirement r WHERE r.project_id = p.id AND r.status <> 'cancelled') AS requirements,
       (SELECT COUNT(*) FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
         WHERE r.project_id = p.id AND r.status <> 'cancelled' AND pl.status <> 'cancelled') AS plans,
       p.title
  FROM project p
 WHERE p.status = 'draft'
   AND EXISTS (SELECT 1 FROM requirement r WHERE r.project_id = p.id AND r.status <> 'cancelled')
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
       (SELECT COUNT(*) FROM requirement r WHERE r.project_id = p.id AND r.status <> 'cancelled') AS requirements,
       (SELECT COUNT(*) FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
         WHERE r.project_id = p.id AND r.status <> 'cancelled' AND pl.status <> 'cancelled') AS plans,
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
-- STATUS LIST: the project statuses that may build are named here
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
 WHERE p.status IN ('approved', 'in-progress')   -- STATUS LIST: see v_projects_ready
   AND r.status <> 'cancelled'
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
 WHERE p.status IN ('approved', 'in-progress')   -- STATUS LIST: see v_projects_ready
   AND r.status <> 'cancelled'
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

-- COMPLETE goals, whatever their `auto_close` switch says. A goal is complete when it is open
-- or in progress, has at least one done project, every project is done or cancelled, and
-- every done project is documented. A goal whose projects are all cancelled, and a goal
-- with no project, are not complete. THIS VIEW IS THE ONE DEFINITION: the goal-close
-- triggers (trg_project_closes_goal, trg_project_documented_closes_goal) read it.
--   * auto_close 1: the board closes the goal at once, so it leaves this list
--   * auto_close 0: a standing goal. It stays here, so a person can say "looks complete, close
--     it by hand if you agree".
-- A complete goal with auto_close 1 can stay listed after the 12-to-13 upgrade or after a
-- reopen, because the trigger fires only when a project changes. It waits for the owner, who
-- closes it by hand if they agree.
-- `auto_close` is the last column, as on Kumiai.
DROP VIEW IF EXISTS v_goals_complete;
CREATE VIEW v_goals_complete AS
SELECT g.id, g.priority, g.success_criteria, g.title, g.auto_close
  FROM goal g
 WHERE g.status IN ('open', 'in-progress')
   AND EXISTS (SELECT 1 FROM project p WHERE p.goal_id = g.id AND p.status = 'done')
   AND NOT EXISTS (SELECT 1 FROM project p
                    WHERE p.goal_id = g.id AND p.status NOT IN ('done', 'cancelled'))
   AND NOT EXISTS (SELECT 1 FROM project p
                    WHERE p.goal_id = g.id AND p.status = 'done' AND p.documented_at IS NULL)
 ORDER BY g.priority, g.created_at, g.id;


-- ------------------------------------------------------------------------------------
-- PROGRESS
-- ------------------------------------------------------------------------------------
-- Totals and done counts leave cancelled work out. Each view APPENDS one column, the count of
-- cancelled children, so a reader of the old columns still reads the same positions (as on
-- Kumiai 4.0.0). A cancelled row sorts last.
DROP VIEW IF EXISTS v_requirement_progress;
CREATE VIEW v_requirement_progress AS
SELECT r.id, r.project_id, r.status, r.priority,
       COALESCE(SUM(CASE WHEN pl.status <> 'cancelled' THEN 1 ELSE 0 END), 0) AS plans_total,
       COALESCE(SUM(CASE WHEN pl.status = 'done' THEN 1 ELSE 0 END), 0) AS plans_done,
       r.title,
       COALESCE(SUM(CASE WHEN pl.status = 'cancelled' THEN 1 ELSE 0 END), 0) AS plans_cancelled
  FROM requirement r
  LEFT JOIN plan pl ON pl.requirement_id = r.id
 GROUP BY r.id, r.project_id, r.status, r.priority, r.title
 ORDER BY CASE r.status WHEN 'in-progress' THEN 1 WHEN 'open' THEN 2 WHEN 'cancelled' THEN 4 ELSE 3 END,
          r.priority, r.created_at, r.id;

-- STATUS LIST: the sort order below names the project statuses
DROP VIEW IF EXISTS v_project_progress;
CREATE VIEW v_project_progress AS
SELECT p.id, p.goal_id, p.status, p.priority, COALESCE(p.shape, '-') AS shape,
       (SELECT COUNT(*) FROM requirement r
         WHERE r.project_id = p.id AND r.status <> 'cancelled')       AS requirements_total,
       (SELECT COUNT(*) FROM requirement r
         WHERE r.project_id = p.id AND r.status = 'done')            AS requirements_done,
       (SELECT COUNT(*) FROM issue i
         WHERE i.project_id = p.id AND i.status IN ('open', 'in-progress')) AS open_issues,
       CASE WHEN p.documented_at IS NOT NULL THEN 'documented'
            WHEN p.reviewed_at   IS NOT NULL THEN 'reviewed'
            ELSE '-' END                                              AS after_done,
       p.title,
       (SELECT COUNT(*) FROM requirement r
         WHERE r.project_id = p.id AND r.status = 'cancelled')       AS requirements_cancelled
  FROM project p
 ORDER BY CASE p.status WHEN 'in-progress' THEN 1 WHEN 'approved' THEN 2
                        WHEN 'proposed' THEN 3 WHEN 'draft' THEN 4 WHEN 'cancelled' THEN 6 ELSE 5 END,
          p.priority, p.created_at, p.id;

DROP VIEW IF EXISTS v_goal_progress;
CREATE VIEW v_goal_progress AS
SELECT g.id, g.status, g.priority,
       (SELECT COUNT(*) FROM project p WHERE p.goal_id = g.id AND p.status <> 'cancelled') AS projects_total,
       (SELECT COUNT(*) FROM project p WHERE p.goal_id = g.id AND p.status = 'done')       AS projects_done,
       g.success_criteria, g.title,
       (SELECT COUNT(*) FROM project p WHERE p.goal_id = g.id AND p.status = 'cancelled')  AS projects_cancelled
  FROM goal g
 ORDER BY CASE g.status WHEN 'in-progress' THEN 1 WHEN 'open' THEN 2 WHEN 'cancelled' THEN 4 ELSE 3 END,
          g.priority, g.created_at, g.id;


-- ------------------------------------------------------------------------------------
-- RECORDS
-- ------------------------------------------------------------------------------------
-- An issue on cancelled work is not work to do: the two issue views leave out an issue whose
-- project, requirement or plan is cancelled.
DROP VIEW IF EXISTS v_open_issues;
CREATE VIEW v_open_issues AS
SELECT i.id, i.project_id, i.requirement_id, i.plan_id, i.source, i.severity,
       CASE i.severity WHEN 'critical' THEN 1 WHEN 'major' THEN 2
                       WHEN 'minor' THEN 3 ELSE 4 END AS severity_rank,
       i.status, i.found_by, i.fix_plan_id, i.file, i.line, i.created_at, i.title
  FROM issue i
 WHERE i.status IN ('open', 'in-progress')
   AND NOT EXISTS (SELECT 1 FROM project p WHERE p.id = i.project_id AND p.status = 'cancelled')
   AND NOT EXISTS (SELECT 1 FROM requirement r WHERE r.id = i.requirement_id AND r.status = 'cancelled')
   AND NOT EXISTS (SELECT 1 FROM plan pl WHERE pl.id = i.plan_id AND pl.status = 'cancelled')
 ORDER BY severity_rank, i.created_at, i.id;

-- Open issues that need a fix plan. A requirement issue is not one: the user answers it
-- by approving the project again.
DROP VIEW IF EXISTS v_issues_without_fix;
CREATE VIEW v_issues_without_fix AS
SELECT i.id, i.project_id, i.requirement_id, i.source, i.severity, i.title
  FROM issue i
 WHERE i.status = 'open' AND i.fix_plan_id IS NULL AND i.source <> 'requirement'
   AND NOT EXISTS (SELECT 1 FROM project p WHERE p.id = i.project_id AND p.status = 'cancelled')
   AND NOT EXISTS (SELECT 1 FROM requirement r WHERE r.id = i.requirement_id AND r.status = 'cancelled')
   AND NOT EXISTS (SELECT 1 FROM plan pl WHERE pl.id = i.plan_id AND pl.status = 'cancelled')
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

-- For each issue whose own plan, requirement or project is cancelled: the cancelled row, and the
-- reason it was cancelled with. `level` is the most specific cancelled row (plan, then requirement,
-- then project) and `row_id` is its id. `cancelled_key` is the row that was cancelled directly: the
-- `by` of the latest `cancelled` event of the row, or the row itself when that event has no `by` or
-- the row has no event. `reason` is the `reason` of that event and is NULL when there is none. An
-- issue linked only by `fix_plan_id` to a cancelled plan is not listed. The trigger
-- `trg_issue_closed` reads this view to word the reason of an issue the upgrade closes.
DROP VIEW IF EXISTS v_issue_cancelled_row;
CREATE VIEW v_issue_cancelled_row AS
SELECT x.issue_id, x.level, x.row_id,
       COALESCE(json_extract(e.payload, '$.by'), x.row_id) AS cancelled_key,
       json_extract(e.payload, '$.reason') AS reason
  FROM (SELECT i.id AS issue_id,
               CASE WHEN EXISTS (SELECT 1 FROM plan pl WHERE pl.id = i.plan_id AND pl.status = 'cancelled')
                      THEN 'plan'
                    WHEN EXISTS (SELECT 1 FROM requirement r WHERE r.id = i.requirement_id AND r.status = 'cancelled')
                      THEN 'requirement'
                    WHEN EXISTS (SELECT 1 FROM project p WHERE p.id = i.project_id AND p.status = 'cancelled')
                      THEN 'project' END AS level,
               CASE WHEN EXISTS (SELECT 1 FROM plan pl WHERE pl.id = i.plan_id AND pl.status = 'cancelled')
                      THEN i.plan_id
                    WHEN EXISTS (SELECT 1 FROM requirement r WHERE r.id = i.requirement_id AND r.status = 'cancelled')
                      THEN i.requirement_id
                    WHEN EXISTS (SELECT 1 FROM project p WHERE p.id = i.project_id AND p.status = 'cancelled')
                      THEN i.project_id END AS row_id
          FROM issue i) x
  LEFT JOIN event e ON e.id = (SELECT MAX(c.id) FROM event c
                                WHERE c.verb = 'cancelled' AND c.subject_type = x.level
                                  AND c.subject_id = x.row_id)
 WHERE x.level IS NOT NULL;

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
-- running plans to `open` before it moves the project back to `proposed`. A cancelled plan is
-- never out of turn. A done plan of a project that was approved before (reopened from
-- cancelled, or sent back to draft after a stop) is not out of turn either: the old `approved`
-- event tells it from a project nobody ever approved. A plan that is running there, or any
-- plan in a project that was never approved, still shows.
-- STATUS LIST: the project statuses named below are the ones that cannot build yet
DROP VIEW IF EXISTS v_plans_out_of_turn;
CREATE VIEW v_plans_out_of_turn AS
SELECT pl.id AS plan_id, r.project_id, p.status AS project_status, pl.status AS plan_status
  FROM plan pl
  JOIN requirement r ON r.id = pl.requirement_id
  JOIN project p     ON p.id = r.project_id
 WHERE (p.status = 'draft'    AND pl.status NOT IN ('open', 'cancelled')
        AND NOT (pl.status = 'done' AND EXISTS (SELECT 1 FROM event e
                  WHERE e.subject_type = 'project' AND e.subject_id = p.id AND e.verb = 'approved')))
    OR (p.status = 'proposed' AND pl.status = 'in-progress');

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
         '') AS subject_title,
       CASE WHEN json_valid(e.payload)
             AND COALESCE(CAST(json_extract(e.payload, '$.to') AS TEXT), '') <> ''
            THEN COALESCE(CAST(json_extract(e.payload, '$.from') AS TEXT), '?')
                 || ' -> ' || CAST(json_extract(e.payload, '$.to') AS TEXT)
            WHEN e.verb = 'cancelled' AND json_valid(e.payload)
            THEN COALESCE(CAST(json_extract(e.payload, '$.from') AS TEXT), '?') || ' -> cancelled'
            ELSE '' END AS phrase,
       e.payload
  FROM event e
 ORDER BY e.ts DESC, e.id DESC;


-- v_brief HAS 27 FACTS on a local board (ord 1 to 27). Kumiai 4.0.0 has 26 and no
-- `work_cancelled` fact: its brief reads the cancelled counts from the progress views. THIS IS
-- THE ONE PLACE THAT STATES THE NUMBER. Docs and skills point here. Every count below leaves
-- cancelled work out. `work_cancelled` (27) counts the cancelled goals, projects,
-- requirements and plans together. The brief shows each level's own count from the progress
-- views and the tables.
--
--   SELECT fact, value FROM v_brief
DROP VIEW IF EXISTS v_brief;
CREATE VIEW v_brief AS
SELECT  1 AS ord, 'generated_at' AS fact, strftime('%Y-%m-%dT%H:%M:%SZ', 'now') AS value
UNION ALL SELECT  2, 'actor',        COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator')
UNION ALL SELECT  3, 'last_checkin', COALESCE((SELECT value FROM guild_state WHERE key = 'last-checkin'), 'null')
UNION ALL SELECT  4, 'goals_open',                CAST((SELECT COUNT(*) FROM goal WHERE status NOT IN ('done', 'cancelled')) AS TEXT)
UNION ALL SELECT  5, 'goals_without_projects',    CAST((SELECT COUNT(*) FROM v_goals_without_projects) AS TEXT)
UNION ALL SELECT  6, 'goals_complete',            CAST((SELECT COUNT(*) FROM v_goals_complete) AS TEXT)
UNION ALL SELECT  7, 'projects_open',             CAST((SELECT COUNT(*) FROM project WHERE status NOT IN ('done', 'cancelled')) AS TEXT)
UNION ALL SELECT  8, 'projects_draft',            CAST((SELECT COUNT(*) FROM project WHERE status = 'draft') AS TEXT)
UNION ALL SELECT  9, 'projects_to_propose',       CAST((SELECT COUNT(*) FROM v_projects_to_propose) AS TEXT)
UNION ALL SELECT 10, 'projects_proposed',         CAST((SELECT COUNT(*) FROM v_projects_proposed) AS TEXT)
UNION ALL SELECT 11, 'projects_stopped',          CAST((SELECT COUNT(*) FROM v_projects_proposed WHERE stop_issues > 0) AS TEXT)
UNION ALL SELECT 12, 'projects_ready',            CAST((SELECT COUNT(*) FROM v_projects_ready) AS TEXT)
UNION ALL SELECT 13, 'projects_to_review',        CAST((SELECT COUNT(*) FROM v_projects_to_review) AS TEXT)
UNION ALL SELECT 14, 'projects_to_document',      CAST((SELECT COUNT(*) FROM v_projects_to_document) AS TEXT)
UNION ALL SELECT 15, 'requirements_open',         CAST((SELECT COUNT(*) FROM requirement WHERE status NOT IN ('done', 'cancelled')) AS TEXT)
UNION ALL SELECT 16, 'requirements_without_plans', CAST((SELECT COUNT(*) FROM v_requirements_without_plans) AS TEXT)
UNION ALL SELECT 17, 'plans_ready',               CAST((SELECT COUNT(*) FROM v_plans_ready) AS TEXT)
UNION ALL SELECT 18, 'plans_blocked',             CAST((SELECT COUNT(*) FROM v_plans_blocked) AS TEXT)
UNION ALL SELECT 19, 'plans_running',             CAST((SELECT COUNT(*) FROM v_plans_running) AS TEXT)
UNION ALL SELECT 20, 'plans_stuck',               CAST((SELECT COUNT(*) FROM v_plans_stuck) AS TEXT)
UNION ALL SELECT 21, 'plans_done',                CAST((SELECT COUNT(*) FROM plan WHERE status = 'done') AS TEXT)
UNION ALL SELECT 22, 'issues_open',               CAST((SELECT COUNT(*) FROM v_open_issues) AS TEXT)
UNION ALL SELECT 23, 'issues_critical',           CAST((SELECT COUNT(*) FROM v_open_issues WHERE severity = 'critical') AS TEXT)
UNION ALL SELECT 24, 'issues_without_fix',        CAST((SELECT COUNT(*) FROM v_issues_without_fix) AS TEXT)
UNION ALL SELECT 25, 'docs_current',              CAST((SELECT COUNT(*) FROM v_doc_current) AS TEXT)
UNION ALL SELECT 26, 'events_since_checkin',
  CAST((SELECT COUNT(*) FROM event
         WHERE ts >= COALESCE(NULLIF((SELECT value FROM guild_state WHERE key = 'last-checkin'), 'null'), '')) AS TEXT)
UNION ALL SELECT 27, 'work_cancelled',
  CAST((SELECT COUNT(*) FROM goal WHERE status = 'cancelled')
     + (SELECT COUNT(*) FROM project WHERE status = 'cancelled')
     + (SELECT COUNT(*) FROM requirement WHERE status = 'cancelled')
     + (SELECT COUNT(*) FROM plan WHERE status = 'cancelled') AS TEXT)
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

-- ---- goal: cancel, reopen and the live-child rule (see CANCELLED WORK in the header) ----
-- cancel guard 1: only a live goal can be cancelled
DROP TRIGGER IF EXISTS trg_goal_cancel_source;
CREATE TRIGGER trg_goal_cancel_source BEFORE UPDATE OF status ON goal
WHEN new.status = 'cancelled' AND old.status IN ('done', 'cancelled')
BEGIN
  SELECT RAISE(ABORT, CASE old.status
    WHEN 'done' THEN 'a done goal cannot be cancelled: ' || new.id
    ELSE new.id || ' is already cancelled' END);
END;

-- cancel guard 2: a reason of 1 to 500 characters, written to guild_state key cancel for this
-- row (or, on a cascade, for the ancestor that is being cancelled)
DROP TRIGGER IF EXISTS trg_goal_cancel_reason;
CREATE TRIGGER trg_goal_cancel_reason BEFORE UPDATE OF status ON goal
WHEN new.status = 'cancelled' AND old.status NOT IN ('done', 'cancelled')
 AND NOT EXISTS (SELECT 1 FROM v_cancel_request c
                  WHERE c.ok
                    AND (c.key = new.id))
BEGIN
  SELECT RAISE(ABORT, 'cancel needs a reason of 1 to 500 characters: write guild_state key cancel first (' || new.id || ')');
END;

-- reopen guard: a cancelled goal moves only to open
DROP TRIGGER IF EXISTS trg_goal_reopen_word;
CREATE TRIGGER trg_goal_reopen_word BEFORE UPDATE OF status ON goal
WHEN old.status = 'cancelled' AND new.status NOT IN ('open', 'cancelled')
BEGIN
  SELECT RAISE(ABORT, 'a cancelled goal moves only to open: ' || new.id);
END;

-- a goal in progress never moves back to open. A cancelled or done goal reopens to open.
DROP TRIGGER IF EXISTS trg_goal_not_back_to_open;
CREATE TRIGGER trg_goal_not_back_to_open BEFORE UPDATE OF status ON goal
WHEN old.status = 'in-progress' AND new.status = 'open'
BEGIN
  SELECT RAISE(ABORT, 'goal ' || new.id || ' is in-progress and cannot move back to open');
END;

-- reopened goal: it ends open, or in-progress when a project of it runs or is done. It keeps
-- its auto_close, reopens nothing below it, and closes nothing: the goal-close trigger fires
-- only when a project changes.
-- STATUS LIST: the project statuses that count as "running or done" are named here
DROP TRIGGER IF EXISTS trg_goal_reopened;
CREATE TRIGGER trg_goal_reopened AFTER UPDATE OF status ON goal
WHEN old.status IN ('cancelled', 'done') AND new.status = 'open'
BEGIN
  UPDATE goal SET status = 'in-progress'
   WHERE id = new.id AND status = 'open'
     AND EXISTS (SELECT 1 FROM project p
                  WHERE p.goal_id = new.id AND p.status IN ('in-progress', 'done'));
END;

-- a goal cancelled: cancel what is below it, write the `cancelled` event after the `moved` event
-- (declared before trg_goal_moved, so it fires after it), then delete the reason if this row was
-- the one the caller named
DROP TRIGGER IF EXISTS trg_goal_cancelled;
CREATE TRIGGER trg_goal_cancelled AFTER UPDATE OF status ON goal
WHEN new.status = 'cancelled' AND old.status IS NOT 'cancelled'
BEGIN
  UPDATE project SET status = 'cancelled' WHERE goal_id = new.id AND status NOT IN ('done', 'cancelled');
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  SELECT strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
         COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
         'cancelled', 'goal', new.id,
         CASE WHEN c.key = new.id
              THEN json_object('reason', c.reason, 'from', old.status,
                           'cascaded', json(json_patch('{}', json_object(
                 'projects', NULLIF((SELECT COUNT(*) FROM event e
                                      WHERE e.id > (SELECT MAX(m.id) FROM event m
                                                     WHERE m.verb = 'moved' AND m.subject_type = 'goal' AND m.subject_id = new.id)
                                        AND e.verb = 'cancelled' AND e.subject_type = 'project'
                                        AND json_extract(e.payload, '$.by') = new.id), 0),
                 'requirements', NULLIF((SELECT COUNT(*) FROM event e
                                      WHERE e.id > (SELECT MAX(m.id) FROM event m
                                                     WHERE m.verb = 'moved' AND m.subject_type = 'goal' AND m.subject_id = new.id)
                                        AND e.verb = 'cancelled' AND e.subject_type = 'requirement'
                                        AND json_extract(e.payload, '$.by') = new.id), 0),
                 'plans', NULLIF((SELECT COUNT(*) FROM event e
                                      WHERE e.id > (SELECT MAX(m.id) FROM event m
                                                     WHERE m.verb = 'moved' AND m.subject_type = 'goal' AND m.subject_id = new.id)
                                        AND e.verb = 'cancelled' AND e.subject_type = 'plan'
                                        AND json_extract(e.payload, '$.by') = new.id), 0),
                 'issues', NULLIF((SELECT COUNT(*) FROM event e
                                      WHERE e.id > (SELECT MAX(m.id) FROM event m
                                                     WHERE m.verb = 'moved' AND m.subject_type = 'goal' AND m.subject_id = new.id)
                                        AND e.verb = 'closed' AND e.subject_type = 'issue'
                                        AND json_extract(e.payload, '$.by') = new.id), 0)))))
              ELSE json_object('reason', c.reason, 'from', old.status, 'by', c.key) END
    FROM v_cancel_request c;
  DELETE FROM guild_state
   WHERE key = 'cancel'
     AND json_extract(CASE WHEN json_valid(value) THEN value END, '$.key') = new.id;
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

-- roll-up: a project becoming done or cancelled closes its goal when the goal is complete and
-- its auto_close is 1. v_goals_complete is the one definition of complete. The goal's own
-- trg_goal_moved writes the `moved` event, with the actor in guild_state. It fires on no
-- insert, no delete, no change of the goal and no other project column. A cancelled goal is
-- never closed, and a goal with auto_close 0 is left to the owner.
DROP TRIGGER IF EXISTS trg_project_closes_goal;
CREATE TRIGGER trg_project_closes_goal AFTER UPDATE OF status ON project
WHEN new.status IN ('done', 'cancelled') AND old.status IS NOT new.status
BEGIN
  UPDATE goal SET status = 'done'
   WHERE id = new.goal_id AND status IN ('open', 'in-progress') AND auto_close = 1
     AND id IN (SELECT id FROM v_goals_complete);
END;

-- roll-up: a project getting `documented_at` may be the last thing a goal waits for
DROP TRIGGER IF EXISTS trg_project_documented_closes_goal;
CREATE TRIGGER trg_project_documented_closes_goal AFTER UPDATE OF documented_at ON project
WHEN new.documented_at IS NOT NULL AND old.documented_at IS NULL
BEGIN
  UPDATE goal SET status = 'done'
   WHERE id = new.goal_id AND status IN ('open', 'in-progress') AND auto_close = 1
     AND id IN (SELECT id FROM v_goals_complete);
END;

-- roll-up: a project starting starts its goal. Only an `open` goal moves, so a cancelled goal
-- is never moved by a roll-up.
DROP TRIGGER IF EXISTS trg_project_starts_goal;
CREATE TRIGGER trg_project_starts_goal AFTER UPDATE OF status ON project
WHEN new.status = 'in-progress'
BEGIN
  UPDATE goal SET status = 'in-progress' WHERE id = new.goal_id AND status = 'open';
END;

-- A run stopped because a requirement was wrong: approved or running, back to proposed.
-- STATUS LIST: the project statuses that can be stopped are named here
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

-- ---- project: cancel, reopen and the live-child rule (see CANCELLED WORK in the header) ----
-- cancel guard 1: only a live project can be cancelled
DROP TRIGGER IF EXISTS trg_project_cancel_source;
CREATE TRIGGER trg_project_cancel_source BEFORE UPDATE OF status ON project
WHEN new.status = 'cancelled' AND old.status IN ('done', 'cancelled')
BEGIN
  SELECT RAISE(ABORT, CASE old.status
    WHEN 'done' THEN 'a done project cannot be cancelled: ' || new.id
    ELSE new.id || ' is already cancelled' END);
END;

-- cancel guard 2: a reason of 1 to 500 characters, written to guild_state key cancel for this
-- row (or, on a cascade, for the ancestor that is being cancelled)
DROP TRIGGER IF EXISTS trg_project_cancel_reason;
CREATE TRIGGER trg_project_cancel_reason BEFORE UPDATE OF status ON project
WHEN new.status = 'cancelled' AND old.status NOT IN ('done', 'cancelled')
 AND NOT EXISTS (SELECT 1 FROM v_cancel_request c
                  WHERE c.ok
                    AND (c.key = new.id
        OR c.key IN (SELECT g.id FROM goal g WHERE g.id = new.goal_id AND g.status = 'cancelled')))
BEGIN
  SELECT RAISE(ABORT, 'cancel needs a reason of 1 to 500 characters: write guild_state key cancel first (' || new.id || ')');
END;

-- reopen guard: a cancelled project moves only to draft
DROP TRIGGER IF EXISTS trg_project_reopen_word;
CREATE TRIGGER trg_project_reopen_word BEFORE UPDATE OF status ON project
WHEN old.status = 'cancelled' AND new.status NOT IN ('draft', 'cancelled')
BEGIN
  SELECT RAISE(ABORT, 'a cancelled project moves only to draft: ' || new.id);
END;

-- reopen guard: not while the goal is cancelled or done. The message names the goal to reopen first.
DROP TRIGGER IF EXISTS trg_project_reopen_parent;
CREATE TRIGGER trg_project_reopen_parent BEFORE UPDATE OF status ON project
WHEN old.status = 'cancelled' AND new.status = 'draft'
 AND EXISTS (SELECT 1 FROM goal g WHERE g.id = new.goal_id AND g.status IN ('cancelled', 'done'))
BEGIN
  SELECT RAISE(ABORT, 'project ' || new.id || ' cannot be reopened: its goal ' || new.goal_id || ' is ' || (SELECT status FROM goal WHERE id = new.goal_id) || ', reopen the goal first');
END;

-- a cancelled parent takes no live child: refused on insert and on a move
DROP TRIGGER IF EXISTS trg_project_live_child_insert;
CREATE TRIGGER trg_project_live_child_insert BEFORE INSERT ON project
WHEN new.status NOT IN ('done', 'cancelled')
 AND EXISTS (SELECT 1 FROM goal g WHERE g.id = new.goal_id AND g.status = 'cancelled')
BEGIN
  SELECT RAISE(ABORT, 'project ' || new.id || ' cannot be ' || new.status || ': its goal ' || new.goal_id || ' is cancelled, reopen the goal first');
END;

DROP TRIGGER IF EXISTS trg_project_live_child_move;
CREATE TRIGGER trg_project_live_child_move BEFORE UPDATE OF status, goal_id ON project
WHEN new.status NOT IN ('done', 'cancelled')
 AND EXISTS (SELECT 1 FROM goal g WHERE g.id = new.goal_id AND g.status = 'cancelled')
BEGIN
  SELECT RAISE(ABORT, 'project ' || new.id || ' cannot be ' || new.status || ': its goal ' || new.goal_id || ' is cancelled, reopen the goal first');
END;

-- reopened project: it is a draft again and needs approval and review again
DROP TRIGGER IF EXISTS trg_project_reopened;
CREATE TRIGGER trg_project_reopened AFTER UPDATE OF status ON project
WHEN old.status = 'cancelled' AND new.status = 'draft'
BEGIN
  UPDATE project SET approved_by = NULL, approved_at = NULL, reviewed_by = NULL,
                     reviewed_at = NULL, documented_at = NULL
   WHERE id = new.id;
END;

-- a project cancelled: cancel what is below it, write the `cancelled` event after the `moved` event
-- (declared before trg_project_moved, so it fires after it), then delete the reason if this row was
-- the one the caller named
DROP TRIGGER IF EXISTS trg_project_cancelled;
CREATE TRIGGER trg_project_cancelled AFTER UPDATE OF status ON project
WHEN new.status = 'cancelled' AND old.status IS NOT 'cancelled'
BEGIN
  UPDATE requirement SET status = 'cancelled' WHERE project_id = new.id AND status NOT IN ('done', 'cancelled');
  UPDATE issue SET status = 'wontfix' WHERE project_id = new.id AND status IN ('open', 'in-progress');
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  SELECT strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
         COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
         'cancelled', 'project', new.id,
         CASE WHEN c.key = new.id
              THEN json_object('reason', c.reason, 'from', old.status,
                           'cascaded', json(json_patch('{}', json_object(
                 'requirements', NULLIF((SELECT COUNT(*) FROM event e
                                      WHERE e.id > (SELECT MAX(m.id) FROM event m
                                                     WHERE m.verb = 'moved' AND m.subject_type = 'project' AND m.subject_id = new.id)
                                        AND e.verb = 'cancelled' AND e.subject_type = 'requirement'
                                        AND json_extract(e.payload, '$.by') = new.id), 0),
                 'plans', NULLIF((SELECT COUNT(*) FROM event e
                                      WHERE e.id > (SELECT MAX(m.id) FROM event m
                                                     WHERE m.verb = 'moved' AND m.subject_type = 'project' AND m.subject_id = new.id)
                                        AND e.verb = 'cancelled' AND e.subject_type = 'plan'
                                        AND json_extract(e.payload, '$.by') = new.id), 0),
                 'issues', NULLIF((SELECT COUNT(*) FROM event e
                                      WHERE e.id > (SELECT MAX(m.id) FROM event m
                                                     WHERE m.verb = 'moved' AND m.subject_type = 'project' AND m.subject_id = new.id)
                                        AND e.verb = 'closed' AND e.subject_type = 'issue'
                                        AND json_extract(e.payload, '$.by') = new.id), 0)))))
              ELSE json_object('reason', c.reason, 'from', old.status, 'by', c.key) END
    FROM v_cancel_request c;
  DELETE FROM guild_state
   WHERE key = 'cancel'
     AND json_extract(CASE WHEN json_valid(value) THEN value END, '$.key') = new.id;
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

-- roll-up: a requirement starting starts its approved project (a cancelled project is never moved)
-- STATUS LIST: the project status that may start is named here
DROP TRIGGER IF EXISTS trg_requirement_starts_project;
CREATE TRIGGER trg_requirement_starts_project AFTER UPDATE OF status ON requirement
WHEN new.status = 'in-progress'
BEGIN
  UPDATE project SET status = 'in-progress' WHERE id = new.project_id AND status = 'approved';
END;

-- roll-up: the last requirement of a project finishing or being cancelled finishes the project
-- when at least one requirement is done and every requirement is done or cancelled. A project
-- whose requirements are all cancelled is NOT finished: the owner cancels it.
-- STATUS LIST: the project statuses that may finish are named here
DROP TRIGGER IF EXISTS trg_requirement_finishes_project;
CREATE TRIGGER trg_requirement_finishes_project AFTER UPDATE OF status ON requirement
WHEN new.status IN ('done', 'cancelled')
BEGIN
  UPDATE project SET status = 'done'
   WHERE id = new.project_id AND status IN ('approved', 'in-progress')
     AND EXISTS (SELECT 1 FROM requirement r
                  WHERE r.project_id = new.project_id AND r.status = 'done')
     AND NOT EXISTS (SELECT 1 FROM requirement r
                      WHERE r.project_id = new.project_id AND r.status NOT IN ('done', 'cancelled'));
END;

-- ---- requirement: cancel, reopen and the live-child rule (see CANCELLED WORK in the header) ----
-- cancel guard 1: only a live requirement can be cancelled
DROP TRIGGER IF EXISTS trg_requirement_cancel_source;
CREATE TRIGGER trg_requirement_cancel_source BEFORE UPDATE OF status ON requirement
WHEN new.status = 'cancelled' AND old.status IN ('done', 'cancelled')
BEGIN
  SELECT RAISE(ABORT, CASE old.status
    WHEN 'done' THEN 'a done requirement cannot be cancelled: ' || new.id
    ELSE new.id || ' is already cancelled' END);
END;

-- cancel guard 2: a reason of 1 to 500 characters, written to guild_state key cancel for this
-- row (or, on a cascade, for the ancestor that is being cancelled)
DROP TRIGGER IF EXISTS trg_requirement_cancel_reason;
CREATE TRIGGER trg_requirement_cancel_reason BEFORE UPDATE OF status ON requirement
WHEN new.status = 'cancelled' AND old.status NOT IN ('done', 'cancelled')
 AND NOT EXISTS (SELECT 1 FROM v_cancel_request c
                  WHERE c.ok
                    AND (c.key = new.id
        OR c.key IN (SELECT p.id FROM project p WHERE p.id = new.project_id AND p.status = 'cancelled')
        OR c.key IN (SELECT g.id FROM project p JOIN goal g ON g.id = p.goal_id WHERE p.id = new.project_id AND g.status = 'cancelled')))
BEGIN
  SELECT RAISE(ABORT, 'cancel needs a reason of 1 to 500 characters: write guild_state key cancel first (' || new.id || ')');
END;

-- reopen guard: a cancelled requirement moves only to open
DROP TRIGGER IF EXISTS trg_requirement_reopen_word;
CREATE TRIGGER trg_requirement_reopen_word BEFORE UPDATE OF status ON requirement
WHEN old.status = 'cancelled' AND new.status NOT IN ('open', 'cancelled')
BEGIN
  SELECT RAISE(ABORT, 'a cancelled requirement moves only to open: ' || new.id);
END;

-- reopen guard: not while the project is cancelled or done. The message names the project to reopen first.
DROP TRIGGER IF EXISTS trg_requirement_reopen_parent;
CREATE TRIGGER trg_requirement_reopen_parent BEFORE UPDATE OF status ON requirement
WHEN old.status = 'cancelled' AND new.status = 'open'
 AND EXISTS (SELECT 1 FROM project p WHERE p.id = new.project_id AND p.status IN ('cancelled', 'done'))
BEGIN
  SELECT RAISE(ABORT, 'requirement ' || new.id || ' cannot be reopened: its project ' || new.project_id || ' is ' || (SELECT status FROM project WHERE id = new.project_id) || ', reopen the project first');
END;

-- a cancelled parent takes no live child: refused on insert and on a move
DROP TRIGGER IF EXISTS trg_requirement_live_child_insert;
CREATE TRIGGER trg_requirement_live_child_insert BEFORE INSERT ON requirement
WHEN new.status NOT IN ('done', 'cancelled')
 AND EXISTS (SELECT 1 FROM project p WHERE p.id = new.project_id AND p.status = 'cancelled')
BEGIN
  SELECT RAISE(ABORT, 'requirement ' || new.id || ' cannot be ' || new.status || ': its project ' || new.project_id || ' is cancelled, reopen the project first');
END;

DROP TRIGGER IF EXISTS trg_requirement_live_child_move;
CREATE TRIGGER trg_requirement_live_child_move BEFORE UPDATE OF status, project_id ON requirement
WHEN new.status NOT IN ('done', 'cancelled')
 AND EXISTS (SELECT 1 FROM project p WHERE p.id = new.project_id AND p.status = 'cancelled')
BEGIN
  SELECT RAISE(ABORT, 'requirement ' || new.id || ' cannot be ' || new.status || ': its project ' || new.project_id || ' is cancelled, reopen the project first');
END;

-- reopened requirement: the roll-up check runs once, so it ends done (a plan is done and the
-- rest are cancelled) or open. It reopens no plan.
DROP TRIGGER IF EXISTS trg_requirement_reopened;
CREATE TRIGGER trg_requirement_reopened AFTER UPDATE OF status ON requirement
WHEN old.status = 'cancelled' AND new.status = 'open'
BEGIN
  UPDATE requirement SET status = 'done'
   WHERE id = new.id AND status = 'open'
     AND EXISTS (SELECT 1 FROM plan p WHERE p.requirement_id = new.id AND p.status = 'done')
     AND NOT EXISTS (SELECT 1 FROM plan p
                      WHERE p.requirement_id = new.id AND p.status NOT IN ('done', 'cancelled'));
END;

-- a requirement cancelled: cancel what is below it, write the `cancelled` event after the `moved` event
-- (declared before trg_requirement_moved, so it fires after it), then delete the reason if this row was
-- the one the caller named
DROP TRIGGER IF EXISTS trg_requirement_cancelled;
CREATE TRIGGER trg_requirement_cancelled AFTER UPDATE OF status ON requirement
WHEN new.status = 'cancelled' AND old.status IS NOT 'cancelled'
BEGIN
  UPDATE plan SET status = 'cancelled' WHERE requirement_id = new.id AND status NOT IN ('done', 'cancelled');
  UPDATE issue SET status = 'wontfix' WHERE requirement_id = new.id AND status IN ('open', 'in-progress');
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  SELECT strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
         COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
         'cancelled', 'requirement', new.id,
         CASE WHEN c.key = new.id
              THEN json_object('reason', c.reason, 'from', old.status,
                           'cascaded', json(json_patch('{}', json_object(
                 'plans', NULLIF((SELECT COUNT(*) FROM event e
                                      WHERE e.id > (SELECT MAX(m.id) FROM event m
                                                     WHERE m.verb = 'moved' AND m.subject_type = 'requirement' AND m.subject_id = new.id)
                                        AND e.verb = 'cancelled' AND e.subject_type = 'plan'
                                        AND json_extract(e.payload, '$.by') = new.id), 0),
                 'issues', NULLIF((SELECT COUNT(*) FROM event e
                                      WHERE e.id > (SELECT MAX(m.id) FROM event m
                                                     WHERE m.verb = 'moved' AND m.subject_type = 'requirement' AND m.subject_id = new.id)
                                        AND e.verb = 'closed' AND e.subject_type = 'issue'
                                        AND json_extract(e.payload, '$.by') = new.id), 0)))))
              ELSE json_object('reason', c.reason, 'from', old.status, 'by', c.key) END
    FROM v_cancel_request c;
  DELETE FROM guild_state
   WHERE key = 'cancel'
     AND json_extract(CASE WHEN json_valid(value) THEN value END, '$.key') = new.id;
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
-- A plan may be cancelled from any project, approved or not.
-- STATUS LIST: the project statuses that may build are named here
WHEN old.status = 'open' AND new.status NOT IN ('open', 'cancelled')
 AND NOT EXISTS (SELECT 1 FROM requirement r JOIN project p ON p.id = r.project_id
                  WHERE r.id = new.requirement_id
                    AND p.status IN ('approved', 'in-progress'))
BEGIN
  SELECT RAISE(ABORT, 'the project of this plan is not approved');
END;

-- roll-up: a plan starting starts its requirement (a cancelled requirement is never moved)
DROP TRIGGER IF EXISTS trg_plan_starts_requirement;
CREATE TRIGGER trg_plan_starts_requirement AFTER UPDATE OF status ON plan
WHEN new.status = 'in-progress'
BEGIN
  UPDATE requirement SET status = 'in-progress'
   WHERE id = new.requirement_id AND status = 'open';
END;

-- roll-up: the last plan of a requirement finishing or being cancelled finishes the requirement
-- when at least one plan is done and every plan is done or cancelled. A cancelled requirement is
-- never moved, and plans that are all cancelled finish nothing.
DROP TRIGGER IF EXISTS trg_plan_finishes_requirement;
CREATE TRIGGER trg_plan_finishes_requirement AFTER UPDATE OF status ON plan
WHEN new.status IN ('done', 'cancelled')
BEGIN
  UPDATE requirement SET status = 'done'
   WHERE id = new.requirement_id AND status IN ('open', 'in-progress')
     AND EXISTS (SELECT 1 FROM plan p
                  WHERE p.requirement_id = new.requirement_id AND p.status = 'done')
     AND NOT EXISTS (SELECT 1 FROM plan p
                      WHERE p.requirement_id = new.requirement_id AND p.status NOT IN ('done', 'cancelled'));
END;

-- ---- plan: cancel, reopen and the live-child rule (see CANCELLED WORK in the header) ----
-- cancel guard 1: only a live plan can be cancelled
DROP TRIGGER IF EXISTS trg_plan_cancel_source;
CREATE TRIGGER trg_plan_cancel_source BEFORE UPDATE OF status ON plan
WHEN new.status = 'cancelled' AND old.status IN ('done', 'cancelled')
BEGIN
  SELECT RAISE(ABORT, CASE old.status
    WHEN 'done' THEN 'a done plan cannot be cancelled: ' || new.id
    ELSE new.id || ' is already cancelled' END);
END;

-- cancel guard 2: a reason of 1 to 500 characters, written to guild_state key cancel for this
-- row (or, on a cascade, for the ancestor that is being cancelled)
DROP TRIGGER IF EXISTS trg_plan_cancel_reason;
CREATE TRIGGER trg_plan_cancel_reason BEFORE UPDATE OF status ON plan
WHEN new.status = 'cancelled' AND old.status NOT IN ('done', 'cancelled')
 AND NOT EXISTS (SELECT 1 FROM v_cancel_request c
                  WHERE c.ok
                    AND (c.key = new.id
        OR c.key IN (SELECT r.id FROM requirement r WHERE r.id = new.requirement_id AND r.status = 'cancelled')
        OR c.key IN (SELECT p.id FROM requirement r JOIN project p ON p.id = r.project_id WHERE r.id = new.requirement_id AND p.status = 'cancelled')
        OR c.key IN (SELECT g.id FROM requirement r JOIN project p ON p.id = r.project_id JOIN goal g ON g.id = p.goal_id WHERE r.id = new.requirement_id AND g.status = 'cancelled')))
BEGIN
  SELECT RAISE(ABORT, 'cancel needs a reason of 1 to 500 characters: write guild_state key cancel first (' || new.id || ')');
END;

-- reopen guard: a cancelled plan moves only to open
DROP TRIGGER IF EXISTS trg_plan_reopen_word;
CREATE TRIGGER trg_plan_reopen_word BEFORE UPDATE OF status ON plan
WHEN old.status = 'cancelled' AND new.status NOT IN ('open', 'cancelled')
BEGIN
  SELECT RAISE(ABORT, 'a cancelled plan moves only to open: ' || new.id);
END;

-- reopen guard: not while the requirement is cancelled or done. The message names the requirement to reopen first.
DROP TRIGGER IF EXISTS trg_plan_reopen_parent;
CREATE TRIGGER trg_plan_reopen_parent BEFORE UPDATE OF status ON plan
WHEN old.status = 'cancelled' AND new.status = 'open'
 AND EXISTS (SELECT 1 FROM requirement r WHERE r.id = new.requirement_id AND r.status IN ('cancelled', 'done'))
BEGIN
  SELECT RAISE(ABORT, 'plan ' || new.id || ' cannot be reopened: its requirement ' || new.requirement_id || ' is ' || (SELECT status FROM requirement WHERE id = new.requirement_id) || ', reopen the requirement first');
END;

-- a cancelled parent takes no live child: refused on insert and on a move
DROP TRIGGER IF EXISTS trg_plan_live_child_insert;
CREATE TRIGGER trg_plan_live_child_insert BEFORE INSERT ON plan
WHEN new.status NOT IN ('done', 'cancelled')
 AND EXISTS (SELECT 1 FROM requirement r JOIN project p ON p.id = r.project_id
                  WHERE r.id = new.requirement_id AND (r.status = 'cancelled' OR p.status = 'cancelled'))
BEGIN
  SELECT RAISE(ABORT, 'plan ' || new.id || ' cannot be ' || new.status || ': '
    || CASE WHEN (SELECT status FROM requirement WHERE id = new.requirement_id) = 'cancelled'
            THEN 'its requirement ' || new.requirement_id || ' is cancelled, reopen the requirement first'
            ELSE 'its project ' || (SELECT project_id FROM requirement WHERE id = new.requirement_id)
                 || ' is cancelled, reopen the project first' END);
END;

DROP TRIGGER IF EXISTS trg_plan_live_child_move;
CREATE TRIGGER trg_plan_live_child_move BEFORE UPDATE OF status, requirement_id ON plan
WHEN new.status NOT IN ('done', 'cancelled')
 AND EXISTS (SELECT 1 FROM requirement r JOIN project p ON p.id = r.project_id
                  WHERE r.id = new.requirement_id AND (r.status = 'cancelled' OR p.status = 'cancelled'))
BEGIN
  SELECT RAISE(ABORT, 'plan ' || new.id || ' cannot be ' || new.status || ': '
    || CASE WHEN (SELECT status FROM requirement WHERE id = new.requirement_id) = 'cancelled'
            THEN 'its requirement ' || new.requirement_id || ' is cancelled, reopen the requirement first'
            ELSE 'its project ' || (SELECT project_id FROM requirement WHERE id = new.requirement_id)
                 || ' is cancelled, reopen the project first' END);
END;

-- reopened plan: no claim, no start, no finish
DROP TRIGGER IF EXISTS trg_plan_reopened;
CREATE TRIGGER trg_plan_reopened AFTER UPDATE OF status ON plan
WHEN old.status = 'cancelled' AND new.status = 'open'
BEGIN
  UPDATE plan SET claimed_by = NULL, started_at = NULL, finished_at = NULL WHERE id = new.id;
END;

-- a cancelled dependency still blocks: the plan cannot start while a plan it depends on, or a
-- project its project depends on, is cancelled. Readiness stays a view (v_plans_ready)
DROP TRIGGER IF EXISTS trg_plan_cancelled_dependency;
CREATE TRIGGER trg_plan_cancelled_dependency BEFORE UPDATE OF status ON plan
WHEN new.status = 'in-progress' AND old.status IS NOT 'in-progress'
 AND EXISTS (SELECT 1 FROM v_unfinished_deps u
              WHERE u.dep_status = 'cancelled'
                AND ((u.level = 'plan' AND u.id = new.id)
                     OR (u.level = 'project'
                         AND u.id = (SELECT r.project_id FROM requirement r WHERE r.id = new.requirement_id))))
BEGIN
  SELECT RAISE(ABORT, 'plan ' || new.id || ' cannot start: a dependency of it is cancelled ('
    || (SELECT group_concat(u.depends_on, ',') FROM v_unfinished_deps u
         WHERE u.dep_status = 'cancelled'
           AND ((u.level = 'plan' AND u.id = new.id)
                OR (u.level = 'project'
                    AND u.id = (SELECT r.project_id FROM requirement r WHERE r.id = new.requirement_id))))
    || '), remove the dependency or reopen it');
END;

-- a plan cancelled: cancel what is below it, write the `cancelled` event after the `moved` event
-- (declared before trg_plan_moved, so it fires after it), then delete the reason if this row was
-- the one the caller named
DROP TRIGGER IF EXISTS trg_plan_cancelled;
CREATE TRIGGER trg_plan_cancelled AFTER UPDATE OF status ON plan
WHEN new.status = 'cancelled' AND old.status IS NOT 'cancelled'
BEGIN
  UPDATE issue SET status = 'wontfix' WHERE plan_id = new.id AND status IN ('open', 'in-progress');
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  SELECT strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
         COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
         'cancelled', 'plan', new.id,
         CASE WHEN c.key = new.id
              THEN json_object('reason', c.reason, 'from', old.status,
                           'cascaded', json(json_patch('{}', json_object(
                 'issues', NULLIF((SELECT COUNT(*) FROM event e
                                      WHERE e.id > (SELECT MAX(m.id) FROM event m
                                                     WHERE m.verb = 'moved' AND m.subject_type = 'plan' AND m.subject_id = new.id)
                                        AND e.verb = 'closed' AND e.subject_type = 'issue'
                                        AND json_extract(e.payload, '$.by') = new.id), 0)))))
              ELSE json_object('reason', c.reason, 'from', old.status, 'by', c.key) END
    FROM v_cancel_request c;
  DELETE FROM guild_state
   WHERE key = 'cancel'
     AND json_extract(CASE WHEN json_valid(value) THEN value END, '$.key') = new.id;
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

-- ---- issue: close with a reason, reopen, and work that is cancelled (see CANCELLED WORK) ----
-- close, the local equivalent of Kumiai's close_issue. The caller writes the request, then moves
-- the issue:
--   INSERT OR REPLACE INTO guild_state (key, value)
--   VALUES ('close', json_object('key', '<ISSUE-ID>', 'reason', CAST(x'<hex>' AS TEXT)))
--   UPDATE issue SET status = 'wontfix' WHERE id = '<ISSUE-ID>'
-- While a close request names the issue, any status update of it must be a valid close. A reason
-- is 1 to 500 characters after trimming and holds no NUL character (v_request_reason). A refused
-- close leaves the request behind, so the caller deletes it in the same script:
--   DELETE FROM guild_state WHERE key = 'close'
-- With no request, a move to `wontfix` stays possible and its `closed` event has no reason.
-- A cancel moves the issues of the cancelled work to `wontfix` with no request of its own, so the
-- guards step aside for it: a stale request row (a refused close or reopen the caller did not
-- delete) must never abort a later cancel. The update is "inside a cancel" when it moves an open or
-- in-progress issue to `wontfix`, the issue is on cancelled work (v_issue_cancelled_row) and a valid
-- cancel request waits (v_cancel_request) or the upgrade marker close-on-upgrade is set. The guards
-- that can meet such an update (a close without a reason, a reopen of an open issue) carry that test
-- as `AND NOT (...)`. The other guards cannot: they act on another move (a close source that is not
-- open, a close or reopen word that is not `wontfix`, a reopen of a done issue).
DROP TRIGGER IF EXISTS trg_issue_close_reason;
CREATE TRIGGER trg_issue_close_reason BEFORE UPDATE OF status ON issue
WHEN EXISTS (SELECT 1 FROM v_close_request c WHERE c.key = new.id)
 AND NOT EXISTS (SELECT 1 FROM v_close_request c WHERE c.key = new.id AND c.ok)
 AND NOT (old.status IN ('open', 'in-progress') AND new.status = 'wontfix'
          AND EXISTS (SELECT 1 FROM v_issue_cancelled_row w WHERE w.issue_id = new.id)
          AND (EXISTS (SELECT 1 FROM v_cancel_request c WHERE c.ok)
               OR EXISTS (SELECT 1 FROM guild_state WHERE key = 'close-on-upgrade')))
BEGIN
  SELECT RAISE(ABORT, 'close needs a reason of 1 to 500 characters: write guild_state key close first (' || new.id || ')');
END;

DROP TRIGGER IF EXISTS trg_issue_close_source;
CREATE TRIGGER trg_issue_close_source BEFORE UPDATE OF status ON issue
WHEN EXISTS (SELECT 1 FROM v_close_request c WHERE c.key = new.id)
 AND old.status NOT IN ('open', 'in-progress')
BEGIN
  SELECT RAISE(ABORT, new.id || ' is ' || old.status || ': only an open or in-progress issue can be closed');
END;

DROP TRIGGER IF EXISTS trg_issue_close_word;
CREATE TRIGGER trg_issue_close_word BEFORE UPDATE OF status ON issue
WHEN EXISTS (SELECT 1 FROM v_close_request c WHERE c.key = new.id)
 AND old.status IN ('open', 'in-progress') AND new.status <> 'wontfix'
BEGIN
  SELECT RAISE(ABORT, 'a close moves an issue to wontfix: ' || new.id);
END;

-- reopen, the local equivalent of Kumiai's reopen_issue. The caller writes the request, then moves
-- the issue, and deletes the request when the board refused:
--   INSERT OR REPLACE INTO guild_state (key, value) VALUES ('reopen', json_object('key', '<ISSUE-ID>'))
--   UPDATE issue SET status = 'open' WHERE id = '<ISSUE-ID>'
--   DELETE FROM guild_state WHERE key = 'reopen'
-- While a reopen request names the issue, the update must be a reopen of a `done` or `wontfix`
-- issue to `open`, so an ordinary move of an open or in-progress issue is never mistaken for one.
DROP TRIGGER IF EXISTS trg_issue_reopen_source;
CREATE TRIGGER trg_issue_reopen_source BEFORE UPDATE OF status ON issue
WHEN EXISTS (SELECT 1 FROM v_reopen_request r WHERE r.key = new.id)
 AND old.status NOT IN ('done', 'wontfix')
 AND NOT (old.status IN ('open', 'in-progress') AND new.status = 'wontfix'
          AND EXISTS (SELECT 1 FROM v_issue_cancelled_row w WHERE w.issue_id = new.id)
          AND (EXISTS (SELECT 1 FROM v_cancel_request c WHERE c.ok)
               OR EXISTS (SELECT 1 FROM guild_state WHERE key = 'close-on-upgrade')))
BEGIN
  SELECT RAISE(ABORT, new.id || ' is ' || old.status || ': only a done or wontfix issue can be reopened');
END;

DROP TRIGGER IF EXISTS trg_issue_reopen_word;
CREATE TRIGGER trg_issue_reopen_word BEFORE UPDATE OF status ON issue
WHEN EXISTS (SELECT 1 FROM v_reopen_request r WHERE r.key = new.id)
 AND old.status IN ('done', 'wontfix') AND new.status <> 'open'
BEGIN
  SELECT RAISE(ABORT, 'a reopen moves an issue to open: ' || new.id);
END;

-- A `done` or `wontfix` issue does not come back while its own plan, requirement or project is
-- cancelled, however it is moved. The message names the row to reopen first. An issue closed by a
-- cancel stays closed when the work is reopened: this is how it is taken back, after the work.
DROP TRIGGER IF EXISTS trg_issue_reopen_parent;
CREATE TRIGGER trg_issue_reopen_parent BEFORE UPDATE OF status ON issue
WHEN old.status IN ('done', 'wontfix') AND new.status IN ('open', 'in-progress')
 AND EXISTS (SELECT 1 FROM v_issue_cancelled_row w WHERE w.issue_id = new.id)
BEGIN
  SELECT RAISE(ABORT, 'issue ' || new.id || ' cannot be reopened: its '
    || (SELECT w.level FROM v_issue_cancelled_row w WHERE w.issue_id = new.id) || ' '
    || (SELECT w.row_id FROM v_issue_cancelled_row w WHERE w.issue_id = new.id) || ' is cancelled, reopen the '
    || (SELECT w.level FROM v_issue_cancelled_row w WHERE w.issue_id = new.id) || ' first');
END;

-- An issue moved to `wontfix` from `open` or `in-progress` gets one `closed` event after its
-- `moved` event (this trigger is declared before trg_issue_moved, so it fires after it). The
-- payload is {reason, from, via} plus `by` with `cancel`. SQL has no identity: the actor is the
-- label in guild_state key actor. Only this file writes the event.
--   * via `cancel`: the cancel of work closed the issue. A cancel request is waiting in
--     guild_state (key cancel, v_cancel_request) and the issue's own plan, requirement or project
--     is cancelled. `by` is the key the caller named, the row cancelled directly. `reason` is
--     '<KEY> was cancelled: <reason>' cut to 500 characters.
--   * via `cancel`, by the upgrade: guild_state key close-on-upgrade is set by
--     upgrade-13-to-14.sql around the one UPDATE that closes the issues already open on cancelled
--     work. The reason is built from v_issue_cancelled_row: '<KEY> was cancelled: <reason>' when
--     the latest `cancelled` event of the row has a reason, else '<KEY> is cancelled'. `by` is KEY.
--   * via `hand`: a close by hand with a reason. A close request is waiting in guild_state (key
--     close, v_close_request) and names this issue. `reason` is its reason. The trigger deletes the
--     request.
--   * via `hand`, no reason: any other move to `wontfix`, as `update_issue` allows on Kumiai.
-- A stale cancel request (a cancel that changed no row and was not deleted) would make a plain
-- move of an issue on cancelled work read as `cancel`: the caller deletes the request. A close
-- request is checked first, so a close by hand with a reason reads as `hand`, except inside a
-- cancel (the same test as the guards above): there a stale close request does not hide the cancel,
-- and the issue reads `cancel`. When the issue closes, the trigger deletes the `close` and `reopen`
-- requests that name it, so no stale request outlives the close.
DROP TRIGGER IF EXISTS trg_issue_closed;
CREATE TRIGGER trg_issue_closed AFTER UPDATE OF status ON issue
WHEN old.status IN ('open', 'in-progress') AND new.status = 'wontfix'
BEGIN
  INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
  VALUES (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
          COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator'),
          'closed', 'issue', new.id,
          CASE
            WHEN EXISTS (SELECT 1 FROM v_close_request c WHERE c.key = new.id AND c.ok)
             AND NOT (EXISTS (SELECT 1 FROM v_issue_cancelled_row w WHERE w.issue_id = new.id)
                      AND (EXISTS (SELECT 1 FROM v_cancel_request c WHERE c.ok)
                           OR EXISTS (SELECT 1 FROM guild_state WHERE key = 'close-on-upgrade')))
              THEN (SELECT json_object('reason', c.reason, 'from', old.status, 'via', 'hand')
                      FROM v_close_request c WHERE c.key = new.id)
            WHEN EXISTS (SELECT 1 FROM v_cancel_request c
                          WHERE c.ok AND EXISTS (SELECT 1 FROM v_issue_cancelled_row w WHERE w.issue_id = new.id))
              THEN (SELECT json_object('reason', substr(c.key || ' was cancelled: ' || c.reason, 1, 500),
                                       'from', old.status, 'via', 'cancel', 'by', c.key)
                      FROM v_cancel_request c)
            WHEN EXISTS (SELECT 1 FROM guild_state WHERE key = 'close-on-upgrade')
             AND EXISTS (SELECT 1 FROM v_issue_cancelled_row w WHERE w.issue_id = new.id)
              THEN (SELECT json_object('reason',
                                       CASE WHEN w.reason IS NOT NULL AND length(trim(w.reason)) > 0
                                            THEN substr(w.cancelled_key || ' was cancelled: ' || w.reason, 1, 500)
                                            ELSE w.cancelled_key || ' is cancelled' END,
                                       'from', old.status, 'via', 'cancel', 'by', w.cancelled_key)
                      FROM v_issue_cancelled_row w WHERE w.issue_id = new.id)
            ELSE json_object('from', old.status, 'via', 'hand')
          END);
  DELETE FROM guild_state
   WHERE key IN ('close', 'reopen')
     AND json_extract(CASE WHEN json_valid(value) THEN value END, '$.key') = new.id;
END;

-- A reopen deletes the request that named the issue (a refused reopen leaves it: the caller deletes it)
DROP TRIGGER IF EXISTS trg_issue_reopened;
CREATE TRIGGER trg_issue_reopened AFTER UPDATE OF status ON issue
WHEN old.status IN ('done', 'wontfix') AND new.status = 'open'
BEGIN
  DELETE FROM guild_state
   WHERE key = 'reopen'
     AND json_extract(CASE WHEN json_valid(value) THEN value END, '$.key') = new.id;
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
