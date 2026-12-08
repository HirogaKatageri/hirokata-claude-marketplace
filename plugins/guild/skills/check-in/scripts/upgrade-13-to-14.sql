-- =====================================================================================
-- guild: upgrade a LOCAL board from schema version 13 to version 14
-- =====================================================================================
-- Run only by skills/check-in/scripts/upgrade-13-to-14.sh, on a COPY of the board, never on
-- the live file. The runner has already checked the version, made the backup and copied the
-- board, and it has applied schema.sql to the copy (that recreates every view and trigger of
-- version 14 and leaves the version at 13: its seed row only writes a version when there is none).
-- After this file the runner verifies the copy and only then swaps it in.
--
-- Version 14 adds no table and no column, so nothing is rebuilt. What this file does, in order:
--   1. remembers the actor label and sets it to `upgrade`, so the events it writes say that the
--      upgrade did it and not a person.
--   2. records the upgrade in guild_state key `upgrade-v14` (JSON): from, to, at, backup and
--      issues_closed (how many issues it closed).
--   3. closes every issue that is `open` or `in-progress` and whose own project, requirement or
--      plan is already `cancelled` (the view v_issue_cancelled_row lists them), in ONE statement,
--      as `wontfix`. The trigger trg_issue_closed writes a `moved` and then a `closed` event for
--      each, with `via` `cancel` and a reason that names the cancelled row and, when its latest
--      `cancelled` event has one, the reason of that event. It words them that way while
--      guild_state key `close-on-upgrade` exists, which this file sets just before the statement
--      and deletes just after it. The issue keeps its fix plan and `fix_ref`. An issue that is
--      `done` or `wontfix`, one linked only by `fix_plan_id` to a cancelled plan, and one on a
--      project that is `done` under a cancelled goal are not touched. No goal, project,
--      requirement or plan moves.
--   4. restores the actor label.
--   5. sets the version to 14.
--
-- A board with no such issue gets no event and no issue moves: only the record, the version and
-- the actor label round trip are written.
-- Do not put a `;` at the end of a comment line: tursodb ends a statement there.
-- =====================================================================================

PRAGMA foreign_keys = ON;

-- ---- 1. the actor label --------------------------------------------------------------
INSERT OR REPLACE INTO guild_state (key, value)
SELECT 'actor-before-upgrade', COALESCE((SELECT value FROM guild_state WHERE key = 'actor'), 'orchestrator');
INSERT OR REPLACE INTO guild_state (key, value) VALUES ('actor', 'upgrade');

-- ---- 2. the record of the upgrade ---------------------------------------------------
INSERT OR REPLACE INTO guild_state (key, value)
SELECT 'upgrade-v14',
       json_object('from', 13, 'to', 14,
                   'at', strftime('%Y-%m-%dT%H:%M:%SZ', 'now'),
                   'backup', '.guild/guild.v13.db',
                   'issues_closed', (SELECT COUNT(*) FROM issue
                                      WHERE status IN ('open', 'in-progress')
                                        AND id IN (SELECT issue_id FROM v_issue_cancelled_row)));

-- ---- 3. the issues on cancelled work ------------------------------------------------
INSERT OR REPLACE INTO guild_state (key, value) VALUES ('close-on-upgrade', '1');
UPDATE issue SET status = 'wontfix'
 WHERE status IN ('open', 'in-progress')
   AND id IN (SELECT issue_id FROM v_issue_cancelled_row);
DELETE FROM guild_state WHERE key = 'close-on-upgrade';

-- ---- 4. the actor label back --------------------------------------------------------
INSERT OR REPLACE INTO guild_state (key, value)
SELECT 'actor', value FROM guild_state WHERE key = 'actor-before-upgrade';
DELETE FROM guild_state WHERE key = 'actor-before-upgrade';

-- ---- 5. the version -----------------------------------------------------------------
UPDATE schema_version SET version = 14,
       applied_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
 WHERE id = 1;
