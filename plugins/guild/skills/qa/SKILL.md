---
name: qa
description: >
  This skill should be used when the user wants quality assurance on the product
  itself — "QA the product", "QA the checkout flow", "run a QA pass", "build
  comprehensive e2e tests", "write regression tests", "test the running app",
  "what-if testing", or any request to empirically test the product and author
  end-to-end regression coverage. Seeds the guild's independent QA discipline:
  a qa-strategist maps the risk surface onto the board as coverage rows, then
  qa-testers run the app and author Playwright specs while filing defects as issue rows.
version: 6.0.0
user-invocable: true
allowed-tools: Bash(tursodb *), mcp__plugin_guild_kumiai__*, mcp__kumiai__*, mcp__claude_ai_kumiai__*
arguments:
  - name: scope
    description: "What to QA — 'product' for a full pass, or a named area/flow (e.g. 'checkout')"
    required: false
  - name: mode
    description: "'full' (default — plan + author) or 'cadence' (regression + focused exploratory pass)"
    required: false
---

# QA — independent quality discipline

Seed a QA pass onto the guild board. QA is a **discipline that produces work**, not a step in
the feature chain: the qa-strategist plans risk-based coverage, the qa-tester runs the actual
product and authors end-to-end regression specs, and any defect is filed back as an issue, with a
developer `fix` plan paired with a re-verify qa-tester plan that empirically confirms the fix.

**QA's two durable outputs are board rows.** The qa-strategist writes the risk map as `coverage`
rows; the tester files defects as `issue` rows with `source = 'qa'` and stamps the areas it
drove. That is what puts QA's work in `v_brief`, in the dashboard's Issues and Coverage views, and
in reach of a cadence.
`.guild/qa/` still holds the charter, the missions, the session logs and the regression
manifest — the thinking, not the records.

Three skills carry the detail; load what you need:
- `guild:warehouse` — how to write SQL against the board at all. **Load it first.**
- `guild:qa-mindset` — the discipline (pillars, what-if catalog, hybrid oracle)
- `guild:qa-artifacts` — which output is a row, which is prose, and the exact SQL for each

**Backend.** `backend:` in `.guild/config.yaml` — absent means `local`, and every SQL block here
is the local path. On `backend: kumiai` there is no SQL: load `guild:warehouse` →
`references/kumiai.md` (sections 0.1 to 0.6) and use the calls of **On Kumiai** at the end of this
page. Check `whoami` once: `contract` must start with `3.`.
`.guild/qa/` and the committed specs are files.

## Step 1 — is there a guild

```bash
export PATH="$HOME/.turso:$PATH"
DB=.guild/guild.db
[ -f .guild/config.yaml ] || echo "no guild here"
q() { printf '%s\n' "$1" | tursodb -q -m list "$DB"; }
```

`-m list`, always — the default `pretty` mode truncates long values with an ellipsis, and a
clipped requirement body is a QA pass planned against the wrong oracle.

Not found:
```
No guild found. Run /guild:check-in to initialize first.
```
Stop here.

## Step 2 — ensure the QA workspace

```bash
mkdir -p .guild/qa/missions .guild/qa/sessions
```

## Step 3 — scope and mode

- **scope** — `product` (a full pass) or a named area/flow. If absent, ask:
  `What should QA cover? ("product" for a full pass, or a flow like "checkout")`
- **mode** — `full` (default) or `cadence`.

## Step 4 — the QA project

A QA pass is **a project**, like any other work: the user approves it once, and the strategist's
plan, the tester missions and the fixes all run under it. Every issue and every plan hangs off a
requirement and a project, so QA needs both. One `Product QA & E2E Regression` requirement holds
the whole pass.

**The goal.** QA belongs to one standing goal, reused by every pass. Look for it first:

```sql
SELECT id, status FROM goal WHERE title = 'Product quality';
```

If it exists, use that id. If not, create it. A goal needs `success_criteria` a person can
check, and the standing goal's are the two things the QA tables already measure:

```sql
PRAGMA foreign_keys = ON;
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';

INSERT INTO goal (id, title, body, success_criteria, status, priority, created_at, updated_at)
SELECT 'GOAL-' || printf('%03d', COALESCE(MAX(CAST(substr(id, instr(id,'-')+1) AS INTEGER)), 0) + 1),
       'Product quality', '',
       'No open critical or major QA issue, and every area in coverage inspected within its interval',
       'open', 3,
       strftime('%Y-%m-%dT%H:%M:%SZ','now'), strftime('%Y-%m-%dT%H:%M:%SZ','now')
  FROM goal
RETURNING id, status;
```

Say in Step 6 that you created it. The user can close it like any goal, and QA is then seeded
under a new one.

**The project and its requirement.** Create the project `draft`, then its one requirement.
**Write the whole requirement in the one INSERT.** The body crosses as hex, because it contains
`#`, `|` and lines that could end in `;`. Full document text: `references/umbrella-body.md`.

```bash
hex=$(xxd -p < /tmp/qa-umbrella.md | tr -d '\n')       # never echo; never round-trip via $( )
```

```sql
INSERT INTO project (id, goal_id, title, body, status, priority, created_at, updated_at)
SELECT 'PROJ-' || printf('%03d', COALESCE(MAX(CAST(substr(id, instr(id,'-')+1) AS INTEGER)), 0) + 1),
       'GOAL-…', CAST(x'<hex-title>' AS TEXT), CAST(x'<hex-project-body>' AS TEXT), 'draft', 3,
       strftime('%Y-%m-%dT%H:%M:%SZ','now'), strftime('%Y-%m-%dT%H:%M:%SZ','now')
  FROM project
RETURNING id, status;

INSERT INTO requirement (id, project_id, title, body, status, priority, created_at, updated_at)
SELECT 'REQ-' || printf('%03d', COALESCE(MAX(CAST(substr(id, instr(id,'-')+1) AS INTEGER)), 0) + 1),
       'PROJ-…', 'Product QA & E2E Regression', CAST(x'<hex-body>' AS TEXT), 'open', 3,
       strftime('%Y-%m-%dT%H:%M:%SZ','now'), strftime('%Y-%m-%dT%H:%M:%SZ','now')
  FROM requirement
RETURNING id, status;
```

The project title is `QA: {scope}`. Its body says what the pass covers and, in one line, that the
strategist will add the tester missions and the testers will add fix plans, all under this one
requirement, so the user's approval covers them the way it covers any fix plan.

The requirement is created `open` and **moves by the triggers**: its first plan starting opens it
and its project. It is finished by its last plan.

## Step 5 — seed the qa-strategist plan

One plan, whole body in the one INSERT — there is no plan file to edit afterwards, and anything
you leave out stays out.

```sql
INSERT INTO plan (id, requirement_id, kind, title, body, files, priority, created_at, updated_at)
SELECT 'PLAN-' || printf('%03d', (SELECT COALESCE(MAX(CAST(substr(id, instr(id,'-')+1) AS INTEGER)),0)+1 FROM plan)),
       r.id, 'build', CAST(x'<hex-title>' AS TEXT), CAST(x'<hex-body>' AS TEXT), '[]', 2,
       strftime('%Y-%m-%dT%H:%M:%SZ','now'), strftime('%Y-%m-%dT%H:%M:%SZ','now')
  FROM requirement r WHERE r.id = 'REQ-004'
RETURNING id, status;
```

The `FROM requirement r WHERE r.id = …` **is** the referential check: a bad requirement id
returns zero rows and writes nothing, which matters because a failing statement does not stop
the script.

Declare the capability rather than pinning the agent — that is what lets the dispatcher match
and what makes a roster gap visible if the qa-strategist is ever missing:

```sql
INSERT INTO plan_capability (plan_id, capability)
SELECT pl.id, 'qa-planning' FROM plan pl WHERE pl.id = 'PLAN-042'
ON CONFLICT DO NOTHING;
```

Plan body:

```markdown
## Objective

Plan a {mode} QA pass for: {scope}. Map the risk surface onto the board as `coverage` rows,
write the charter, then write the qa-tester mission plans under this requirement.

## Context

- Project: {PROJ id}
- Requirement: {REQ id}
- Mode: {full | cadence}
- Scope: {product | named area}
- Existing risk surface: `SELECT id, area, risk, spec_path FROM coverage ORDER BY id`
  (upsert into it — never fork a new id for an area that already has one)
- Charter: .guild/qa/charter.md (create or update in place)

## Acceptance Criteria

- [ ] Oracle sources resolved (specs / board / code+app / user)
- [ ] One `coverage` row per quality area, with risk, spec path and reasoning
- [ ] Charter written with the quality definition and the oracle ledger
- [ ] qa-tester mission plans written, one after another, prioritized by what `v_coverage_due` returns
```

Then check the words you used are real, because an unknown capability inserts fine and matches
nobody, silently. **The check is not SQL** — the vocabulary is the agent files:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/roster.py" --covers qa-planning
```

At least one row back is the answer you want. No output means a roster gap: the project stays
`draft` at the first check-in that reaches it.

## Step 6 — confirm and offer to run

```
QA pass seeded.

  Goal:        GOAL-NNN — Product quality
  Project:     PROJ-NNN — QA: {scope}   (draft)
  Requirement: REQ-NNN — Product QA & E2E Regression
  Plan:        PLAN-NNN — QA strategy: {scope} (qa-planning)
  Mode: {full | cadence}

Check-in proposes the project and you approve it once. The qa-strategist then maps risk and
writes tester missions; testers run the app, author e2e specs, and file any defects as issues
with fix plans.

Run /guild:check-in to approve and execute now, or I can start it for you.
```

If they want to proceed immediately, hand off to `guild:check-in` — QA plans dispatch like any
other.

## How QA flows through the orchestrator

QA reuses all existing orchestration; nothing is special-cased.

1. `qa-strategist` runs → writes the `qa-tester` missions as `build` plans under the QA
   requirement, each with the capabilities `qa-execution` and `e2e`, **before it reports done**,
   so the requirement cannot close while its missions are still to come.
2. The orchestrator dispatches `qa-tester` plans **sequentially — one at a time, never in
   parallel.** Each tester drives its own dev server and Playwright instance, so concurrent
   testers collide on the same port. The roster says this too: `serial: true` on qa-tester.
   Honor it — nothing enforces it. The strategist also chains the missions with
   `plan_dependency`, so `v_plans_ready` offers one at a time.
3. Each tester runs the app, authors specs, files each defect as an `issue` row with
   `source = 'qa'`, stamps the areas it genuinely drove (`coverage.last_inspected_at`), and for
   every issue writes a **pair** of plans under the same requirement: a `fix` plan for
   `developer`, then a re-verify `build` plan for `qa-tester`. Wire the order explicitly:

   ```sql
   INSERT INTO plan_dependency (plan_id, depends_on)
   SELECT 'PLAN-051', 'PLAN-050'
    WHERE EXISTS (SELECT 1 FROM plan WHERE id = 'PLAN-051')
      AND EXISTS (SELECT 1 FROM plan WHERE id = 'PLAN-050')
   RETURNING plan_id || ' after ' || depends_on;
   ```

   These plans need no approval of their own: they serve the requirement the user approved with the
   project. When you see the fix plan, link it and move the issue in the same step, as
   `orchestrator` — the tester that filed the issue never moves it:

   ```sql
   UPDATE issue SET fix_plan_id = 'PLAN-050', status = 'in-progress'
    WHERE id = 'ISSUE-014' AND status = 'open'
   RETURNING id, status, fix_plan_id;
   ```
4. The re-verify qa-tester **is** the verification tail for QA fixes: it empirically confirms the
   fix, promotes the spec from `fixme` to passing, and **reports** `ISSUE-014 re-verified fixed`
   (or `ISSUE-014 still broken: …`). It does not close the issue — **you do**, as
   `orchestrator`, when the report says re-verified fixed, alongside recording the re-verify
   plan's result. **Do not close a QA issue just because its fix plan is done**: the re-verify is
   the proof.

   ```sql
   UPDATE issue SET status = 'done' WHERE id = 'ISSUE-014' AND status IN ('open', 'in-progress')
   RETURNING id, status;
   ```

   A report of `still broken` leaves the issue where it is; the failed re-verify follows the
   ordinary failure path (`guild:check-in` Step 4.4).

   QA fixes get no `test` plan: the e2e spec the tester committed is the test, and the re-verify
   plan promotes it. The finished QA project is reviewed and documented like any other.

After a pass, everything QA produced is one query away:

```sql
SELECT id, severity, status, found_by, fix_plan_id, title FROM v_open_issues WHERE source = 'qa';
SELECT id, risk, interval_days, days_since, spec_path, area FROM v_coverage_due;
SELECT fact, value FROM v_brief;
```

## Standing cadence — opt-in, per repository

QA can run on a schedule so quality is checked continuously, via `/schedule`. **Opt-in per
project**; it does not auto-arm, and a shift never starts one. Full setup and what a `cadence`
pass does differently (skips full re-planning, asks `v_coverage_due` what's due, and ending
with nothing due is success, not failure): `references/cadence.md`.

## Verify

Run `guild:validate` after seeding, and again after each plan closes. **Before every `qa-tester`
dispatch, check no tester is already running** — nothing in the database will stop a second
Playwright run, and this is the only guard there is:

```sql
SELECT id, claimed_by, minutes FROM v_plans_running WHERE claimed_by = 'qa-tester';
```

Any row back means wait. Also check that only areas actually exercised were stamped. Report every
failure with its rows.

## On Kumiai

Every SQL block above has a call. Use one tool prefix and the `kumiai.workspace` of the config. Each
write takes `actor` (`orchestrator` for this skill). The server numbers keys, so read them from the
result and never compute `MAX(n) + 1`. A `CONFLICT` is the zero rows of a guarded `UPDATE`.

| Step or block | Call |
|---|---|
| Step 1, the board exists | `whoami {}` (contract 3.x) |
| Step 4, the standing goal | `list {"type": "goal", "where": {"title": "Product quality"}}`, else `create_goal {title: "Product quality", body: "", success_criteria: "No open critical or major QA issue, and every area in coverage inspected within its interval", priority: 3}` |
| Step 4, the project | `create_project {goal, title: "QA: {scope}", body, priority: 3}` (it stays `draft`) |
| Step 4, the requirement | `create_requirement {project, title: "Product QA & E2E Regression", body: <umbrella-body.md>, priority: 3}` |
| Step 5, the strategist plan | `create_plan {requirement, kind: "build", title, body, files: [], priority: 2, capabilities: [{capability: "qa-planning"}]}` (one call writes the plan and its capability) |
| flow 2, chain the missions | `add_plan_dependency {plan: "PLAN-051", depends_on: "PLAN-050"}` |
| flow 3, link the fix plan | `update_issue {key: "ISSUE-014", expect_status: "open", status: "in-progress", fix_plan: "PLAN-050"}` |
| flow 4, close a QA issue | `update_issue {key: "ISSUE-014", expect_status: "in-progress", status: "done"}` (after the re-verify report) |
| after a pass | `read_view v_open_issues where {"source": "qa"}`, `read_view v_coverage_due`, `read_view v_brief` |
| Verify, a tester running | `read_view v_plans_running where {"claimed_by": "qa-tester"}` |

The tester and strategist agents do their own board writes with the tools of `guild:qa-artifacts`
**On Kumiai**, and never move a status. Never open `.guild/guild.db` on a Kumiai project.

## Rules

- **Never overwrite** the charter or the regression manifest — update in place.
- **Defects are `issue` rows** with `source = 'qa'`, not markdown. There is no `.guild/qa/ledger.md`.
- **The risk map is `coverage` rows**, not a charter table. One id per area, upserted.
- **IDs are derived in the INSERT** — `MAX(n) + 1` in the same statement, never a counter you
  keep, never a read-then-write.
- **Status is a column.** Move it with a guarded `UPDATE … WHERE status = <expected>
  RETURNING`; zero rows back means somebody already moved it, which is information.
- **Committed specs live in the repo's e2e dir**, never under `.guild/`.
- **Only stamp `last_inspected_at` for an area actually exercised.** The stamp is a claim, and a
  trigger fires on that column alone so re-saving risk or notes must not make a stale area read
  as fresh.
- **Don't bake in bugs** — suspect behavior is filed or asked, never asserted as correct (the
  hybrid oracle rule).
