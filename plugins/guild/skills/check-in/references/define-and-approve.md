<!-- Part of the guild:check-in skill. SKILL.md links here at the step that needs it. -->

# Check-in: Steps 2 and 3, define and approve

**Contents**

- Step 2 — Define: write what is missing
  - 2.1 Propose
- Step 3 — Approve: the one decision
  - 3.1 Check-in only — one question per project
  - 3.2 Shift only

Steps 2 and 3 of the guild:check-in skill: have the project-manager and strategist write what is missing, propose finished projects, and put each one in front of the user for one approval.

## Step 2 — Define: write what is missing

```sql
SELECT 'goal'        AS level, id, title FROM v_goals_without_projects
UNION ALL
SELECT 'project',     id, title FROM v_projects_without_requirements
UNION ALL
SELECT 'requirement', id, title FROM v_requirements_without_plans
UNION ALL
SELECT 'plan',        id, title FROM v_plans_without_capabilities;
```

**Spawn one agent per item, all in one message, so they run in parallel.** Prompts are in
`references/dispatch-prompts.md`:

| Missing | Agent | It writes |
|---|---|---|
| a goal's projects | `guild:project-manager`, *projects* | `project` rows (status `draft`) and `project_dependency` |
| a project's requirements | `guild:project-manager`, *requirements* | `requirement` rows |
| a project's plans (one strategist per project, for all its requirements) | `guild:strategist`, *plans* | `plan` rows, `plan_capability`, `plan_dependency` |
| plans with no capability | `guild:strategist`, *revise* | the missing `plan_capability` rows |

**A project must fit one agent's context.** The project-manager splits a goal into projects
sized for that, and splits a project in two when it would pass about **half of a 1M-token
context** (reading plus writing). The second project depends on the first. The strategist
that finds a project too big for one agent reports `TOO BIG:` and you send the project back to
the project-manager to split.

**Check-in only — the project-manager interviews the user.** Questions come back through
`NEEDS INPUT:`. Several agents may be waiting at once, so put the subject in front of every
question you relay: `[PROJ-002 User registration] Who are the editors?`. Answer each agent with
`SendMessage`. **In a shift there is no user**, and the project-manager writes from the goal,
the codebase and the docs alone.

**Read back what an agent wrote before believing it** (`board-sql.md` § *Read back*).

**Repeat Step 2 until it finds nothing missing.** Projects have no requirements yet and
requirements no plans, so the cascade takes up to three rounds.

**On `backend: linear`** the missing items are fields of the helper script, and what an agent wrote is
read back with the reads of the same page (`board-linear.md` § *Define (Step 2)*, § *Read back*).

### 2.1 Propose

```sql
SELECT id, requirements, plans, title FROM v_projects_to_propose;
```

Each row is fully written. **Check the roster covers every plan** with
`roster.py --covers <capabilities>`. A plan nobody covers is a **roster gap**: leave the project
`draft`, name the missing capability in the wrap-up, and never write an agent file. Otherwise:

```sql
UPDATE project SET status = 'proposed' WHERE id = 'PROJ-002' AND status = 'draft'
RETURNING id, status;
```

**On `backend: linear`** a project is proposed by moving it to Backlog with the label `proposed`, and a
move comment is written (`board-linear.md` § *Propose, approve, send back*).

---

## Step 3 — Approve: the one decision

```sql
SELECT id, requirements, plans, stop_issues, title FROM v_projects_proposed;
```

**Nothing proposed** → Step 4.

### 3.1 Check-in only — one question per project

Show a card (`board-sql.md` § *Project card*): the project, its goal, every requirement with its
acceptance criteria, every plan in one line (capability, files, what it depends on), and the
roster agent that would run each.

A project with `stop_issues > 0` **came back from a stopped run**. Show the stop issues first:
which requirement a builder found wrong, and why.

Then `AskUserQuestion`, one question per project, up to four per call:

- **Approve** → `approved_by = 'user'`. Close the project's open `requirement` issues with
  `fix_ref = 'user approved'`.
- **Request changes** → the user types them in "Other". Send them to the agent that owns the
  part: the project-manager for requirements, the strategist for plans (`SendMessage` the same
  instance if open, otherwise spawn it with the *revise* prompt). Set the project back to
  `draft`, let Step 2 rewrite it, and propose it again.
- **Drop it** → cancel the project with the reason the user gives (*Dropped work*). A cancelled
  project is not proposed again unless the user brings it back.
- **Not now** → leave it `proposed`.

There is **no per-plan approval**. Approving the project approves its requirements and plans
together.

**On `backend: linear`** nothing is written before the user answers. Approve writes the record, then
Planned, then the approval comment, in that order (`board-linear.md` § *Project card*, § *Propose,
approve, send back*).

### 3.2 Shift only

`guild:shift` has the rules by which the orchestrator approves a project.

**On `backend: linear`** the shift writes the same three things with `approved_by` `orchestrator`
(`board-linear.md` § *Shift (the calls of `guild:shift`)*).
