---
name: qa-artifacts
description: >
  Pre-loaded QA artifact reference for the qa-strategist and qa-tester agents. Says
  which QA output is a DATABASE ROW (defects in the `issue` table with source 'qa',
  quality areas in the `coverage` table) and which stays prose under `.guild/qa/`
  (charter, missions, session logs, regression manifest) — with the exact SQL and file
  format for each. Load this skill before writing any QA artifact or filing any QA
  defect. Trigger phrases include "qa artifacts", "qa charter", "qa mission", "file a
  bug", "qa issue", "coverage area", "coverage row", "regression manifest", "qa session
  log".
version: 6.0.0
allowed-tools: Bash(tursodb *), mcp__plugin_guild_kumiai__*, mcp__kumiai__*, mcp__claude_ai_kumiai__*
---

# QA Artifacts — What Is a Row, What Is Prose

QA produces four kinds of output, and **two of them are database rows**. That is the whole
point of this skill: a defect written into a markdown file is invisible to `v_brief`, to the
dashboard's Issues view, to `v_open_issues`, and to every human who looks at the board — so the
record has to live where the board can see it. The care you put into *describing* the defect
does not change. Only where it lands.

**Load `guild:warehouse` before writing any of the SQL below.** Every free-text value on this
page — an issue title, a repro, a coverage note — crosses as `CAST(x'<hex>' AS TEXT)`, because a
repro step ending in `;` at end of line tears the statement in half.

**Backend.** `backend:` in `.guild/config.yaml`, absent means `local`, and the SQL on this page is
the local path. On `backend: kumiai` use **On Kumiai** at the end of the two row sections below.

| Output | Lives in | Written by |
|--------|----------|------------|
| **A defect** | the `issue` table, `source = 'qa'` | qa-tester |
| **A quality area + its risk + its spec** | the `coverage` table | qa-strategist plans, qa-tester stamps |
| Quality definition, oracle ledger | `.guild/qa/charter.md` | qa-strategist |
| A mission (scope, journeys, what-if matrix) | `.guild/qa/missions/MISSION-{slug}.md` | qa-strategist |
| A session log (what was run, what happened) | `.guild/qa/sessions/SESSION-{slug}-{date}.md` | qa-tester |
| The committed-spec index | `.guild/qa/regression.md` | qa-tester |

**There is no `.guild/qa/ledger.md`.** Defects are issue rows.

`.guild/qa/` remains **evergreen** — like the `doc` and `coverage` tables, these files outlive any
one board. Nothing in the guild deletes them, and nothing deletes the rows either; a fresh
board is a fresh database file and `.guild/qa/` carries straight across. Committed test specs do
NOT live here; they live in the project's real e2e dir and run in CI.

```
.guild/qa/
  charter.md            # qa-strategist: what quality means + where the oracle comes from
  missions/             # qa-strategist: one MISSION-{slug}.md per quality area
  sessions/             # tester: one SESSION-{slug}-{date}.md per run
  regression.md         # tester: index of committed specs in the repo
```

---

## Defects are rows — the `issue` table

Every defect a QA pass finds is an `issue` row with `source = 'qa'`, **always tied to a project**.
A QA defect belongs to the QA pass's project (`project_id` of the plan you are running), because
that project is where its fix and re-verify plans will live. Name the product requirement the
defect violates in the body and the repro, and leave `requirement_id` for the QA requirement or
`NULL`.

Free text goes in as hex. Write the two long values to files first, so their content never
passes through the shell at all:

```bash
export PATH="$HOME/.turso:$PATH"
hex() { xxd -p < "$1" | tr -d '\n'; }        # or: LC_ALL=C od -An -v -tx1 < "$1" | tr -d ' \n'
T=$(hex /tmp/issue-title); B=$(hex /tmp/issue-body)
```

```sql
PRAGMA foreign_keys = ON;

INSERT INTO issue (id, project_id, requirement_id, plan_id, source, severity, title, body,
                   file, line, found_by, created_at, updated_at)
SELECT (SELECT 'ISSUE-' || printf('%03d',
               COALESCE(MAX(CAST(substr(id, instr(id,'-')+1) AS INTEGER)),0)+1) FROM issue),
       r.project_id, r.id, pl.id, 'qa', 'major',
       CAST(x'<T>' AS TEXT), CAST(x'<B>' AS TEXT),
       NULL, NULL, 'qa-tester',
       strftime('%Y-%m-%dT%H:%M:%SZ','now'), strftime('%Y-%m-%dT%H:%M:%SZ','now')
  FROM plan pl JOIN requirement r ON r.id = pl.requirement_id
 WHERE pl.id = 'PLAN-031'
RETURNING id, severity, status;
```

Selecting from the plan you are running means a wrong plan id inserts nothing, and keeps the
issue under the plan's own project.

`RETURNING id` is how you learn the `ISSUE-NNN` — there is no other way, and the id is derived
inside the same statement so two writers filing at once cannot collide.

| Column | Holds | Notes |
|--------|-------|-------|
| `title` | one line, the defect stated as an observable fact | required. Not "checkout bug" — what is *wrong* |
| `severity` | `critical` \| `major` \| `minor` | **critical** = crash / data loss / money or security impact; **major** = wrong result or broken flow; **minor** = unlikely or cosmetic. The database also accepts `nit`, but **a QA defect is not a nit** — leave nits to reviewers |
| `body` | numbered repro steps, then **Expected** and **Actual**, then area, mission, session, oracle source, diagnosis, spec status | the single most valuable field. Multi-line is fine — that is what the hex transport is for. The repro goes first, because it decides whether the issue gets fixed |
| `source` | `qa` | always, for a QA pass. Never `execution` (that marks a plan stuck) and never `review` |
| `plan_id` | the plan you are running | it ties the issue to the mission that found it |
| `requirement_id` | the QA requirement, or `NULL` | must be under the same project as the issue, or `v_issue_mismatch` lists it. A QA pass finds defects outside any product requirement's scope all the time. Do not invent a requirement to have something to point at |
| `file`, `line` | where the fault shows, when one place does | `NULL` otherwise |
| `found_by` | `qa-tester` (or `'user'`) | who observed it. It is also what the creation event is attributed to, so set it honestly |

Worked example of what those two files hold:

```
title: Checkout accepts quantity 0 and places an order for nothing

body:   1. Add any item to the cart
        2. Set the quantity field to 0
        3. Press Checkout
        Expected: the quantity is rejected before payment (REQ-003 'quantity must be >= 1')
        Actual:   the order is placed, total $0.00, confirmation email sent

        Area: Checkout · Mission: MISSION-checkout · Session: SESSION-checkout-2026-08-14
        Oracle: REQ-003 acceptance criteria.
        The client-side guard exists but the server route does not re-check, so any client
        that skips the form (or a replayed request) reaches the payment step with qty 0.
        Committed as a skipped spec: e2e/checkout/quantity.spec.ts::rejects qty 0 (test.fixme).
```

**Write the whole report in the one INSERT.** Nothing rewrites `title` or `body` afterwards;
anything you leave out stays out.

**The pairing rules** — an issue gets a `fix` plan for `developer` and a re-verify plan for
`qa-tester`, written in that order under the same requirement and chained with `plan_dependency`
(the re-verify depends on the fix). The re-verify plan's title and body cite `ISSUE-NNN`. Their
capabilities are `implement` for the fix, `qa-execution` and `e2e` for the re-verify. They need no
approval of their own: they serve the requirement the user approved with the project.

**Filing is yours; every move after it is the orchestrator's.** A QA agent writes the `issue` row
and the two plans, and stops there. When the orchestrator sees the fix plan it links it and
moves the issue, and when the re-verify tester reports `ISSUE-014 re-verified fixed` it closes
it — both as `orchestrator` (`guild:qa` §"How QA flows", `guild:check-in` Step 4.4). A QA agent
that runs either statement below is breaking the rule that only the orchestrator moves an issue:

```sql
-- the orchestrator, once the fix plan exists
UPDATE issue SET fix_plan_id = 'PLAN-051', status = 'in-progress'
 WHERE id = 'ISSUE-014' AND status = 'open'
RETURNING id, status, fix_plan_id;

-- the orchestrator, once the re-verify tester has REPORTED it empirically confirmed
UPDATE issue SET status = 'done'
 WHERE id = 'ISSUE-014' AND status IN ('open', 'in-progress')
RETURNING id, status;
```

Guard on the status you expect and always `RETURNING`. Zero rows back means somebody already
moved it — information, not an error. Never set `updated_at` yourself; a trigger stamps it.

Read them back with the view, never by re-deriving "which issues are open":

```sql
SELECT id, severity, status, found_by, fix_plan_id, title FROM v_open_issues WHERE source = 'qa';
```

---

**On Kumiai**, a defect is one call, `source` `qa`, always with its `project` (the QA project of the
plan you are running). `project` is required and `requirement` and `plan` must sit under it:

```text
create_issue {"workspace": "<ws>", "actor": "qa-tester", "source": "qa", "severity": "major",
              "project": "PROJ-009", "requirement": "REQ-031", "plan": "PLAN-050",
              "found_by": "qa-tester", "file": "src/routes/checkout/+page.svelte", "line": 18,
              "title": "<title>", "body": "<what happened, the repro, expected against actual>"}
read_view {"workspace": "<ws>", "view": "v_open_issues", "where": {"source": "qa"}}
```

The orchestrator moves it, with `update_issue {key, expect_status, status, fix_plan}`
(`guild:qa` **On Kumiai**). A QA agent never calls `update_issue`.

---

## Quality areas are rows — the `coverage` table

The `coverage` table is the **risk map and the coverage matrix**, which is why neither is a
markdown table in the charter. One row per quality area, upserted:

```sql
INSERT INTO coverage (id, area, risk, spec_path, notes)
VALUES ('checkout', 'Checkout flow', 'high', 'e2e/checkout/place-order.spec.ts',
        CAST(x'<hex-notes>' AS TEXT))
ON CONFLICT(id) DO UPDATE SET
  area      = excluded.area,
  risk      = excluded.risk,
  spec_path = excluded.spec_path,
  notes     = excluded.notes
RETURNING id, risk, spec_path;
```

| Column | Holds |
|--------|-------|
| `id` | the key you retype: letters, digits, `.`, `_`, `-`. `checkout`, `auth`, `cart-persistence` |
| `area` | the human name, any text. Required |
| `risk` | `high` \| `medium` \| `low` — `likelihood of failure × cost of failure`. Defaults to `medium` |
| `spec_path` | the committed e2e spec that guards this area, if one exists. `NULL` when none |
| `notes` | why the risk is what it is, the depth of coverage, the mission that covers it |

**`DO UPDATE SET` overwrites every column it names**, so pass the values you want kept — an
upsert that omits `area` would rename the area to whatever you happened to type. **Re-survey by upserting
the ids that already exist**, never by inventing a new id for the same area: a near-duplicate
row double-counts it in every "what is due" number the guild computes.

**`last_inspected_at` is not in that upsert, on purpose.** It moves in a statement of its own:

```sql
UPDATE coverage SET last_inspected_at = strftime('%Y-%m-%dT%H:%M:%SZ','now')
 WHERE id = 'checkout'
RETURNING id, last_inspected_at;
```

The **qa-tester** runs that, once per area it genuinely exercised — never for an area it planned
to reach and did not, because the stamp is a claim. Keeping it out of the upsert is what stops
re-saving a risk or a note from making a stale area read as fresh; a trigger fires on that column
alone. `risk` + `last_inspected_at` is what turns "what has nobody looked at?" into a query
instead of a thing somebody has to remember, and populating this table is what makes a QA cadence
possible at all.

```sql
SELECT id, area, risk, spec_path, last_inspected_at, notes FROM coverage ORDER BY id;
SELECT id, risk, interval_days, days_since, spec_path, area FROM v_coverage_due;
```

`v_coverage_due` holds the thresholds — high goes stale at 14 days, medium at 30, low at 90 —
in one place. Do not re-derive them. **`days_since` is NULL for an area never inspected**, which
is not "0 days ago"; render it as `never`, not as a number.

---

**On Kumiai**, the same rows are `upsert_coverage`, a patch where omitted fields keep their value, so
the "pass the values you want kept" warning does not apply. `last_inspected_at` still moves alone,
once per area actually exercised:

```text
upsert_coverage {"workspace": "<ws>", "actor": "qa-strategist", "id": "checkout",
                 "area": "Checkout flow", "risk": "high",
                 "spec_path": "e2e/checkout/place-order.spec.ts", "notes": "<why>"}
upsert_coverage {"workspace": "<ws>", "actor": "qa-tester", "id": "checkout",
                 "last_inspected_at": "<now>"}
list      {"workspace": "<ws>", "type": "coverage", "order_by": [{"col": "id"}]}
read_view {"workspace": "<ws>", "view": "v_coverage_due"}
```

`days_since` is `null` for an area never inspected: render it as `never`. Inspections, when a pass
records them: `create_inspection`, `update_inspection`, `set_inspection_verdict`
(`guild:warehouse` → `references/kumiai.md` 4.15).

## The four prose artifacts

`charter.md`, `missions/MISSION-{slug}.md`, `sessions/SESSION-{slug}-{date}.md`, and
`regression.md` all stay markdown under `.guild/qa/` — their exact format, front matter, and
the write conventions for each (the charter is evergreen and updated in place; a session is
per-run evidence; the regression manifest is per-*test*, not a duplicate of
`coverage.spec_path`) are in `references/prose-artifacts.md`. Load it when actually writing one
of these files.
