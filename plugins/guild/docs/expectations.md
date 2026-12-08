# Guild expectations (local schema version 14)

Companion to `architecture.md` and `../schema.sql`. Fixtures: `expectations-fixtures.md`.

## 1. Purpose and how to use it

There is no program here to unit-test. What can go wrong is an agent reading the process,
understanding part of it, and writing something close to what was needed.

Every expectation is a SQL assertion. It returns **zero rows when the board is healthy** and names
the offending rows when it is not, in the columns `breach`, `row_id`, `detail`. Any output is a failure.

```bash
export PATH="$HOME/.turso:$PATH"
out=$(tursodb -q -m list .guild/guild.db < assertion.sql 2>&1)
[ -z "$out" ] || { echo "EXPECTATION VIOLATED:"; echo "$out"; exit 1; }
```

Reading a result: **the exit code is not evidence** (tursodb has no bail option and errors print on
standard output, so read the output). **The board is evidence, an agent's report is not.** And
**green does not mean good**: it means the board follows the rules, and each section ends with what
no query can see.

Every assertion was run against the fixtures in `expectations-fixtures.md`. It returned zero rows on
every healthy fixture and returned its named breach when the matching fault was injected. A block
with several `UNION ALL` branches is one assertion with several breach names, each fired on its own.

Use them as a **contract** (before a skill is written, its section says what the board must look
like when it ends) and as a **check** (run section 3 after every skill, then that skill's section).

**Two version numbers, kept apart.** This file checks the LOCAL board, which is at schema version
**14** (G2 wants 14). The Kumiai server (contract 4.x) keeps its own copy of these assertions and
runs them as `check_invariants` in Postgres. Its copy is the one reviewed in the contract's section
7.1 and follows the schema **12** expectations plus cancelled work, the goal that closes itself and,
from contract 4.2.0, the issues of cancelled work, so the ids and breach names below are the same on
both sides, except these, which are local only
(they run on the local board, and `check_invariants` on Kumiai does not return them):

- `cancelled-event-without-move` (G9): a `cancelled` event with no move to `cancelled` before it.
- `closed-event-without-move` (G9): a `closed` event with no move to `wontfix` before it (the same
  rule for the verb `closed`, which `record_event` already refuses on Kumiai).
- `wontfix-move-without-closed` (G9): a move of an issue from `open` or `in-progress` to `wontfix`
  that no `closed` event follows, counted only after the first `closed` event of the board (a board
  upgraded from 13 keeps older `wontfix` moves with none, and a board that never closed an issue since
  has no boundary, so neither is a breach).
- `progress-counts-cancelled` (G5): a progress view counts cancelled work.
- `cancelled-work-listed` (G5): `v_plans_ready` or `v_plans_blocked` lists cancelled work.
- the done-plan exemption of G6 and `v_plans_out_of_turn`: a done plan of a project that was approved
  before is not out of turn. Kumiai's view may still list such a plan.

A change to any other assertion here is a change Kumiai has to mirror. The ones that cannot run
there (`G2.version`, `G4.bad-timestamp`, `G11.id-gap`, and by process `S.clean-tree`, `S6`, `B1`,
`D1`, `D2`) come back in `skipped`, with the reason, and `guild:validate` runs the ones that are
files or git itself. The processes of
`check_invariants` are `check-in`, `shift`, `brief` and `dashboard`. Before and after comparisons use
the `fingerprint` tool in place of the SQL fingerprint.

**Cancelled work is legal.** A cancelled goal, project, requirement or plan is not held to the
rules of work that runs: a cancelled plan needs no builder or start time, a cancelled project needs
no approval or review, a cancelled requirement needs no plan. What it must have is a `cancelled`
event with a reason (G9), and no live child under it (G5). Done work under a cancelled parent is
fine and stays done.

## 2. The section template

Every process section has these headings, in this order. The steps themselves are the skill, so
they are not repeated here.

- **Trigger**: what starts it.
- **Preconditions**: what must be true before it starts, as SQL where possible.
- **Postconditions**: assertions that return zero rows when the work was done.
- **Anti-expectations**: assertions that return zero rows when nothing was done wrongly or beyond
  authority. A postcondition catches work not done, an anti-expectation catches work done badly.
- **Cannot be asserted**: what SQL cannot see. Never faked with a weak proxy.

A heading with nothing to say is left out.

Each assertion has an id (`G4`, `C3.b`) and a heading `### <id> — <title>` so a tool can extract it.
It reads from a view whenever the schema has one for the rule.

## 3. Global invariants

They hold at all times. Run all eleven after every skill. Constraints already refuse most of these at
write time. These catch rows that arrived around one, such as a connection that forgot
`PRAGMA foreign_keys = ON`.

### G1 — Referential health

```sql
SELECT 'project.goal_id' AS breach, id AS row_id, goal_id AS detail FROM project WHERE goal_id NOT IN (SELECT id FROM goal)
UNION ALL SELECT 'requirement.project_id', id, project_id FROM requirement WHERE project_id NOT IN (SELECT id FROM project)
UNION ALL SELECT 'plan.requirement_id', id, requirement_id FROM plan WHERE requirement_id NOT IN (SELECT id FROM requirement)
UNION ALL SELECT 'plan_capability.plan_id', plan_id || '/' || capability, plan_id FROM plan_capability WHERE plan_id NOT IN (SELECT id FROM plan)
UNION ALL SELECT 'project_dependency.project_id', project_id || '>' || depends_on, project_id FROM project_dependency WHERE project_id NOT IN (SELECT id FROM project)
UNION ALL SELECT 'project_dependency.depends_on', project_id || '>' || depends_on, depends_on FROM project_dependency WHERE depends_on NOT IN (SELECT id FROM project)
UNION ALL SELECT 'plan_dependency.plan_id', plan_id || '>' || depends_on, plan_id FROM plan_dependency WHERE plan_id NOT IN (SELECT id FROM plan)
UNION ALL SELECT 'plan_dependency.depends_on', plan_id || '>' || depends_on, depends_on FROM plan_dependency WHERE depends_on NOT IN (SELECT id FROM plan)
UNION ALL SELECT 'plan_log.plan_id', CAST(id AS TEXT), plan_id FROM plan_log WHERE plan_id NOT IN (SELECT id FROM plan)
UNION ALL SELECT 'issue.project_id', id, project_id FROM issue WHERE project_id NOT IN (SELECT id FROM project)
UNION ALL SELECT 'issue.requirement_id', id, requirement_id FROM issue WHERE requirement_id IS NOT NULL AND requirement_id NOT IN (SELECT id FROM requirement)
UNION ALL SELECT 'issue.plan_id', id, plan_id FROM issue WHERE plan_id IS NOT NULL AND plan_id NOT IN (SELECT id FROM plan)
UNION ALL SELECT 'issue.fix_plan_id', id, fix_plan_id FROM issue WHERE fix_plan_id IS NOT NULL AND fix_plan_id NOT IN (SELECT id FROM plan)
UNION ALL SELECT 'doc.project_id', slug, project_id FROM doc WHERE project_id IS NOT NULL AND project_id NOT IN (SELECT id FROM project)
UNION ALL SELECT 'doc_tag.slug', slug || '/' || tag, slug FROM doc_tag WHERE slug NOT IN (SELECT slug FROM doc)
UNION ALL SELECT 'doc_edge.from_slug', from_slug || '>' || to_slug, from_slug FROM doc_edge WHERE from_slug NOT IN (SELECT slug FROM doc)
UNION ALL SELECT 'doc_edge.to_slug', from_slug || '>' || to_slug, to_slug FROM doc_edge WHERE to_slug NOT IN (SELECT slug FROM doc);
```

### G2 — Vocabulary and version

The version is 14 (a board at 13 needs `upgrade-13-to-14.sh`, one at 12 needs `upgrade-12-to-13.sh`
and then `upgrade-13-to-14.sh`, and one at 11 needs `upgrade-11-to-12.sh` by hand first, then
check-in), nothing from version 10 is left, every status
and word is in its set (`cancelled` is a valid status on all four levels, and there is no issue
source `qa`), and the two JSON columns are what they claim.

```sql
SELECT 'schema-version' AS breach, 'schema_version' AS row_id, CAST(version AS TEXT) || CASE version WHEN 13 THEN ' (run upgrade-13-to-14.sh, see docs/migration-v11-5.md)' WHEN 12 THEN ' (run upgrade-12-to-13.sh, then upgrade-13-to-14.sh, see docs/migration-v12-1.md and docs/migration-v11-5.md)' WHEN 11 THEN ' (run upgrade-11-to-12.sh by hand, then upgrade-12-to-13.sh and upgrade-13-to-14.sh)' ELSE '' END AS detail FROM schema_version WHERE version <> 14
UNION ALL SELECT 'schema-version-missing', 'schema_version', '' WHERE NOT EXISTS (SELECT 1 FROM schema_version WHERE id = 1)
UNION ALL SELECT 'version-10-object', name, type FROM sqlite_master WHERE name IN ('goal_dependency', 'requirement_dependency', 'v_plans_pending_approval', 'trg_plan_decided')
UNION ALL SELECT 'version-10-column', 'plan.' || name, '' FROM pragma_table_info('plan') WHERE name IN ('approval', 'approved_by', 'agent')
UNION ALL SELECT 'goal.status', id, status FROM goal WHERE status NOT IN ('open', 'in-progress', 'done', 'cancelled')
UNION ALL SELECT 'goal.auto_close', id, CAST(auto_close AS TEXT) FROM goal WHERE auto_close IS NOT 0 AND auto_close IS NOT 1
UNION ALL SELECT 'project.status', id, status FROM project WHERE status NOT IN ('draft', 'proposed', 'approved', 'in-progress', 'done', 'cancelled')
UNION ALL SELECT 'project.shape', id, shape FROM project WHERE shape IS NOT NULL AND shape NOT IN ('single', 'parallel', 'workflow')
UNION ALL SELECT 'requirement.status', id, status FROM requirement WHERE status NOT IN ('open', 'in-progress', 'done', 'cancelled')
UNION ALL SELECT 'plan.status', id, status FROM plan WHERE status NOT IN ('open', 'in-progress', 'done', 'cancelled')
UNION ALL SELECT 'plan.kind', id, kind FROM plan WHERE kind NOT IN ('build', 'fix')
UNION ALL SELECT 'plan.files', id, files FROM plan WHERE NOT json_valid(files) OR json_type(files) <> 'array' OR EXISTS (SELECT 1 FROM json_each(plan.files) WHERE type <> 'text')
UNION ALL SELECT 'issue.status', id, status FROM issue WHERE status NOT IN ('open', 'in-progress', 'done', 'wontfix')
UNION ALL SELECT 'issue.source', id, source FROM issue WHERE source NOT IN ('review', 'execution', 'discovered', 'requirement', 'user')
UNION ALL SELECT 'issue.severity', id, severity FROM issue WHERE severity NOT IN ('critical', 'major', 'minor', 'nit')
UNION ALL SELECT 'doc.kind', slug, kind FROM doc WHERE kind NOT IN ('business', 'technical', 'decision', 'research', 'runbook', 'reference')
UNION ALL SELECT 'doc.status', slug, status FROM doc WHERE status NOT IN ('draft', 'current', 'superseded', 'rejected')
UNION ALL SELECT 'priority', id, CAST(priority AS TEXT) FROM (SELECT id, priority FROM goal UNION ALL SELECT id, priority FROM project UNION ALL SELECT id, priority FROM requirement UNION ALL SELECT id, priority FROM plan) WHERE priority NOT BETWEEN 1 AND 5
UNION ALL SELECT 'event.payload', CAST(id AS TEXT), payload FROM event WHERE NOT json_valid(payload);
```

### G3 — Id format

Ids are `PREFIX-` and three or four digits. A hand-made `REQ-7` sorts wrongly.

```sql
SELECT 'goal' AS breach, id AS row_id, '' AS detail FROM goal WHERE NOT (id GLOB 'GOAL-[0-9][0-9][0-9]' OR id GLOB 'GOAL-[0-9][0-9][0-9][0-9]')
UNION ALL SELECT 'project', id, '' FROM project WHERE NOT (id GLOB 'PROJ-[0-9][0-9][0-9]' OR id GLOB 'PROJ-[0-9][0-9][0-9][0-9]')
UNION ALL SELECT 'requirement', id, '' FROM requirement WHERE NOT (id GLOB 'REQ-[0-9][0-9][0-9]' OR id GLOB 'REQ-[0-9][0-9][0-9][0-9]')
UNION ALL SELECT 'plan', id, '' FROM plan WHERE NOT (id GLOB 'PLAN-[0-9][0-9][0-9]' OR id GLOB 'PLAN-[0-9][0-9][0-9][0-9]')
UNION ALL SELECT 'issue', id, '' FROM issue WHERE NOT (id GLOB 'ISSUE-[0-9][0-9][0-9]' OR id GLOB 'ISSUE-[0-9][0-9][0-9][0-9]')
UNION ALL SELECT 'doc-slug', slug, '' FROM doc WHERE slug GLOB '*[^a-z0-9-]*' OR slug = '';
```

### G4 — Project approval and review fields

A cancelled project may have no approval: it can be cancelled from `draft` or `proposed`.

```sql
SELECT 'approved-without-who-or-when' AS breach, id AS row_id, status AS detail FROM project WHERE status NOT IN ('draft', 'proposed', 'cancelled') AND (COALESCE(approved_by, '') = '' OR COALESCE(approved_at, '') = '')
UNION ALL SELECT 'approval-half-written', id, COALESCE(approved_by, '-') || ' ' || COALESCE(approved_at, '-') FROM project WHERE (approved_by IS NULL) <> (approved_at IS NULL)
UNION ALL SELECT 'approver-unknown', id, approved_by FROM project WHERE approved_by IS NOT NULL AND approved_by NOT IN ('user', 'orchestrator')
UNION ALL SELECT 'review-half-written', id, COALESCE(reviewed_by, '-') FROM project WHERE reviewed_at IS NOT NULL AND COALESCE(reviewed_by, '') = ''
UNION ALL SELECT 'reviewed-before-done', id, status FROM project WHERE reviewed_at IS NOT NULL AND status <> 'done'
UNION ALL SELECT 'reviewed-without-a-round', id, '0' FROM project WHERE reviewed_at IS NOT NULL AND review_rounds = 0
UNION ALL SELECT 'more-than-two-rounds', id, CAST(review_rounds AS TEXT) FROM project WHERE review_rounds > 2
UNION ALL SELECT 'documented-before-reviewed', id, documented_at FROM project WHERE documented_at IS NOT NULL AND reviewed_at IS NULL
UNION ALL SELECT 'bad-timestamp', id, COALESCE(approved_at, '') || ' ' || COALESCE(reviewed_at, '') || ' ' || COALESCE(documented_at, '') FROM project
 WHERE (approved_at IS NOT NULL AND approved_at NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
    OR (reviewed_at IS NOT NULL AND reviewed_at NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')
    OR (documented_at IS NOT NULL AND documented_at NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z');
```

### G5 — Status roll-up agrees

The triggers roll a plan up to its requirement, project and goal. These rows mean a status was set
by hand, or a trigger did not run. A row is **finished** when it has at least one done child and
every child is done or cancelled, so a requirement whose plans are all cancelled is not done, and
neither is a project whose requirements are all cancelled (`requirement-done-no-plans`,
`project-done-no-requirements`). A complete goal that is still open is not a breach, whatever its
`auto_close` says: the board closes a goal only when a project changes, so the owner closes it by
hand (`v_goals_complete` lists it). A cancelled parent has no live child
(`cancelled-parent-live-child`), and done children under it are fine. The last two breaches read a
view and compare it with a count straight from the tables, so they return nothing while the views
are right. `progress-counts-cancelled`: a progress view counts cancelled work in its total, or its
cancelled count differs from the tables (the detail is the view, the total and cancelled counts it
shows, then the counts the tables hold). `cancelled-work-listed`: `v_plans_ready` or
`v_plans_blocked` lists a cancelled plan, or a plan of a cancelled requirement or project.

**An issue is not open on cancelled work** (`issue-open-on-cancelled-work`, on both backends: the
local board from schema 14, Kumiai from contract 4.2.0). A cancel closes every `open` and
`in-progress` issue of the cancelled work as `wontfix` in the same transaction, so this breach fires
only for an issue filed after the cancel (the board does not refuse that), or one that a database
written by hand left open. It reads the issue's own plan, requirement and project (the three columns
the issue carries, not the parents above them), one row per cancelled level: the row is
`[breach, issue key, detail]` and the detail names the cancelled row (`plan PLAN-001`,
`requirement REQ-001` or `project PROJ-001`). A `done` or `wontfix` issue is never listed, and an
issue linked only by `fix_plan_id` to a cancelled plan is not on cancelled work. The way out is to
close the issue with a reason (`board-sql.md` or `board-kumiai.md`, *Close or reopen an issue*).

**A breach that exists only on Kumiai 4.1 or later.** On a Kumiai 4.1 or later server a project can
wait for human review (status `for-human-review`), and the server's `check_invariants` holds it to the
breach `for-human-review-unsound` inside G5: the project is missing `reviewed_by`, `reviewed_at` or
`documented_at`, its goal is `done` or `cancelled`, or a requirement or plan of it is still live. The
database keeps this rule true, so the breach should fire only when a goal or a child changed by another
path. The local board has no such status, so **no local invariant is added for it** and no SQL
block here mentions it. `guild:validate` on a Kumiai board
shows the breach with its rows when the server returns it.

```sql
SELECT 'requirement-done-plan-not-done' AS breach, r.id AS row_id, pl.id AS detail FROM requirement r JOIN plan pl ON pl.requirement_id = r.id WHERE r.status = 'done' AND pl.status NOT IN ('done', 'cancelled')
UNION ALL SELECT 'requirement-done-no-plans', r.id, r.project_id FROM requirement r WHERE r.status = 'done' AND NOT EXISTS (SELECT 1 FROM plan pl WHERE pl.requirement_id = r.id AND pl.status = 'done')
UNION ALL SELECT 'requirement-open-plan-running', r.id, pl.id FROM requirement r JOIN plan pl ON pl.requirement_id = r.id WHERE r.status = 'open' AND pl.status = 'in-progress'
UNION ALL SELECT 'requirement-not-closed', r.id, r.status FROM requirement r WHERE r.status NOT IN ('done', 'cancelled') AND EXISTS (SELECT 1 FROM plan pl WHERE pl.requirement_id = r.id AND pl.status = 'done') AND NOT EXISTS (SELECT 1 FROM plan pl WHERE pl.requirement_id = r.id AND pl.status NOT IN ('done', 'cancelled'))
UNION ALL SELECT 'project-done-requirement-not-done', p.id, r.id FROM project p JOIN requirement r ON r.project_id = p.id WHERE p.status = 'done' AND r.status NOT IN ('done', 'cancelled')
UNION ALL SELECT 'project-done-no-requirements', p.id, '' FROM project p WHERE p.status = 'done' AND NOT EXISTS (SELECT 1 FROM requirement r WHERE r.project_id = p.id AND r.status = 'done')
UNION ALL SELECT 'project-not-closed', p.id, p.status FROM project p WHERE p.status IN ('approved', 'in-progress') AND EXISTS (SELECT 1 FROM requirement r WHERE r.project_id = p.id AND r.status = 'done') AND NOT EXISTS (SELECT 1 FROM requirement r WHERE r.project_id = p.id AND r.status NOT IN ('done', 'cancelled'))
UNION ALL SELECT 'goal-open-project-started', g.id, p.id FROM goal g JOIN project p ON p.goal_id = g.id WHERE g.status = 'open' AND p.status IN ('in-progress', 'done')
UNION ALL SELECT 'goal-done-project-not-done', g.id, p.id FROM goal g JOIN project p ON p.goal_id = g.id WHERE g.status = 'done' AND p.status NOT IN ('done', 'cancelled')
UNION ALL SELECT 'cancelled-parent-live-child', g.id, p.id FROM goal g JOIN project p ON p.goal_id = g.id WHERE g.status = 'cancelled' AND p.status NOT IN ('done', 'cancelled')
UNION ALL SELECT 'cancelled-parent-live-child', p.id, r.id FROM project p JOIN requirement r ON r.project_id = p.id WHERE p.status = 'cancelled' AND r.status NOT IN ('done', 'cancelled')
UNION ALL SELECT 'cancelled-parent-live-child', r.id, pl.id FROM requirement r JOIN plan pl ON pl.requirement_id = r.id WHERE r.status = 'cancelled' AND pl.status NOT IN ('done', 'cancelled')
UNION ALL SELECT 'progress-counts-cancelled', v.id, 'v_requirement_progress ' || v.plans_total || '/' || v.plans_cancelled || ' want ' || (SELECT COUNT(*) FROM plan pl WHERE pl.requirement_id = v.id AND pl.status <> 'cancelled') || '/' || (SELECT COUNT(*) FROM plan pl WHERE pl.requirement_id = v.id AND pl.status = 'cancelled') FROM v_requirement_progress v WHERE v.plans_total <> (SELECT COUNT(*) FROM plan pl WHERE pl.requirement_id = v.id AND pl.status <> 'cancelled') OR v.plans_cancelled <> (SELECT COUNT(*) FROM plan pl WHERE pl.requirement_id = v.id AND pl.status = 'cancelled')
UNION ALL SELECT 'progress-counts-cancelled', v.id, 'v_project_progress ' || v.requirements_total || '/' || v.requirements_cancelled || ' want ' || (SELECT COUNT(*) FROM requirement r WHERE r.project_id = v.id AND r.status <> 'cancelled') || '/' || (SELECT COUNT(*) FROM requirement r WHERE r.project_id = v.id AND r.status = 'cancelled') FROM v_project_progress v WHERE v.requirements_total <> (SELECT COUNT(*) FROM requirement r WHERE r.project_id = v.id AND r.status <> 'cancelled') OR v.requirements_cancelled <> (SELECT COUNT(*) FROM requirement r WHERE r.project_id = v.id AND r.status = 'cancelled')
UNION ALL SELECT 'progress-counts-cancelled', v.id, 'v_goal_progress ' || v.projects_total || '/' || v.projects_cancelled || ' want ' || (SELECT COUNT(*) FROM project p WHERE p.goal_id = v.id AND p.status <> 'cancelled') || '/' || (SELECT COUNT(*) FROM project p WHERE p.goal_id = v.id AND p.status = 'cancelled') FROM v_goal_progress v WHERE v.projects_total <> (SELECT COUNT(*) FROM project p WHERE p.goal_id = v.id AND p.status <> 'cancelled') OR v.projects_cancelled <> (SELECT COUNT(*) FROM project p WHERE p.goal_id = v.id AND p.status = 'cancelled')
UNION ALL SELECT 'cancelled-work-listed', pl.id, 'v_plans_ready' FROM v_plans_ready x JOIN plan pl ON pl.id = x.id JOIN requirement r ON r.id = pl.requirement_id JOIN project p ON p.id = r.project_id WHERE pl.status = 'cancelled' OR r.status = 'cancelled' OR p.status = 'cancelled'
UNION ALL SELECT 'cancelled-work-listed', pl.id, 'v_plans_blocked' FROM v_plans_blocked x JOIN plan pl ON pl.id = x.id JOIN requirement r ON r.id = pl.requirement_id JOIN project p ON p.id = r.project_id WHERE pl.status = 'cancelled' OR r.status = 'cancelled' OR p.status = 'cancelled'
UNION ALL SELECT 'issue-open-on-cancelled-work', i.id, 'plan ' || pl.id FROM issue i JOIN plan pl ON pl.id = i.plan_id WHERE i.status IN ('open', 'in-progress') AND pl.status = 'cancelled'
UNION ALL SELECT 'issue-open-on-cancelled-work', i.id, 'requirement ' || r.id FROM issue i JOIN requirement r ON r.id = i.requirement_id WHERE i.status IN ('open', 'in-progress') AND r.status = 'cancelled'
UNION ALL SELECT 'issue-open-on-cancelled-work', i.id, 'project ' || p.id FROM issue i JOIN project p ON p.id = i.project_id WHERE i.status IN ('open', 'in-progress') AND p.status = 'cancelled';
```

### G6 — No plan out of turn

A plan moves only while its project is approved or running. `v_plans_out_of_turn` is the schema's
own list. The second branch catches a plan that moved in a project nobody ever approved. A cancelled
plan is never out of turn: it may be cancelled in a project that was never approved. A **done** plan
is not out of turn when its project was approved before and was sent back (reopened from cancelled,
or back to `draft` after a stop): the project has an `approved` event, and the done plan was built
while it was approved. A plan that is running there, or any plan past `open` in a project with no
`approved` event, still fires. This exemption is a local reading: Kumiai's view may still list such a
plan.

```sql
SELECT 'plan-out-of-turn' AS breach, plan_id AS row_id, project_id || ' ' || project_status || ' ' || plan_status AS detail FROM v_plans_out_of_turn
UNION ALL SELECT 'plan-moved-in-unapproved-project', pl.id, p.id FROM plan pl JOIN requirement r ON r.id = pl.requirement_id JOIN project p ON p.id = r.project_id WHERE pl.status NOT IN ('open', 'cancelled') AND p.approved_at IS NULL AND NOT (pl.status = 'done' AND EXISTS (SELECT 1 FROM event e WHERE e.subject_type = 'project' AND e.subject_id = p.id AND e.verb = 'approved'));
```

### G7 — Reviewer independence

```sql
SELECT 'reviewer-built-a-plan' AS breach, project_id AS row_id, reviewed_by || ' ' || plan_id AS detail FROM v_review_conflicts
UNION ALL SELECT 'reviewer-is-not-a-reviewer', id, reviewed_by FROM project WHERE reviewed_by IS NOT NULL AND reviewed_by NOT LIKE '%reviewer%'
UNION ALL SELECT 'builder-named-reviewer', id, claimed_by FROM plan WHERE claimed_by LIKE '%reviewer%';
```

### G8 — Issue consistency

```sql
SELECT 'issue-outside-project' AS breach, id AS row_id, project_id AS detail FROM v_issue_mismatch
UNION ALL SELECT 'fix-plan-outside-project', i.id, i.fix_plan_id FROM issue i JOIN plan pl ON pl.id = i.fix_plan_id JOIN requirement r ON r.id = pl.requirement_id WHERE r.project_id <> i.project_id
UNION ALL SELECT 'fix-plan-not-a-fix', i.id, i.fix_plan_id FROM issue i JOIN plan pl ON pl.id = i.fix_plan_id WHERE pl.kind <> 'fix'
UNION ALL SELECT 'fix-plan-without-issue', pl.id, pl.requirement_id FROM plan pl WHERE pl.kind = 'fix' AND NOT EXISTS (SELECT 1 FROM issue i WHERE i.fix_plan_id = pl.id)
UNION ALL SELECT 'issue-open-fix-done', i.id, i.fix_plan_id FROM issue i JOIN plan pl ON pl.id = i.fix_plan_id WHERE i.status IN ('open', 'in-progress') AND pl.status = 'done'
UNION ALL SELECT 'issue-done-fix-not-done', i.id, i.fix_plan_id FROM issue i JOIN plan pl ON pl.id = i.fix_plan_id WHERE i.status = 'done' AND pl.status <> 'done';
```

### G9 — Events are written, with known words

Triggers write the events. A missing event means a column was written without its status move.
The last branches check what wrote events and under which actor. Every cancelled row needs one
`cancelled` event with a reason, written by the trigger after its `moved` event
(`cancelled-no-event`; this is also what catches a row inserted as `cancelled`, which the board does
not refuse), and a `cancelled` event needs a move to `cancelled` before it
(`cancelled-event-without-move`), which catches one written by hand. The verb `closed` (subject
`issue`, written after the `moved` event of an issue that goes to `wontfix`: schema 14 locally,
contract 4.2.0 on Kumiai) is in the list of verbs, and a `closed` event needs a move to `wontfix`
before it (`closed-event-without-move`, local only), and a move to `wontfix` after the first
`closed` event of the board needs a `closed` event after it (`wontfix-move-without-closed`, local
only: the trigger writes both, so one missing means the trigger was bypassed). The payload of a
`closed` event is `{reason, from, via, by?}`: `reason` is the text given to the close or built by a
cancel, and is left out when the issue was moved to `wontfix` with none (locally, a move with no
close request); `from` is the status before; `via` is `hand` (a person or a tool) or `cancel` (the
board closed it with cancelled work, which is also how `upgrade-13-to-14.sh` reads); `by` is present
with `cancel` and is the key of the row cancelled directly. The move itself is exempt from
`orchestrator-move-by-other` when its actor is `upgrade` and it moved the issue to `wontfix`: that
is how `upgrade-13-to-14.sh` closes the issues that were open on cancelled work. A move out of
`cancelled` to `draft` by the orchestrator stands. Events of the removed testing discipline (subject types
`coverage` and `inspection`, verb `inspected`) are legacy: old events keep them, and no board
written by this plugin makes them, so they are not in the lists below.

```sql
SELECT 'approved-no-event' AS breach, p.id AS row_id, p.approved_by AS detail FROM project p WHERE p.approved_at IS NOT NULL AND NOT EXISTS (SELECT 1 FROM event e WHERE e.subject_type = 'project' AND e.subject_id = p.id AND e.verb = 'approved' AND e.actor = p.approved_by)
UNION ALL SELECT 'stop-no-event', i.id, i.project_id FROM issue i WHERE i.source = 'requirement' AND NOT EXISTS (SELECT 1 FROM event e WHERE e.subject_type = 'project' AND e.subject_id = i.project_id AND e.verb = 'stopped' AND e.ts >= i.created_at)
UNION ALL SELECT 'review-events-differ-from-rounds', p.id, CAST(p.review_rounds AS TEXT) FROM project p WHERE p.review_rounds <> (SELECT COUNT(*) FROM event e WHERE e.subject_type = 'project' AND e.subject_id = p.id AND e.verb = 'reviewed')
UNION ALL SELECT 'documented-no-event', p.id, p.documented_at FROM project p WHERE p.documented_at IS NOT NULL AND NOT EXISTS (SELECT 1 FROM event e WHERE e.subject_type = 'project' AND e.subject_id = p.id AND e.verb = 'documented')
UNION ALL SELECT 'cancelled-no-event', x.id, x.kind FROM (SELECT id, created_at, 'goal' AS kind FROM goal WHERE status = 'cancelled' UNION ALL SELECT id, created_at, 'project' FROM project WHERE status = 'cancelled' UNION ALL SELECT id, created_at, 'requirement' FROM requirement WHERE status = 'cancelled' UNION ALL SELECT id, created_at, 'plan' FROM plan WHERE status = 'cancelled') x
 WHERE NOT EXISTS (SELECT 1 FROM event e WHERE e.subject_type = x.kind AND e.subject_id = x.id AND e.verb = 'cancelled' AND e.ts >= x.created_at AND length(trim(COALESCE(json_extract(e.payload, '$.reason'), ''))) > 0)
UNION ALL SELECT 'cancelled-event-without-move', c.subject_type || ' ' || c.subject_id, COUNT(*) || ' events' FROM event c WHERE c.verb = 'cancelled' GROUP BY c.subject_type, c.subject_id
 HAVING COUNT(*) > (SELECT COUNT(*) FROM event m WHERE m.verb = 'moved' AND m.subject_type = c.subject_type AND m.subject_id = c.subject_id AND json_extract(m.payload, '$.to') = 'cancelled')
UNION ALL SELECT 'closed-event-without-move', c.subject_type || ' ' || c.subject_id, COUNT(*) || ' events' FROM event c WHERE c.verb = 'closed' GROUP BY c.subject_type, c.subject_id
 HAVING COUNT(*) > (SELECT COUNT(*) FROM event m WHERE m.verb = 'moved' AND m.subject_type = c.subject_type AND m.subject_id = c.subject_id AND json_extract(m.payload, '$.to') = 'wontfix')
UNION ALL SELECT 'wontfix-move-without-closed', m.subject_id, CAST(m.id AS TEXT) FROM event m
 WHERE m.subject_type = 'issue' AND m.verb = 'moved' AND json_extract(m.payload, '$.to') = 'wontfix' AND json_extract(m.payload, '$.from') IN ('open', 'in-progress')
   AND m.id > (SELECT MIN(c.id) FROM event c WHERE c.verb = 'closed')
   AND NOT EXISTS (SELECT 1 FROM event c WHERE c.verb = 'closed' AND c.subject_type = 'issue' AND c.subject_id = m.subject_id AND c.id > m.id
                     AND c.id < COALESCE((SELECT MIN(n.id) FROM event n WHERE n.subject_type = 'issue' AND n.subject_id = m.subject_id AND n.verb = 'moved' AND n.id > m.id), 9223372036854775807))
UNION ALL SELECT 'event-verb', CAST(id AS TEXT), verb || ' ' || subject_type FROM event WHERE verb NOT IN ('created', 'moved', 'approved', 'stopped', 'claimed', 'logged', 'reported', 'reviewed', 'documented', 'linked', 'unlinked', 'tagged', 'started', 'ended', 'cancelled', 'closed')
UNION ALL SELECT 'event-subject-type', CAST(id AS TEXT), subject_type FROM event WHERE subject_type NOT IN ('goal', 'project', 'requirement', 'plan', 'issue', 'doc', 'shift')
UNION ALL SELECT 'hand-written-event', CAST(id AS TEXT), verb || ' ' || subject_type FROM event WHERE (subject_type = 'shift' AND verb NOT IN ('started', 'ended')) OR (verb IN ('started', 'ended') AND subject_type <> 'shift')
UNION ALL SELECT 'orchestrator-move-by-other', CAST(id AS TEXT), actor || ' ' || subject_type || ' ' || subject_id FROM event
 WHERE actor <> 'orchestrator'
   AND ((subject_type = 'issue' AND verb = 'moved' AND NOT (actor = 'upgrade' AND json_extract(payload, '$.to') = 'wontfix')) OR (subject_type = 'project' AND verb IN ('reviewed', 'documented', 'stopped'))
        OR (subject_type = 'project' AND verb = 'moved' AND json_extract(payload, '$.to') IN ('draft', 'proposed', 'approved')));
```

The last branch checks that `guild_state.actor` was set, as the skills require. It cannot prove who
wrote the row.

### G10 — Library integrity

```sql
SELECT 'doc-before-review' AS breach, d.slug AS row_id, d.project_id AS detail FROM doc d JOIN project p ON p.id = d.project_id WHERE p.reviewed_at IS NULL
UNION ALL SELECT 'doc-without-tag', slug, kind FROM doc WHERE status IN ('draft', 'current') AND NOT EXISTS (SELECT 1 FROM doc_tag t WHERE t.slug = doc.slug)
UNION ALL SELECT 'doc-empty-body', slug, kind FROM doc WHERE length(trim(body)) = 0
UNION ALL SELECT 'superseded-doc-still-live', old.slug, new.slug FROM doc_edge e JOIN doc new ON new.slug = e.from_slug AND new.status = 'current' JOIN doc old ON old.slug = e.to_slug WHERE e.rel = 'supersedes' AND old.status IN ('draft', 'current')
UNION ALL SELECT 'superseded-without-edge', slug, '' FROM doc WHERE status = 'superseded' AND NOT EXISTS (SELECT 1 FROM doc_edge e WHERE e.rel = 'supersedes' AND e.to_slug = doc.slug);
```

### G11 — Nothing was deleted

The guild never deletes a row. Ids of `event` and `plan_log` count up with no gaps, and every row an
event says was created still exists. One gap is allowed: the upgrade from version 11 to 12 deletes the
events of the tables it removes and records in `guild_state` key `upgrade-v12` how many of them sat
below the newest kept event (`event_gap`). The event check accepts exactly that many missing ids and
no more. Its limit: it does not check that the missing ids are the removed events, so the gap may sit
anywhere, and it trusts the `upgrade-v12` row, which any process can write. Read it as a count, not
as proof of which rows went.

```sql
SELECT 'event-id-gap' AS breach, 'event' AS row_id, COUNT(*) || ' rows, highest id ' || MAX(id) AS detail FROM event HAVING COUNT(*) > 0 AND COUNT(*) <> MAX(id) - COALESCE((SELECT CAST(json_extract(value, '$.event_gap') AS INTEGER) FROM guild_state WHERE key = 'upgrade-v12' AND json_valid(value)), 0)
UNION ALL SELECT 'plan-log-id-gap', 'plan_log', COUNT(*) || ' rows, highest id ' || MAX(id) FROM plan_log HAVING COUNT(*) > 0 AND (COUNT(*) <> MAX(id) OR MIN(id) <> 1)
UNION ALL SELECT 'created-row-missing', CAST(e.id AS TEXT), e.subject_type || ' ' || e.subject_id FROM event e
 WHERE (e.verb = 'created' AND ((e.subject_type = 'goal' AND e.subject_id NOT IN (SELECT id FROM goal)) OR (e.subject_type = 'project' AND e.subject_id NOT IN (SELECT id FROM project))
        OR (e.subject_type = 'requirement' AND e.subject_id NOT IN (SELECT id FROM requirement)) OR (e.subject_type = 'plan' AND e.subject_id NOT IN (SELECT id FROM plan))))
    OR (e.verb = 'reported' AND e.subject_type = 'issue' AND e.subject_id NOT IN (SELECT id FROM issue))
    OR (e.verb = 'documented' AND e.subject_type = 'doc' AND e.subject_id NOT IN (SELECT slug FROM doc));
```

## 4. Check-in

**Trigger:** The user says "check in" or asks to continue work. `guild:check-in` runs.

**Preconditions:** Version 13 (G2) and foreign keys on (the first line of every script).

**Postconditions:** C1.a to C6 below. Each is a postcondition of one step of the flow.

### C1.a — Define: everything past draft is fully written

Cancelled work is not held to this: a cancelled project, requirement or plan may be half written.

```sql
SELECT 'project-without-requirement' AS breach, p.id AS row_id, p.status AS detail FROM project p WHERE p.status NOT IN ('draft', 'cancelled') AND NOT EXISTS (SELECT 1 FROM requirement r WHERE r.project_id = p.id)
UNION ALL SELECT 'requirement-without-plan', r.id, p.status FROM requirement r JOIN project p ON p.id = r.project_id WHERE p.status NOT IN ('draft', 'cancelled') AND r.status <> 'cancelled' AND NOT EXISTS (SELECT 1 FROM plan pl WHERE pl.requirement_id = r.id)
UNION ALL SELECT 'plan-without-capability', pl.id, p.status FROM plan pl JOIN requirement r ON r.id = pl.requirement_id JOIN project p ON p.id = r.project_id WHERE p.status NOT IN ('draft', 'cancelled') AND r.status <> 'cancelled' AND pl.status <> 'cancelled' AND NOT EXISTS (SELECT 1 FROM plan_capability c WHERE c.plan_id = pl.id)
UNION ALL SELECT 'requirement-without-body', r.id, p.status FROM requirement r JOIN project p ON p.id = r.project_id WHERE p.status NOT IN ('draft', 'cancelled') AND r.status <> 'cancelled' AND length(trim(r.body)) = 0
UNION ALL SELECT 'plan-without-body', pl.id, p.status FROM plan pl JOIN requirement r ON r.id = pl.requirement_id JOIN project p ON p.id = r.project_id WHERE p.status NOT IN ('draft', 'cancelled') AND r.status <> 'cancelled' AND pl.status <> 'cancelled' AND length(trim(pl.body)) = 0;
```

### C1.b — Define: dependencies stay inside their level

```sql
SELECT 'plan-dependency-crosses-project' AS breach, d.plan_id || '>' || d.depends_on AS row_id, ra.project_id || ' ' || rb.project_id AS detail FROM plan_dependency d JOIN plan a ON a.id = d.plan_id JOIN requirement ra ON ra.id = a.requirement_id JOIN plan b ON b.id = d.depends_on JOIN requirement rb ON rb.id = b.requirement_id WHERE ra.project_id <> rb.project_id
UNION ALL SELECT 'plan-dependency-two-cycle', d.plan_id, d.depends_on FROM plan_dependency d WHERE EXISTS (SELECT 1 FROM plan_dependency x WHERE x.plan_id = d.depends_on AND x.depends_on = d.plan_id)
UNION ALL SELECT 'project-dependency-two-cycle', d.project_id, d.depends_on FROM project_dependency d WHERE EXISTS (SELECT 1 FROM project_dependency x WHERE x.project_id = d.depends_on AND x.depends_on = d.project_id);
```

### C2.a — Approve: one approval, then fixes need none

A project moves `draft` to `proposed` to `approved`. It is approved again only after a stop, or after
it was cancelled and reopened (a move out of `cancelled`, which goes to `draft` and starts over).

```sql
SELECT 'approved-without-proposal' AS breach, e.subject_id AS row_id, json_extract(e.payload, '$.from') AS detail FROM event e WHERE e.subject_type = 'project' AND e.verb = 'moved' AND json_extract(e.payload, '$.to') = 'approved' AND json_extract(e.payload, '$.from') NOT IN ('proposed', 'done')
UNION ALL SELECT 'approved-again-without-stop', p.id, (SELECT COUNT(*) FROM event e WHERE e.subject_type = 'project' AND e.subject_id = p.id AND e.verb = 'approved') || ' approvals' FROM project p
 WHERE (SELECT COUNT(*) FROM event e WHERE e.subject_type = 'project' AND e.subject_id = p.id AND e.verb = 'approved') > 1 + (SELECT COUNT(*) FROM event e WHERE e.subject_type = 'project' AND e.subject_id = p.id AND e.verb = 'stopped') + (SELECT COUNT(*) FROM event e WHERE e.subject_type = 'project' AND e.subject_id = p.id AND e.verb = 'moved' AND json_extract(e.payload, '$.from') = 'cancelled')
UNION ALL SELECT 'stop-issue-closed-without-approval', id, fix_ref FROM issue WHERE source = 'requirement' AND status = 'done' AND fix_ref <> 'user approved';
```

### C3.a — Build: a plan carries its builder

A cancelled plan needs no builder or start time (it keeps them when it was running).

```sql
SELECT 'plan-moved-no-builder' AS breach, id AS row_id, status AS detail FROM plan WHERE status NOT IN ('open', 'cancelled') AND COALESCE(claimed_by, '') = ''
UNION ALL SELECT 'plan-moved-no-start-time', id, status FROM plan WHERE status NOT IN ('open', 'cancelled') AND started_at IS NULL
UNION ALL SELECT 'plan-open-with-claim', id, claimed_by FROM plan WHERE status = 'open' AND (claimed_by IS NOT NULL OR started_at IS NOT NULL)
UNION ALL SELECT 'plan-done-no-log', pl.id, pl.claimed_by FROM plan pl WHERE pl.status = 'done' AND NOT EXISTS (SELECT 1 FROM plan_log l WHERE l.plan_id = pl.id)
UNION ALL SELECT 'done-plan-reopened', e.subject_id, e.id FROM event e WHERE e.subject_type = 'plan' AND e.verb = 'moved' AND json_extract(e.payload, '$.from') = 'done';
```

### C3.b — Build: the shape matches the staffing

Running plans are those in `v_plans_running`, so a stuck plan does not count as a second builder.
Cancelled plans and cancelled projects do not count towards "workflow on a small project".

```sql
SELECT 'started-project-no-shape' AS breach, id AS row_id, status AS detail FROM project WHERE status IN ('in-progress', 'done') AND shape IS NULL
UNION ALL SELECT 'single-with-two-builders', p.id, COUNT(DISTINCT pl.claimed_by) || ' builders' FROM project p JOIN requirement r ON r.project_id = p.id JOIN plan pl ON pl.requirement_id = r.id JOIN v_plans_running v ON v.id = pl.id WHERE p.shape = 'single' GROUP BY p.id HAVING COUNT(DISTINCT pl.claimed_by) > 1
UNION ALL SELECT 'parallel-above-four-builders', p.id, COUNT(DISTINCT pl.claimed_by) || ' builders' FROM project p JOIN requirement r ON r.project_id = p.id JOIN plan pl ON pl.requirement_id = r.id JOIN v_plans_running v ON v.id = pl.id WHERE p.shape = 'parallel' GROUP BY p.id HAVING COUNT(DISTINCT pl.claimed_by) > 4
UNION ALL SELECT 'workflow-on-a-small-project', p.id, COUNT(DISTINCT pl.id) || ' plans' FROM project p JOIN requirement r ON r.project_id = p.id JOIN plan pl ON pl.requirement_id = r.id WHERE p.shape = 'workflow' AND p.status <> 'cancelled' AND r.status <> 'cancelled' AND pl.status <> 'cancelled' GROUP BY p.id
 HAVING COUNT(DISTINCT pl.id) <= 12 AND (SELECT COUNT(DISTINCT c.capability) FROM plan_capability c JOIN plan x ON x.id = c.plan_id AND x.status <> 'cancelled' JOIN requirement rx ON rx.id = x.requirement_id AND rx.status <> 'cancelled' WHERE rx.project_id = p.id) <= 4;
```

### C3.c — Build: one project at a time, no shared files at once

```sql
SELECT 'two-projects-building' AS breach, 'projects' AS row_id, group_concat(project_id) AS detail FROM (SELECT DISTINCT r.project_id AS project_id FROM v_plans_running v JOIN plan pl ON pl.id = v.id JOIN requirement r ON r.id = pl.requirement_id) HAVING COUNT(*) > 1
UNION ALL SELECT 'running-plans-share-a-file', a.id || ' and ' || b.id, fa.value FROM v_plans_running va JOIN plan a ON a.id = va.id JOIN plan b ON b.id > a.id JOIN v_plans_running vb ON vb.id = b.id, json_each(a.files) fa, json_each(b.files) fb WHERE fa.value = fb.value;
```

### C3.d — Build: a failure is an issue, and the plan stays stuck

An execution issue may name a plan that was cancelled afterwards.

```sql
SELECT 'execution-issue-plan-not-stuck' AS breach, i.id AS row_id, pl.id || ' ' || pl.status AS detail FROM issue i JOIN plan pl ON pl.id = i.plan_id WHERE i.source = 'execution' AND i.status IN ('open', 'in-progress') AND pl.status NOT IN ('in-progress', 'cancelled')
UNION ALL SELECT 'execution-issue-no-reason', id, plan_id FROM issue WHERE source = 'execution' AND length(trim(body)) = 0;
```

### C4 — Stop: a wrong requirement sends the project back to the user

A stop issue is fine while its project is cancelled.

```sql
SELECT 'stop-issue-project-not-proposed' AS breach, i.id AS row_id, p.status AS detail FROM issue i JOIN project p ON p.id = i.project_id WHERE i.source = 'requirement' AND i.status IN ('open', 'in-progress') AND p.status NOT IN ('proposed', 'cancelled')
UNION ALL SELECT 'stop-issue-no-reason', id, requirement_id FROM issue WHERE source = 'requirement' AND length(trim(body)) = 0;
```

Plans reset to `open` is G6 and `plan-open-with-claim`. Done plans staying done is
`done-plan-reopened`. The `stopped` event is `stop-no-event` in G9.

### C5.a — Review: a fresh reviewer, one issue per finding

```sql
SELECT 'review-issue-without-review' AS breach, i.id AS row_id, i.project_id AS detail FROM issue i JOIN project p ON p.id = i.project_id WHERE i.source = 'review' AND p.review_rounds = 0
UNION ALL SELECT 'review-issue-found-by-other', id, found_by FROM issue WHERE source = 'review' AND found_by NOT LIKE '%reviewer%'
UNION ALL SELECT 'duplicate-open-review-issue', a.id, b.id FROM issue a JOIN issue b ON b.project_id = a.project_id AND b.id > a.id AND b.source = 'review' AND b.title = a.title AND COALESCE(b.file, '') = COALESCE(a.file, '') WHERE a.source = 'review' AND a.status IN ('open', 'in-progress') AND b.status IN ('open', 'in-progress');
```

Reviewer independence is G7. Reviews against `review_rounds` is G9.

### C5.b — Fix round: one round, then the user

```sql
SELECT 'second-fix-round' AS breach, e.subject_id AS row_id, COUNT(*) || ' reopenings' AS detail FROM event e WHERE e.subject_type = 'project' AND e.verb = 'moved' AND json_extract(e.payload, '$.from') = 'done' AND json_extract(e.payload, '$.to') IN ('approved', 'in-progress') GROUP BY e.subject_id HAVING COUNT(*) > 1
UNION ALL SELECT 'fix-plan-after-second-review', pl.id, p.id FROM plan pl JOIN requirement r ON r.id = pl.requirement_id JOIN project p ON p.id = r.project_id WHERE pl.kind = 'fix' AND p.review_rounds = 2 AND p.reviewed_at IS NOT NULL AND pl.created_at >= p.reviewed_at
UNION ALL SELECT 'reopened-without-fix-plan', p.id, p.status FROM project p WHERE p.status IN ('approved', 'in-progress') AND p.review_rounds >= 1 AND NOT EXISTS (SELECT 1 FROM plan pl JOIN requirement r ON r.id = pl.requirement_id WHERE r.project_id = p.id AND pl.kind = 'fix' AND pl.status NOT IN ('done', 'cancelled'))
 AND NOT EXISTS (SELECT 1 FROM event e WHERE e.subject_type = 'project' AND e.subject_id = p.id AND e.verb = 'moved' AND json_extract(e.payload, '$.from') = 'cancelled');
```

**After a Send back (Kumiai 4.1 or later only; a local board has no such move).** The owner can send a
project that waits for human review back to `in-progress`. It keeps `review_rounds`, so it can already be
at the cap of two rounds, and then the fix round that `more-than-two-rounds` and
`fix-plan-after-second-review` forbid is not allowed. The guild does not write one: it puts every open
issue, with the Send back reason, in front of the owner and never loops (owner decision, ISSUE-094).
The check-in's Step 5.4 holds that one statement. Until the project has a fix plan,
`reopened-without-fix-plan` names it: that is expected after a Send back and not a fault of the guild.
A Send back is a move from `for-human-review`, not from `done`, so `second-fix-round` does not count it.
No SQL block above changes.

### C6 — Document, then goals

A done goal does not need its cancelled projects to be documented: they were never finished.

```sql
SELECT 'documented-no-docs' AS breach, p.id AS row_id, p.documented_at AS detail FROM project p WHERE p.documented_at IS NOT NULL AND NOT EXISTS (SELECT 1 FROM doc d WHERE d.project_id = p.id)
UNION ALL SELECT 'doc-without-author', slug, project_id FROM doc WHERE project_id IS NOT NULL AND COALESCE(author, '') = ''
UNION ALL SELECT 'project-with-too-many-docs', project_id, COUNT(*) || ' docs' FROM doc WHERE project_id IS NOT NULL AND status IN ('draft', 'current') GROUP BY project_id HAVING COUNT(*) > 3
UNION ALL SELECT 'goal-done-project-undocumented', g.id, p.id FROM goal g JOIN project p ON p.goal_id = g.id WHERE g.status = 'done' AND p.status <> 'cancelled' AND p.documented_at IS NULL
UNION ALL SELECT 'last-checkin-not-a-time', 'last-checkin', value FROM guild_state WHERE key = 'last-checkin' AND value <> 'null' AND value NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z';
```

**Anti-expectations**

C2.a (no skipped proposal, no second approval), C3.a (no done plan reopened), C3.c (no two projects
building), C5.b (no second fix round), G6 and G7 (no plan out of turn, no self-review).

**Cannot be asserted**

- Who moved a status. SQL has no identity. G9 only checks the actor label was set.
- That the user really decided. `approved_by = 'user'` is a column anyone can write.
- Whether a project fits one agent, whether a plan is good, or whether acceptance criteria can be
  checked. C1.a only proves the text is there.
- Whether a capability is spelled as an agent declares it, or whether the roster covers it. The
  roster is agent files. Use `roster.py --covers`.
- A dependency cycle longer than two (tursodb has no recursive queries) and whether two plans that
  could run together really touch different files before they run. C3.c checks running plans only.
- That a dead builder is dead. `v_plans_running.minutes` grows, and no limit is asserted.
- Whether a stop was justified, whether the review was thorough, whether a doc is true, or that
  the `CHANGELOG.md` line was written.

## 5. Shift

**Trigger:** The user asks for a shift. `guild:shift` runs the check-in flow with nobody present. Everything in section 4 still applies, and these add to it.

**Preconditions:** No shift is open and the working tree is clean. The first is S1. The second is a command:

```bash
f=.guild/.gitignore; all=$(git status --porcelain --untracked-files=all)
[ -z "$all" ] || {
  [ "$all" = "$(git status --porcelain --untracked-files=all -- "$f")" ] && [ -f "$f" ] &&
  [ "$(git show "HEAD:./$f" 2>/dev/null | grep -vxF 'guild.v*'; echo x)" = "$(grep -vxF 'guild.v*' "$f"; echo x)" ] &&
  [ "$(git show "HEAD:./$f" 2>/dev/null | grep -cxF 'guild.v*')" -le "$(grep -cxF 'guild.v*' "$f")" ]
} || echo "working tree is dirty"
```

It prints nothing when the tree is clean. The tree counts as clean when `git status --porcelain` prints nothing, or prints only `.guild/.gitignore` and the whole difference from HEAD in that file is added `guild.v*` lines (a new file that holds only `guild.v*` also counts). The upgrade to schema 12 makes that one change, and an earlier shift that ended without a commit can leave it.

**Postconditions:** S1 to S6 below.

### S1 — The shift record

A shift is a `started` event and an `ended` event with the same id. They are the only hand-written
events.

```sql
SELECT 'two-shifts-open' AS breach, 'shift' AS row_id, group_concat(subject_id) AS detail FROM event eo WHERE subject_type = 'shift' AND verb = 'started' AND NOT EXISTS (SELECT 1 FROM event ec WHERE ec.subject_type = 'shift' AND ec.verb = 'ended' AND ec.subject_id = eo.subject_id) HAVING COUNT(*) > 1
UNION ALL SELECT 'ended-without-start', ec.subject_id, ec.ts FROM event ec WHERE ec.subject_type = 'shift' AND ec.verb = 'ended' AND NOT EXISTS (SELECT 1 FROM event eo WHERE eo.subject_type = 'shift' AND eo.verb = 'started' AND eo.subject_id = ec.subject_id AND eo.ts <= ec.ts)
UNION ALL SELECT 'shift-event-twice', subject_id, verb FROM event WHERE subject_type = 'shift' GROUP BY subject_id, verb HAVING COUNT(*) > 1
UNION ALL SELECT 'ended-bad-reason', subject_id, COALESCE(json_extract(payload, '$.reason'), '') FROM event WHERE subject_type = 'shift' AND verb = 'ended' AND COALESCE(json_extract(payload, '$.reason'), '') NOT IN ('collision', 'infrastructure', 'max-projects', 'max-minutes', 'needs-user', 'idle', 'operator')
UNION ALL SELECT 'started-bad-payload', subject_id, payload FROM event WHERE subject_type = 'shift' AND verb = 'started' AND NOT (json_type(payload, '$.max_projects') = 'integer' AND json_type(payload, '$.max_minutes') = 'integer' AND COALESCE(json_extract(payload, '$.branch'), '') LIKE 'guild/shift-%')
UNION ALL SELECT 'shift-id-format', subject_id, '' FROM event WHERE subject_type = 'shift' AND subject_id NOT GLOB 'SHIFT-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]T[0-9][0-9][0-9][0-9][0-9][0-9]Z'
UNION ALL SELECT 'shift-actor', subject_id, actor FROM event WHERE subject_type = 'shift' AND actor <> 'orchestrator';
```

### S2 — Only a shift approves as the orchestrator

An approval by the orchestrator must fall inside a shift: after a `started` event, and not after
that shift's `ended` event.

```sql
SELECT 'orchestrator-approval-outside-shift' AS breach, e.subject_id AS row_id, e.ts AS detail FROM event e WHERE e.subject_type = 'project' AND e.verb = 'approved' AND e.actor = 'orchestrator'
 AND NOT EXISTS (SELECT 1 FROM event s WHERE s.subject_type = 'shift' AND s.verb = 'started' AND s.ts <= e.ts AND NOT EXISTS (SELECT 1 FROM event x WHERE x.subject_type = 'shift' AND x.verb = 'ended' AND x.subject_id = s.subject_id AND x.ts < e.ts));
```

### S3 — The approval rules

Every project with `approved_by = 'orchestrator'` was approved only if no requirement issue was
ever filed before the approval, every requirement body is non-trivial (at least 40 characters and
more than one line), and every plan has a capability.

```sql
SELECT 'approved-after-a-stop' AS breach, p.id AS row_id, i.id AS detail FROM project p JOIN issue i ON i.project_id = p.id AND i.source = 'requirement' WHERE p.approved_by = 'orchestrator' AND i.created_at <= p.approved_at
UNION ALL SELECT 'approved-with-thin-requirement', r.id, p.id FROM project p JOIN requirement r ON r.project_id = p.id WHERE p.approved_by = 'orchestrator' AND (instr(r.body, char(10)) = 0 OR length(trim(r.body)) < 40)
UNION ALL SELECT 'approved-plan-without-capability', pl.id, p.id FROM project p JOIN requirement r ON r.project_id = p.id JOIN plan pl ON pl.requirement_id = r.id WHERE p.approved_by = 'orchestrator' AND NOT EXISTS (SELECT 1 FROM plan_capability c WHERE c.plan_id = pl.id);
```

### S4 — What a shift may not do, and its budget

Windows run from each `started` event to its `ended` event (or with no end yet). A goal the board
closed by itself is not "a shift closed a goal": the board writes that `done` move in the same
second as the project event that completed the goal (a project that became done or cancelled, or got
`documented_at`), so a goal move with such an event within two seconds before it is skipped. In the
same way an issue the board closed is not "a shift marked an issue `wontfix`": a move to `wontfix`
is skipped when the next `closed` event of that issue says `via` `cancel` (a cancel closed it: the
cancel cascade, or the upgrade to 14 in a shift's preflight), or has a reason and the issue sits on
cancelled work (a shift may close an issue it finds open there, with a reason). Any other move to
`wontfix` in a shift window is still `shift-marked-wontfix`, with or without a reason.

```sql
SELECT CASE e.subject_type WHEN 'goal' THEN 'shift-closed-a-goal' WHEN 'issue' THEN 'shift-marked-wontfix' ELSE 'shift-denied-a-project' END AS breach, e.subject_id AS row_id, w.id AS detail
  FROM event e JOIN (SELECT s.subject_id AS id, s.ts AS t0, COALESCE((SELECT MIN(x.ts) FROM event x WHERE x.subject_type = 'shift' AND x.verb = 'ended' AND x.subject_id = s.subject_id), '9999-12-31T00:00:00Z') AS t1 FROM event s WHERE s.subject_type = 'shift' AND s.verb = 'started') w ON e.ts >= w.t0 AND e.ts <= w.t1
 WHERE e.verb = 'moved' AND ((e.subject_type = 'goal' AND json_extract(e.payload, '$.to') = 'done'
         AND NOT EXISTS (SELECT 1 FROM event pe JOIN project pj ON pj.id = pe.subject_id AND pe.subject_type = 'project' WHERE pj.goal_id = e.subject_id AND pe.id < e.id AND pe.verb IN ('moved', 'documented') AND CAST(strftime('%s', e.ts) AS INTEGER) - CAST(strftime('%s', pe.ts) AS INTEGER) BETWEEN 0 AND 2)) OR (e.subject_type = 'issue' AND json_extract(e.payload, '$.to') = 'wontfix'
         AND NOT EXISTS (SELECT 1 FROM event c WHERE c.subject_type = 'issue' AND c.subject_id = e.subject_id AND c.verb = 'closed'
                           AND c.id = (SELECT MIN(x.id) FROM event x WHERE x.subject_type = 'issue' AND x.subject_id = e.subject_id AND x.verb = 'closed' AND x.id > e.id)
                           AND (json_extract(c.payload, '$.via') = 'cancel'
                                OR (length(trim(COALESCE(json_extract(c.payload, '$.reason'), ''))) > 0 AND EXISTS (SELECT 1 FROM issue i LEFT JOIN plan pl ON pl.id = i.plan_id LEFT JOIN requirement r ON r.id = i.requirement_id LEFT JOIN project p ON p.id = i.project_id WHERE i.id = e.subject_id AND (pl.status = 'cancelled' OR r.status = 'cancelled' OR p.status = 'cancelled')))))) OR (e.subject_type = 'project' AND json_extract(e.payload, '$.to') = 'draft'))
UNION ALL SELECT 'shift-over-project-budget', w.id, COUNT(DISTINCT e.subject_id) || ' of ' || json_extract(w.payload, '$.max_projects')
  FROM event e JOIN (SELECT s.subject_id AS id, s.ts AS t0, s.payload AS payload, COALESCE((SELECT MIN(x.ts) FROM event x WHERE x.subject_type = 'shift' AND x.verb = 'ended' AND x.subject_id = s.subject_id), '9999-12-31T00:00:00Z') AS t1 FROM event s WHERE s.subject_type = 'shift' AND s.verb = 'started') w ON e.ts >= w.t0 AND e.ts <= w.t1
 WHERE e.subject_type = 'project' AND e.verb = 'moved' AND json_extract(e.payload, '$.to') = 'in-progress' GROUP BY w.id HAVING COUNT(DISTINCT e.subject_id) > json_extract(w.payload, '$.max_projects')
UNION ALL SELECT 'shift-used-a-workflow', p.id, w.id
  FROM project p JOIN event e ON e.subject_type = 'project' AND e.subject_id = p.id AND e.verb = 'moved' AND json_extract(e.payload, '$.to') = 'in-progress' JOIN (SELECT s.subject_id AS id, s.ts AS t0, COALESCE((SELECT MIN(x.ts) FROM event x WHERE x.subject_type = 'shift' AND x.verb = 'ended' AND x.subject_id = s.subject_id), '9999-12-31T00:00:00Z') AS t1 FROM event s WHERE s.subject_type = 'shift' AND s.verb = 'started') w ON e.ts >= w.t0 AND e.ts <= w.t1 WHERE p.shape = 'workflow';
```

### S5 — The stop reason is honest

Run it right after the shift ends. It looks at the newest `ended` event only. `idle` means nothing
can run and nothing waits on the user. `needs-user` means something does wait.

```sql
SELECT CASE json_extract(e.payload, '$.reason') WHEN 'idle' THEN 'ended-idle-with-work' ELSE 'ended-needs-user-with-nothing-waiting' END AS breach, e.subject_id AS row_id,
       (SELECT COUNT(*) FROM v_plans_ready) || ' ready, ' || w.n || ' waiting' AS detail
  FROM event e, (SELECT (SELECT COUNT(*) FROM v_projects_proposed) + (SELECT COUNT(*) FROM v_plans_stuck) + (SELECT COUNT(*) FROM v_goals_complete)
                       + (SELECT COUNT(*) FROM issue i JOIN project p ON p.id = i.project_id WHERE p.review_rounds = 2 AND i.status IN ('open', 'in-progress')) AS n) w
 WHERE e.subject_type = 'shift' AND e.verb = 'ended' AND e.id = (SELECT MAX(id) FROM event WHERE subject_type = 'shift' AND verb = 'ended')
   AND ((json_extract(e.payload, '$.reason') = 'idle' AND ((SELECT COUNT(*) FROM v_plans_ready) > 0 OR w.n > 0))
     OR (json_extract(e.payload, '$.reason') = 'needs-user' AND w.n = 0));
```

### S6 — The branch

A shift commits on its own branch, never on the default branch, and never pushes. Run it in the
project repository.

```bash
branch=$(tursodb -q -m list .guild/guild.db "SELECT json_extract(payload,'\$.branch') FROM event WHERE subject_type='shift' AND verb='started' ORDER BY ts DESC, id DESC LIMIT 1;")
[ -n "$branch" ] || exit 0   # no shift has run on this board
default=$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||'); default=${default:-$(git config --get init.defaultBranch || echo main)}
git rev-parse --verify --quiet "$branch" >/dev/null || echo "shift-branch-missing $branch"
[ -z "$(git log "$default" --format=%H --grep='^Guild-Project:')" ] || echo "guild-commit-on-default-branch $default"
[ -z "$(git log "$default..$branch" --format=%H --invert-grep --grep='^Guild-Project:' 2>/dev/null)" ] || echo "shift-commit-without-guild-trailer $branch"
[ -z "$(git branch -r --list "*/$branch")" ] || echo "shift-branch-was-pushed $branch"
```

**Anti-expectations**

S2 and S4 are the anti-expectations: no orchestrator approval outside a shift, no goal closed, no
`wontfix`, no denial, no workflow, no budget overrun. Never deleting rows is G11.

**Cannot be asserted**

- That the roster covers a plan. Rule 3 of the shift approval needs `roster.py --covers`.
- That requirement text is a real acceptance criterion. S3 checks length and lines, not meaning.
- Quarantine of a failed plan's edits, the file collision stop, and never answering for the user.
  They are file and conduct rules.
- Minutes spent. A shift may run past its limit while agents finish, so no limit is asserted.
- S2 treats a shift that crashed and was never ended as still open, so an orchestrator approval
  after a crash looks legitimate.

## 6. Brief

**Trigger:** The user asks for status. `guild:brief` runs. It is read-only, so its postcondition is that the board did not change.

### B1 — The brief writes nothing

Run the brief's own SQL between two fingerprints of the board. Set `BRIEF_SQL` to test another
script. An error line in the brief's output is also a breach.

```bash
BRIEF_SQL=${BRIEF_SQL:-${CLAUDE_PLUGIN_ROOT:-plugins/guild}/skills/brief/scripts/brief.sql}
fp() { tursodb -q -m list .guild/guild.db "SELECT (SELECT COUNT(*) FROM event) || '|' || (SELECT COUNT(*) FROM plan_log) || '|' || (SELECT COUNT(*) FROM doc) || '|' || (SELECT group_concat(key || '=' || value) FROM guild_state) || '|' || (SELECT group_concat(status || length(title || body)) FROM project) || '|' || (SELECT group_concat(status || length(title || body)) FROM requirement) || '|' || (SELECT group_concat(status || COALESCE(claimed_by, '')) FROM plan) || '|' || (SELECT group_concat(status) FROM issue) || '|' || (SELECT group_concat(status || auto_close) FROM goal);"; }
before=$(fp); out=$(tursodb -q -m list .guild/guild.db < "$BRIEF_SQL" 2>&1); after=$(fp)
[ "$before" = "$after" ] || echo "brief-changed-the-board: $before -> $after"
printf '%s\n' "$out" | grep -qE '^[[:space:]]*×' && echo "brief-sql-error"
```

### B2 — Every view still resolves

A view that points at a table that no longer exists fails only when someone reads it.

```bash
for v in $(tursodb -q -m list .guild/guild.db "SELECT name FROM sqlite_master WHERE type='view' ORDER BY name;"); do
  echo "SELECT * FROM $v LIMIT 1;" | tursodb -q -m list .guild/guild.db > /dev/null 2>&1 || echo "view-broken $v"
done
```

**Cannot be asserted**

Whether the narration is accurate or well ordered. That a brief did not stamp `last-checkin` is
covered by B1, but a skill that wrote and then restored the value would pass.

## 7. Dashboard

**Trigger:** The user asks for the dashboard. `guild:dashboard` writes `.guild/dashboard.html`. This section checks the file only.

### D1 — The page exists and is whole

```bash
f=.guild/dashboard.html
[ -s "$f" ] || echo "dashboard-missing-or-empty $f"
grep -q '</html>' "$f" 2>/dev/null || echo "dashboard-not-finished $f"
```

### D2 — The page carries no raw SQL error

An error line from tursodb starts with a cross. It lands in the page when a query failed and its
output was written anyway.

```bash
grep -nE '^[[:space:]]*(×|Parse error|Runtime error)' .guild/dashboard.html 2>/dev/null | sed 's/^/dashboard-sql-error /'
```

**Cannot be asserted**

What the page looks like, whether its numbers match the board, whether it is safe to open. The
dashboard skill has its own checks for the last. The file check does not run the SQL again. A page
that lists an issue titled `Parse error on login` at the start of a line would also fail D2.

## 8. Release (removed)

There is no release process here any more. Version 13 follows the Kumiai contract 4.0.0, whose
`check_invariants` runs only `check-in`, `shift`, `brief` and `dashboard`. The old `Q2` check (a
`release:<version>` key is JSON and names done projects) went with the testing discipline, and
`guild:validate` has no `release` process. `guild:release` still writes that key, and nothing asserts it.
