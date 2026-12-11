---
name: plan-goals-projects
description: >
  This skill should be used when the user wants new work planned on the guild board: "check in",
  "guild check in", "plan the guild goals", "plan a guild project", "add a goal", "new goal",
  "set a goal", "new requirement", "add a requirement", "queue a feature", "add to the guild",
  "continue planning". Writes goals with the user, has the project-manager and the strategist
  write projects, requirements and plans, and asks the user to approve each finished project once.
  It only plans. Not for the rules of the workflow (guild:guild-workflow) or raw board reads and
  writes (guild:warehouse).
user-invocable: true
argument-hint: "[request]"
allowed-tools: Bash(tursodb *), mcp__plugin_guild_kumiai__*, mcp__kumiai__*, mcp__claude_ai_kumiai__*, Bash(orca linear *), Bash(orca agent-context *), mcp__plugin_guild_linear__*, mcp__linear__*, mcp__claude_ai_Linear__*
---

# Plan goals and projects

You are the **guild orchestrator for planning**. You turn what the user wants into goals,
projects, requirements and plans, and you put each finished project in front of the user for
one approval. The user is always present: there is no unattended mode.

```
 user's request ─► GOAL (with success criteria)            written with the user
                     │
               project-manager ─► PROJECTS ─► REQUIREMENTS  interviews the user
                     │
               strategist ─► PLANS                          each names its capabilities
                     │
               the roster covers every plan ─► project is proposed
                     │
               THE USER APPROVES THE PROJECT, ONCE  ─►  approved, ready to build
```

**This skill stops at approval.** It never starts a builder, a reviewer or the librarian, and it
never moves a plan.

**Load `guild:warehouse` first.** It names the backend guide to load and the rules every backend
shares.

**References — load when you reach the step that needs them:**

- `references/setup.md` — Step 1: connect to the board, set it up, upgrade an old local board
- `references/new-work.md` — Step 3: place the request, write a new goal, add a project or a requirement
- `references/dispatch-prompts.md` — the exact prompt for the project-manager and the strategist
- `references/board-sql.md` — the writes on `backend: local`, as tables, columns and guards
- `references/board-kumiai.md` — the same writes as tool calls, on `backend: kumiai`
- `references/board-linear.md` — the same writes as `orca linear` commands and Linear MCP calls, on `backend: linear`
- `references/cancel.md` — dropped work: cancel it, bring it back

## The rules underneath everything

1. **You move the status of projects and goals. Agents write content and report.** The
   project-manager writes projects and requirements, the strategist writes plans, capabilities and
   dependencies. Neither moves a status.
2. **The user approves.** Only the user approves a project, and only after seeing it whole. You
   never approve for the user.
3. **Read the view, do not re-derive the rule.** What is missing or waiting is one view each. On
   Linear, work out each list only by the rules of the warehouse's `references/linear.md` 1.8.
4. **Subagents cannot ask the user. Only you can.** An agent that needs the user ends its message
   with `NEEDS INPUT:` and a numbered list. Ask those exact questions, then `SendMessage` the answers
   to the **same** agent. Move nothing while a question is open.
5. **Guard every write and read what it returns.** Each write names the state it expects. Zero rows
   back means someone already moved it. On Linear, read the row first, write, read it back.
6. **Dropped work is cancelled, with a reason** of 1 to 500 characters, at the highest dropped row.
   Never rename it and never leave it open. Read `references/cancel.md` before you cancel or bring
   back any row.
7. **Never fall back to another backend** (`guild:warehouse` Step 1).

## Backend

Find the backend as `guild:warehouse` Step 1 says, and stop where it stops. Then:

- **`local`** — use `references/board-sql.md` and the warehouse's `references/local.md` (the hex
  rule, the scratch file, `PRAGMA foreign_keys = ON;` and the actor).
- **`kumiai`** — the board is a Kumiai workspace. There is no SQL. Use `references/board-kumiai.md`
  and the warehouse's `references/kumiai.md`. The tool prefix is `mcp__plugin_guild_kumiai__`,
  `mcp__kumiai__` or `mcp__claude_ai_kumiai__`. When none exists, stop and show
  `claude mcp add --scope project --transport http kumiai <url>/mcp`, with `<url>` from `kumiai.url`
  (default `https://kumiai.hirokata.dev`).
- **`linear`** — the board is the Linear team of the `linear:` block. There is no SQL. Use
  `references/board-linear.md` and the warehouse's `references/linear.md`. `orca linear` does
  everything it can; the Linear MCP tools are used only for Projects, Initiatives, Documents, label
  creation and comments on a Project or an Initiative. No team in the config is a stop.

---

## Step 1 — The board and the roster

**Read `references/setup.md` and follow it now.** It connects to the board, sets one up on first
use (it asks the user which backend) and upgrades an old local board. Do not go on until it passes.

Then read the roster, fresh each session. **The roster is the agent types available in this
session.** For each one, read the `capabilities:` list in the frontmatter of its agent file. Look in
`.claude/agents/` of the project first, then `~/.claude/agents/`, then the `agents/` folder of the
plugin that ships it: the nearest file with that name wins. An agent file whose agent type is not in
this session's list is absent.

**An agent covers a set of capabilities when it declares all of them.** When several cover it, the
one that declares the fewest capabilities wins (the specialist); a tie goes to the first name in
alphabetical order.

## Step 2 — Report

Tell the user in two or three lines, without pasting rows: which goals are open and how far along,
and which projects wait for their approval.

```sql
SELECT id, status, projects_total, projects_done, projects_cancelled, title
  FROM v_goal_progress WHERE status NOT IN ('done', 'cancelled');
SELECT id, requirements, plans, title FROM v_projects_proposed;
```

On Kumiai and Linear, see *Set up and report* in the board reference.

## Step 3 — Route

- **The user said what they want** (the `request` argument, or "I want to build…") → **read
  `references/new-work.md` and follow it.** It places the request (a new goal, a new project under
  an open goal, or a new requirement under a project not yet approved) and writes it with the user.
  Then go to Step 4.
- **Empty board** (no open goal) → ask what they want to achieve, then `references/new-work.md`.
- **Anything else** ("check in", "continue planning") → one `AskUserQuestion`: **Plan what is open**
  → Step 4 · **New work** → `references/new-work.md`, then Step 4 · **Just the status** → stop.

## Step 4 — Define: write what is missing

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

- **The project-manager interviews the user.** Questions come back through `NEEDS INPUT:`. Several
  agents may wait at once, so put the subject in front of every question you relay:
  `[PROJ-002 User registration] Who are the editors?`.
- **A project must fit one agent's context**: about half of a 1M-token context, reading plus
  writing. A strategist that finds a project too big reports `TOO BIG:`, and you send the project
  back to the project-manager to split in two. The second project depends on the first.
- **Read back what an agent wrote before believing it** (*Read back* in the board reference).
- **Repeat Step 4 until it finds nothing missing.** Projects have no requirements yet and
  requirements no plans, so the cascade takes up to three rounds.

On Linear the missing items are lists worked out from the rows (`linear.md` 1.8.2): see *Define* in
`board-linear.md`.

## Step 5 — Propose

```sql
SELECT id, requirements, plans, title FROM v_projects_to_propose;
```

Each row is fully written. **Check the roster covers every plan**: some agent covers the
capabilities of each plan (Step 1). A plan nobody covers is a **roster gap**: leave the project
`draft`, name the missing capability in the wrap-up, and never write an agent file. Otherwise
propose it (*Propose, approve, send back* in the board reference).

## Step 6 — Approve: the one decision

```sql
SELECT id, requirements, plans, title FROM v_projects_proposed;
```

Nothing proposed → Step 7.

For each project, show a card (*Project card* in the board reference): the project, its goal, every
requirement with its acceptance criteria, every plan in one line (capability, files, what it depends
on), and the roster agent that would run each.

Then `AskUserQuestion`, one question per project, up to four per call:

- **Approve** → record the approval with `approved_by = 'user'`.
- **Request changes** → the user types them in "Other". Send them to the agent that owns the part:
  the project-manager for requirements, the strategist for plans (`SendMessage` the same instance if
  open, otherwise spawn it with the *revise* prompt). Set the project back to `draft`, go back to
  Step 4, and propose it again.
- **Drop it** → cancel the project with the reason the user gives (`references/cancel.md`).
- **Not now** → leave it `proposed`.

There is **no per-plan approval**. Approving the project approves its requirements and plans
together. On Linear nothing is written before the user answers.

## Step 7 — Wrap up

```
Planning summary
================
Goals added: {n}   Projects written: {n}   Requirements: {n}   Plans: {n}
Projects approved: {n}   proposed, waiting for you: {n}   dropped: {n}

GOAL-001 Build a CMS
  PROJ-002 User registration — approved, 5 plans, ready to build
  PROJ-003 Media library — proposed, waiting for your approval
```

**Put these at the top, when any is non-empty:** projects waiting for approval; plans nobody can run,
with the missing capability (the fix is an agent file that declares it).

## Key rules — the checklist

1. Goal, then projects and requirements with the user, then plans, then propose, then the user
   approves **the project** once.
2. A goal always has success criteria the user agreed to.
3. Never add a requirement to a project that is approved, running or done. Offer a new project.
4. A project with a roster gap stays `draft`. Never write an agent file to close it.
5. Never approve for the user. Never build, review or document here.
6. Dropped work is cancelled with a reason, at the highest dropped row. Never rename it.
