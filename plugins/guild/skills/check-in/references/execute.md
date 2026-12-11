<!-- Part of the guild:check-in skill. SKILL.md links here at the step that needs it. -->

# Check-in: Step 4, execute approved projects

**Contents**

- Step 4 — Execute approved projects
  - 4.1 Pick the shape
  - 4.2 Pick the agent for each group
  - 4.3 Start the builders
  - 4.4 Record each result
  - 4.5 A requirement is wrong — stop
  - 4.6 After each result, look again

Step 4 of the guild:check-in skill: pick the shape, pick the agents, start the builders, record each result, and stop when a requirement is wrong.

## Step 4 — Execute approved projects

```sql
SELECT id, status, shape, plans_open, plans_running, plans_done, title FROM v_projects_ready;
```

**Build one project at a time**, in the order the view returns them. Two projects in one
working tree would touch each other's files.

### 4.1 Pick the shape

```sql
SELECT json_object('id', id, 'needs', needs, 'files', json(files), 'title', title)
  FROM v_plans_ready WHERE project_id = 'PROJ-002';
SELECT pl.id, d.depends_on FROM plan_dependency d JOIN plan pl ON pl.id = d.plan_id
  JOIN requirement r ON r.id = pl.requirement_id WHERE r.project_id = 'PROJ-002';
```

| Shape | Use it when | How |
|---|---|---|
| **single** | **Always, unless a row below applies.** | One builder runs every plan, in dependency order. |
| **parallel** | At least two plans have **separate files** (no path in common) **and** no dependency between them, and one builder would clearly be slower. | One builder per group of plans. A group is a chain of dependent plans, or plans that share files. At most **four** at once. A group that must wait for another waits for it. |
| **workflow** | The project has **more than 12 plans or more than 4 capability groups**. | A dynamic workflow with one agent per group. **Check-in only:** ask first with `AskUserQuestion`, because a workflow starts many agents. If the user declines, or in a shift, use **parallel**. |

A project waiting for human review is in none of these lists and gets no builder (rule 10).

When unsure, choose **single**. A wrong parallel run costs a file collision. A wrong single run
costs time.

Record the shape: `board-sql.md` § *Start a run*.

**On `backend: linear`** the ready plans and projects are fields of the helper script, and the shape is
one field of the Guild record (`board-linear.md` § *Start a run*).

### 4.2 Pick the agent for each group

Take the **union of the capabilities** of the group's plans and match it against the roster:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/roster.py" --covers implement,svelte
```

The first row is the specialist: it covers every capability with the fewest to spare.

| Result | Do |
|---|---|
| a row | Dispatch that agent. |
| nothing covers the union | In **single**, split the project's plans into groups that each have a covering agent and run the groups one after the other. If one plan alone has no agent, it is a **roster gap**: do not substitute, leave the plan `open`, and name the capability in the wrap-up. |
| `serial: true` agent | Never run two serial agents at once. |

### 4.3 Start the builders

Spawn each builder **in the background**, all of them in one message (*build* prompt). The
builder moves its own plans: `open` → `in-progress` (setting `claimed_by` to its name) → `done`.
Say one line per start: `Started PROJ-002 User registration, one builder (developer-svelte), 5 plans.`

### 4.4 Record each result

A builder ends with `DONE`, `FAILED`, `STOPPED` or `NEEDS INPUT:`. **Read the board, not the
report**:

```sql
SELECT id, status, claimed_by FROM plan
 WHERE requirement_id IN (SELECT id FROM requirement WHERE project_id = 'PROJ-002')
 ORDER BY id;
SELECT json_object('plan', plan_id, 'agent', agent, 'entry', entry)
  FROM plan_log WHERE plan_id = 'PLAN-014' ORDER BY ts, id;
```

| The builder reported | Your move |
|---|---|
| **DONE** | Check each assigned plan is `done`. One that is not is treated as failed. The triggers close the requirement and the project when it was the last. |
| **FAILED** | File an `execution` issue against the plan with the reason (`board-sql.md` § *File an issue*). **The plan stays `in-progress`** and shows in `v_plans_stuck`. Other builders keep going. The issue gets a fix plan in Step 5.4. |
| **STOPPED — REQUIREMENT** | Step 4.5. |
| **NEEDS INPUT:** | Check-in: relay it (rule 4). Shift: answer only from the plan, requirement and docs. If that is not enough, treat it as **failed**. |

Builders may change **how** they build inside an approved requirement. That is not a stop.
They file out-of-scope finds as `discovered` issues. You do nothing with those here.

**A stuck plan whose issue is resolved**: set the plan back to `open` once so it runs again, or
to `done` when the fix covered it. Say which in `plan_log`.

**On `backend: linear`** read the statuses and the comments of the plan sub-issues, then apply the
roll-up (`board-linear.md` § *Start a run*, § *Reset a plan*, § *File an issue*, § *Roll up the status*).

### 4.5 A requirement is wrong — stop

A builder reports `STOPPED — REQUIREMENT` only when what the requirement **asks for** cannot or
should not be built, such as two requirements that contradict each other, or an acceptance
criterion that cannot be met. A harder way to build it is not a stop.

1. Tell every other builder of the project to stop (`SendMessage`) and wait for each to end.
2. File one `requirement` issue per wrong requirement (`board-sql.md` § *Requirement stop*).
3. Reset every plan still `in-progress` to `open`. Plans `done` stay done.
4. Move the project to `proposed`. The database writes the `stopped` event.
5. Go to Step 3. **Check-in:** the user decides now (approve again, request changes, or drop
   the project: cancel it with a reason). **Shift:** the project waits for the user.

**On `backend: linear`** the stop is done by hand, in the order of `board-linear.md` § *Requirement stop*.

### 4.6 After each result, look again

```sql
SELECT id, project_id, needs FROM v_plans_ready;
SELECT id, review_rounds FROM v_projects_to_review;
SELECT id, open_issues FROM v_projects_to_document;
```

New ready plans in a running project → hand them to a builder (4.2). A project to review →
Step 5. A project to document → Step 6. Review and documentation run beside building another
project only when that project touches different files. Otherwise do them in turn.

**On `backend: linear`** the ready plans, the projects to review and the projects to document are fields
of the helper script, and the roll-up is applied after each result and when you look again
(`board-linear.md` § *Start a run*, § *Roll up the status*).
