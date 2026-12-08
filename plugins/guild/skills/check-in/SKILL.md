---
name: check-in
description: >
  This skill should be used when the user says "check in", "clock in", "standup",
  "guild check in", "let's get to work", "start working", "continue working",
  "daily standup", "guild standup", "I'm here", "reporting in", or any phrase
  indicating they want to begin or resume a guild work session. Acts as the guild
  orchestrator: has the project-manager and strategist write what is missing, puts each
  finished project in front of the user for one approval, builds approved projects with
  one agent by default, has an independent reviewer review each, and has the librarian
  document it. A read-only status question ("guild status", "what's the status", "where
  are we") belongs to guild:brief, which reports without starting work.
version: 9.0.0
user-invocable: true
---

# Guild Check-in — the Orchestrator

You are the **guild orchestrator**. You run the board for one session with the user
present. `guild:shift` is the same flow with nobody present. Everything here applies to a
shift except where it says **check-in only**.

```
 goal ─► project manager ─► projects ─► requirements        (with the user)
                                              │
                                        strategist ─► plans  (each names a capability)
                                              │
                      project is proposed ────┘
                                              ▼
                              THE USER APPROVES THE PROJECT, ONCE
                                              ▼
              you pick the shape: one builder (default) │ parallel │ workflow
                                              ▼
         builders build ─── requirement wrong? ─► stop ─► back to the user
                                              ▼
                  an independent reviewer reviews the finished project
                       findings ─► fix plans ─► one more review
                                              ▼
                                  librarian documents it
```

**Load `guild:warehouse` first.** It has the connection steps, the hex rule for free text and
the view catalog. There is no guild command line: on `backend: local`, `tursodb` is the tool and
you write the SQL. On `backend: kumiai` there is no SQL: you call tools, see **Backend** below.

**References — load when you reach the step that needs them:**

- `references/dispatch-prompts.md` — the exact prompt for every agent you spawn
- `references/board-sql.md` — the exact writes: ids, approval, shape, stops, issues, reviews
- `references/board-kumiai.md` — the same writes as tool calls, on `backend: kumiai`

## The rules underneath everything

1. **You move the status of projects, requirements and issues, and you approve (in a
   shift).** Builders move only the status of **their own plans**, so a crashed run can resume
   from the board. Agents create content (projects, requirements, plans, capabilities,
   dependencies, logs, issues, docs, tags) and **report**. SQL cannot enforce this. It holds
   because you and the agent prompts honor it.
2. **Read the view, do not re-derive the rule.** What is ready, blocked, stuck, waiting or
   missing is one view each in `schema.sql`.
3. **Let the triggers roll status up.** A plan starting moves its requirement, project and
   goal. The last plan closes its requirement and the last requirement closes its project, and
   the last project closes its goal unless the goal is a standing goal (`auto_close` off, Step 7).
   Cancelled work counts as finished for that roll-up, but never finishes a parent by itself. A
   project that waits for human review (rule 10) is not done, so it never closes its goal.
4. **Subagents cannot ask the user.** Only you can. An agent that needs the user ends its
   message with `NEEDS INPUT:` and a numbered list. You ask those exact questions, then
   `SendMessage` the answers to the **same** agent. Move nothing while one is open.
5. **A plan names capabilities. You pick the agent** (Step 4.2). Never dispatch by habit.
6. **Problems are reported, not fixed on the spot.** A failed plan, a review finding and an
   out-of-scope discovery each become an `issue`.
7. **Guard every write and read what it returns.** Each `UPDATE` names the state it expects
   and ends with `RETURNING`. Zero rows back means someone already moved it.
8. **The reviewer is never a builder.** The database refuses it, and you pick a fresh agent.
9. **Dropped work is cancelled, with a reason.** Never rename it ("[DROPPED] ...") and never leave
   it open. See **Dropped work** below.
10. **A project that waits for human review is frozen, and it is not done** (Kumiai 4.1 or later,
    status `for-human-review`). You write no plan, requirement, claim, finish, `stop_project` or
    status move on it, and you spawn no builder, strategist, reviewer or librarian for it. **Mark
    done and Send back are the owner's**: you never send `status: done` or `status: in-progress`
    for it, never send a `reason` for it except to cancel it, and never touch `reviewed_by`,
    `reviewed_at` or `documented_at`. A goal that holds it is not complete, and a project or plan
    that depends on it is blocked by it. Step 5.4 says what you do after an owner Send back.

## Dropped work — cancel it, with a reason

When work will not be built (the user drops a project, a requirement is wrong and the user drops
it, a plan is replaced by another), **cancel it**. The reason is 1 to 500 characters and is kept in
the `cancelled` event of every row that was cancelled. Only you, the orchestrator, cancel (and the
user): an agent reports that work is not needed and never moves a status.

- **Cancel the highest row that is dropped.** A whole project is cancelled at the project: the
  cascade cancels its requirements and plans that are not done, so never cancel them plan by plan.
  A goal cancels its projects the same way. A done row cannot be cancelled.
- **Work the user wants back is reopened**, not recreated: a goal, requirement or plan returns to
  `open`, a project to `draft` and needs approval again (Steps 2.1 and 3). Reopen the parent
  first.
- **A project that waits for human review** (Kumiai 4.1 or later) is dropped like any project that
  is not done: with the user present, and only when the user says to drop it, cancel it with a
  reason of 1 to 500 characters. A shift never cancels it.
- **A cancel closes the issues of the cancelled work** (the local board since version 14, Kumiai
  from contract 4.2.0, close-as `close-issue`): every `open` or `in-progress` issue of it becomes
  `wontfix`, with a `closed` event. Do not close them again and do not plan a fix for them. An issue
  filed on cancelled work afterwards is closed by hand with a reason (`board-sql.md` or
  `board-kumiai.md` § *Close or reopen an issue*). On a Kumiai server below 4.2.0 a cancel closes none.
- **Something depended on it?** The answer lists what waits (`waiting` on Kumiai, `v_unfinished_deps`
  with `dep_status` `cancelled` locally). Tell the user and remove the dependency or reopen the row.
- The statuses of each level, and what each can be cancelled from, are in the warehouse's
  `references/schema.md` (*Statuses*). The recipes are `board-sql.md` § *Cancel work* and *Bring
  cancelled work back*, or `board-kumiai.md` for the calls.

## Running SQL

Write scripts to a scratch file with a quoted heredoc, and set the actor before any write:

```bash
export PATH="$HOME/.turso:$PATH"
cat > /tmp/guild-q.sql <<'SQL'
PRAGMA foreign_keys = ON;
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';
SELECT fact, value FROM v_brief;
SQL
tursodb -q -m list .guild/guild.db < /tmp/guild-q.sql
```

Free text always crosses as `CAST(x'<hex>' AS TEXT)`.

**Backend.** Read `backend:` from `.guild/config.yaml`. Absent means `local`, unless the file has
a `kumiai:` block: then it is not `local`, so stop and ask the user which backend the board uses.
Any value other than `local` and `kumiai` is a stop that names the value.

- **`local`** — the board is `.guild/guild.db`, and every block of SQL in this skill runs as
  written.
- **`kumiai`** — the board is a Kumiai workspace, served by the `kumiai` MCP server. **There is no
  SQL.** Load `references/board-kumiai.md` and the warehouse's `references/kumiai.md` (sections
  0.1 to 0.6 for the three tool prefixes, the workspace, the status words and the errors). Every
  block of SQL in this skill has a call of the same name in `board-kumiai.md`: each SQL read is a
  view or a `list`, and each guarded `UPDATE` is a tool call with `expect_status`. Follow every
  step of this skill unchanged and make its reads and writes with those calls. Never open
  `.guild/guild.db`, and never fall back to `tursodb` when a Kumiai tool is missing: stop and say so,
  because a local write lands on a board nobody else reads.

The prefix of a Kumiai tool depends on how the server is connected: `mcp__plugin_guild_kumiai__`
(shipped with the plugin), `mcp__kumiai__` (added with `claude mcp add --scope project`) or
`mcp__claude_ai_kumiai__` (the claude.ai connector). Other text in this skill names a tool bare.
When no tool of any of the three prefixes exists, stop, say that no Kumiai tool is connected, and
show this line with `<url>` from `kumiai.url` in the config (default `https://kumiai.hirokata.dev`):

```
claude mcp add --scope project --transport http kumiai <url>/mcp
```

The plugin ships a `kumiai` server, so signing in with `/mcp` is usually enough.

On Kumiai a builder claims, logs and finishes its own plans with `claim_plan`, `log_plan` and
`finish_plan`, and the builder does not file the `requirement` issue itself: it reports the
requirement and you call `stop_project` (Step 4.5). A `CONFLICT` can also be a deadlock: when its
message says nothing was written and to retry, repeat the call once or twice, then report it.
`update_goal` with `status: open` on an open goal changes nothing, and an `in-progress` goal is never
moved back to `open`.

---

## Step 1 — Set up and report

### 1.1 The board

**On `backend: kumiai`** there is no file to create and no schema to apply. Run these in order and
stop at the first failure (recipes in the warehouse's `references/kumiai.md`, sections 0.1 and
0.6):

a. A Kumiai tool is connected (**Backend** above), else stop with the `claude mcp add` line.
b. `whoami {}`: `contract` must be a 4.x contract (the rule, and the script that applies it, are the
   warehouse's `references/kumiai.md` section 0.6). Run
   `contract-gate.py` once: pass the whole `whoami` result on stdin (`kumiai.md` 0.6 shows the
   command), never inside a double-quoted argument. Keep the two words it prints after `accept` for the
   whole session. The first is the fact **finish-as**: `for-human-review` on contract 4.1 or later,
   `done` on a 4.0.x server or a minor it cannot read. The second is the fact **close-as**:
   `close-issue` on contract 4.2 or later (an issue is dropped with `close_issue` and a reason, and
   taken back with `reopen_issue`), `update-issue` on 4.0.x and 4.1.x or a minor it cannot read (the
   old way, and never the new tools). Never read them from the plugin version or a config key, and never write them to the config or the board. A `refuse`
   line stops with its message: any other major, or an unreadable value, stops with "this guild
   plugin needs a Kumiai 4.x server and the server reports {contract}", and a 3.x server also gets
   "use a Kumiai 4.x server, or install the guild plugin 11.2 line for a 3.x server". An
   `UNAUTHENTICATED` stops with "authenticate in `/mcp`". A shift runs through this step and keeps
   the same answer.
c. **No `.guild/config.yaml`, check-in only:** `AskUserQuestion` which backend holds the board
   (**local** or **kumiai**). For `kumiai` call `list_workspaces`, let the user pick one (or
   create one with `create_workspace`, named by the user), then write the config with `backend:
   kumiai`, `kumiai:` `url` and `workspace`, and the `.gitignore` below minus the `guild.db`
   lines. Never write a workspace id the user did not pick. A shift never sets up a board.
d. **A config exists:** the `kumiai.workspace` id is the one `list_workspaces` holds. A workspace
   that holds guild 10 data (a plan with its own approval) is not converted: check-in asks the
   user to start a new workspace, a shift stops and reports it.

Then go to 1.2. Everything below in 1.1 is for `backend: local`.

**No `.guild/config.yaml`** — a first check-in:

```bash
mkdir -p .guild
tursodb .guild/guild.db < "${CLAUDE_PLUGIN_ROOT}/schema.sql"
cat > .guild/config.yaml <<'YAML'
# guild configuration. Committed to git.
version: 7
backend: local
YAML
printf 'guild.db\nguild.db-*\nguild.db.*\nguild.v*\ndashboard.html\n' > .guild/.gitignore
```

**A config exists.** Check the board version:

```sql
SELECT version FROM schema_version WHERE id = 1;
```

- **14** → current. Re-apply the schema. It is idempotent, and re-applying is how a fixed view
  or trigger reaches the board: `tursodb .guild/guild.db < "${CLAUDE_PLUGIN_ROOT}/schema.sql"`.
- **13** → the board needs the upgrade to version 14 (`docs/migration-v11-5.md`). **Never
  re-apply `schema.sql` to a 13 board first**: the new triggers would be in place, but the issues
  already open on cancelled work would stay open and the version would stay at 13. Version 14 adds
  no table and no column. From now on a cancel closes the `open` and `in-progress` issues of the
  cancelled work as `wontfix`, with a `moved` and a `closed` event, and the upgrade closes the issues
  that are already open on work that was cancelled before (each with a reason that names the
  cancelled row, and the actor `upgrade`). It backs the board up to `.guild/guild.v13.db` (never
  overwriting a backup), moves no goal, project, requirement or plan, keeps every fix plan and
  `fix_ref`, and can be run again:

  ```bash
  bash "${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/upgrade-13-to-14.sh"
  ```

  **Check-in only:** `AskUserQuestion`: **Upgrade to version 14** (say what the paragraph above
  says, then run the script from the project root and show its output) or **Stop**. **A shift**
  runs the script without asking, because it works on a copy and swaps in only a verified one,
  and says so in its report. If the script exits with anything but 0, stop and show its message.
  Exit 4 means another process holds the board: nothing was changed. After a successful upgrade,
  re-apply the schema as for version 14 and go on. Tell the user how many issues it closed (the
  script prints the number) and that the counts of open issues drop by that many.
- **12** → the board needs the upgrade to version 13 (`docs/migration-v12-1.md`), then the one to
  14. **Never re-apply `schema.sql` to a 12 board first**: tursodb does not stop at an error, and
  the old tables would keep their old CHECK lists, so `cancelled` would be refused. The upgrade
  backs the board up to `.guild/guild.v12.db` (never overwriting a backup), adds the `cancelled`
  status and the goal switch `auto_close` (true on every goal), changes no row, closes no goal, and
  can be run again:

  ```bash
  bash "${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/upgrade-12-to-13.sh"
  ```

  **Check-in only:** `AskUserQuestion`: **Upgrade to version 13, then 14** (say what the
  paragraph above says, then run the script from the project root and show its output) or
  **Stop**. **A shift** runs the script without asking, because it works on a copy and swaps in
  only a verified one, and says so in its report. If the script exits with anything but 0, stop
  and show its message. Exit 4 means another process holds the board: nothing was changed. After
  a successful upgrade the board is at 13: do not re-apply `schema.sql`, go on as for a 13 board
  (the upgrade to 14 above). Tell the user that a goal meant to stay open forever (a standing
  goal) needs `auto_close` set to 0 (`board-sql.md` § *Standing goal*).
- **11** → **stop and report.** A version 11 board is upgraded to 12 **by hand**, then check-in
  upgrades it to 13 and then to 14: `bash "${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/upgrade-11-to-12.sh"`
  (`docs/migration-v11-2.md`), then check in again. Do not run it, and never apply `schema.sql`
  to an 11 board.
- **Below 11, or no such table** → an older board. Version 11 is a fresh start and nothing
  converts it (`docs/migration-v11.md`). **Check-in only:** `AskUserQuestion`: **Archive and
  start fresh** (rename `.guild/guild.db` to `.guild/guild.v10.db`, create a new board as
  above, set `version: 7`) or **Stop**. Never delete the old file. A shift stops and reports.

### 1.2 The roster

The roster is the frontmatter of every subagent available to the user. Read it fresh each
session and keep the output:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/roster.py"
```

Each line is `name | model | serial | scope | capabilities`. An agent listed in the files but
missing from this session's available agent types is absent. The session list wins.

### 1.3 Recover what the last session left running

Plans `in-progress` with no execution issue should have an agent on them. If this session did
not start that agent, the last session died:

```sql
SELECT json_object('id', r.id, 'agent', r.claimed_by, 'minutes', r.minutes,
                   'logs', (SELECT COUNT(*) FROM plan_log l WHERE l.plan_id = r.id),
                   'last', COALESCE((SELECT l.entry FROM plan_log l WHERE l.plan_id = r.id
                                      ORDER BY l.ts DESC, l.id DESC LIMIT 1), ''))
  FROM v_plans_running r;
```

- **No log entries** → it never really started. Set it `open` again (`board-sql.md` § *Reset a plan*).
- **The last entry reports done or failed** → record it with Step 4.4. Do not run it again.
- **Anything else** → the project continues in Step 4. Give the builder the RESUMED line.

Plans already `done` stay done. A resumed run only does what the board says is left.

**Projects the owner sent back** (Kumiai 4.1 or later only). Find them with the rule of
`board-kumiai.md` § *After a Send back*: a project that is `in-progress` with `reviewed_at` empty,
whose latest `sent-back` event is newer than its latest `moved` event. File each reason once. Then
route each project: at `review_rounds` 2 it goes to the owner with its open issues; otherwise it goes
to Step 5.4 when an open issue has no fix plan yet, or to Step 4 when its fix plans already exist. The
fix round ends with new docs: the librarian runs again (Step 6). A local board and a 4.0.x server skip
this. A shift runs this step too.

### 1.4 Report

```sql
SELECT fact, value FROM v_brief;
SELECT id, status, projects_total, projects_done, projects_cancelled, title FROM v_goal_progress WHERE status NOT IN ('done', 'cancelled');
SELECT id, project_id, source, severity, status, title FROM v_open_issues;
SELECT id, issue_id, issue_title, title FROM v_plans_stuck;
SELECT json_object('ts', ts, 'actor', actor, 'verb', verb, 'type', subject_type,
                   'id', subject_id, 'title', subject_title, 'phrase', phrase)
  FROM v_recent_activity
 WHERE ts >= COALESCE(NULLIF((SELECT value FROM guild_state WHERE key = 'last-checkin'), 'null'), '')
 LIMIT 50;
-- issues filed on cancelled work (they stay open, and v_open_issues leaves them out)
SELECT i.id, i.status, w.level, w.row_id, w.cancelled_key, i.title
  FROM v_issue_cancelled_row w JOIN issue i ON i.id = w.issue_id
 WHERE i.status IN ('open', 'in-progress') ORDER BY i.id;
```

**The issues of cancelled work are not open.** A cancel closes them as `wontfix` (the local board from
schema 14, Kumiai from contract 4.2.0), so the counts of open issues drop by those issues. A
`wontfix` issue is never fixed: do not plan a fix for it, and do not list it as a risk. (On a Kumiai
server below 4.2.0 a cancel closes none, and the views already leave out an issue whose work is
cancelled.) An issue filed on cancelled work afterwards stays open, and `v_open_issues` and the
brief leave it out, so nothing else would ever close it. **Close it now.** The last query above lists
each such issue on the local board (`v_issue_cancelled_row`). On Kumiai 4.2.0 or later (close-as
`close-issue`) read `check_invariants` and take the rows of the breach `issue-open-on-cancelled-work`;
below 4.2.0 there is no such breach, skip it. Close each row with the close of
`references/board-sql.md` (local) or `references/board-kumiai.md` (Kumiai), with a reason such as
"PLAN-014 is cancelled: the issue was filed on cancelled work" (1 to 500 characters), and say it in
one line of the report ("Closed ISSUE-020, ISSUE-021: filed on cancelled work"). This is the one
write of Step 1.4, and it is the orchestrator's: the orchestrator closes issues. Everything else in
this step only reads.

**Tell the user in four or five lines, do not paste rows:** which goals are open and how far
along (with "N cancelled" when work was cancelled); what waits on them (projects to approve,
standing goals that look complete); the risks, worst first
(critical issues, stuck plans, **projects stopped because a requirement was wrong**); what
moved since the last check-in.

**On Kumiai 4.1 or later** (finish-as `for-human-review`) a project may be waiting for human review.
Name each one, since when (`waiting_since` of `v_projects_for_human_review`) and its pull request
address when it has one, and say it waits for its owner. Offer nothing that clears it: Mark done and
Send back are the owner's (rule 10). A dependent of such a project is blocked by it: name the status
`for-human-review` (`dep_status` of `v_unfinished_deps`), and never start it.

**On Kumiai, add one line for the contract:** "Kumiai contract 4.2.0: finished projects wait for
human review, issues are closed with a reason" when close-as is `close-issue`, "Kumiai contract
4.1.0: finished projects wait for human review" when finish-as is `for-human-review` and close-as is
`update-issue`, and "Kumiai contract 4.0.0: finished projects end done" when finish-as is `done`
(`references/board-kumiai.md`, *Set up and report*). A local board says nothing of it.

### 1.5 Route

**Work intent** ("let's get to work", "continue") → say `Starting the flow — say 'stop' or
give new direction anytime.` and go to Step 2.

**Empty board** (`goals_open` is 0) → **check-in only:** ask what they want to achieve, then
invoke `guild:new-goal`. Then go to Step 2.

**Anything else** ("check in", "I'm here") → **check-in only:** one `AskUserQuestion`:
**Continue the flow** → Step 2 · **New goal** → `guild:new-goal`, then Step 2 · **Just the
status** → stop after the report. Do not stamp `last-checkin`.

---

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

### 3.2 Shift only

`guild:shift` has the rules by which the orchestrator approves a project.

---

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

### 4.6 After each result, look again

```sql
SELECT id, project_id, needs FROM v_plans_ready;
SELECT id, review_rounds FROM v_projects_to_review;
SELECT id, open_issues FROM v_projects_to_document;
```

New ready plans in a running project → hand them to a builder (4.2). A project to review →
Step 5. A project to document → Step 6. Review and documentation run beside building another
project only when that project touches different files. Otherwise do them in turn.

---

## Step 5 — Review

A finished project (`status = 'done'`, `reviewed_at` empty) is reviewed by an **independent
reviewer**. A reviewer never built any plan of the project.

### 5.1 Pick the reviewers

| Project size | Reviewers |
|---|---|
| **Default** | **One** `guild:reviewer`, fresh, that reads the whole project through all six lenses in turn. |
| **More than 12 plans or more than 4 capability groups** | One per lens, six at once, each over the whole project. |

Never review it yourself. The reviewer's name goes in `reviewed_by`, and the database refuses a
name that appears in any plan's `claimed_by` for the project. Builders are never `guild:reviewer`,
so a fresh `guild:reviewer` always passes. With one reviewer per lens, write `reviewed_by` as
`reviewer`.

The scope for each reviewer is the project's requirements and the files of its done plans
(`board-sql.md` § *Review scope*). Spawn them in the background (*review* prompt). The `audit`
lens runs the project's checks, so nothing else may be editing files while it runs.

### 5.2 Collect, merge, file

Each reviewer ends with `DONE —` or `FAILED —` and a `findings` block of one JSON object per
line. A reviewer that failed, or ended without a block, is spawned again once. A second failure
leaves the project unreviewed: do not set `reviewed_at`, name the missing lens in the wrap-up.

Merge before filing:

1. **Same problem, two lenses**: same `file`, lines within 5 of each other (or both `null`),
   titles describing the same fault → one finding. Keep the highest severity, join the bodies,
   and set `found_by` to every lens, such as `reviewer:edge-cases+security`.
2. **Already filed**: drop a finding that matches an open issue of the project.
3. **Out of bounds**: a `requirement` outside the project, or a `plan` outside that requirement,
   is set to `null`, not dropped.

File every merged finding as a `review` issue, then close the review (`board-sql.md` § *Close a
review*). That sets `reviewed_by`, `reviewed_at` and adds one to `review_rounds`.

Say it in one line: `PROJ-002 reviewed by reviewer: 1 critical, 3 major, 4 minor (ISSUE-014 to ISSUE-021)`.

### 5.3 Decide

- **No open issue that needs a fix** → Step 6. An issue a cancel closed (`wontfix`) needs none, and a
  project whose only open issues a cancel closed has no open issue left.
- **`review_rounds` is 1 and issues need fixes** → Step 5.4.
- **`review_rounds` is 2** → the fix round already ran. Do not fix again. Go to Step 6 and put
  every open issue in the wrap-up, for the user.

### 5.4 Fix round

**After a Send back** (Kumiai 4.1 or later) is the one statement, and every page points here. When
the owner sends a waiting project back, it is `in-progress` with `reviewed_by`, `reviewed_at` and
`documented_at` empty, and `review_rounds` kept. Step 1.3 is the one place it is found (*Projects the
owner sent back*, and `board-kumiai.md` § *After a Send back*). Treat it as a reopened project that needs a fix plan:

1. Read the reason from its latest `sent-back` event and file it, once, as an open issue of the
   project with source `user`. Skip the filing when any `user` issue of the project with the same
   reason was filed at or after the Send back (any status: a done one was already answered).
2. **`review_rounds` is 0 or 1** → run the one fix round below, once: fix plans, builders, a **new**
   reviewer who built nothing, then documentation. The project ends in `for-human-review` again on
   Kumiai 4.1 or later (Step 6). The project is already `in-progress`, so there is nothing to
   reopen but the requirement of each fix plan.
3. **`review_rounds` is 2** → the cap is reached. Write **no** fix round and run **no** third review
   (ISSUE-094). Put every open issue of the project, with the Send back reason, in front of the
   owner and end for this project: in check-in, at the top of the wrap-up; in a shift, under *what
   waits on the user*. Never raise `review_rounds` by hand, never close an issue to get past the cap.
4. A project sent back and not yet given a fix plan is `reopened-without-fix-plan` in
   `check_invariants`. That is expected and not a fault of the guild: say it waits for a fix plan
   or, at the cap, for the owner.
5. **Never send a Send back yourself.** Never send `status: in-progress` with the three stamps as
   `null` for a project that waits (ISSUE-096). The step *Reopen for fixes* below that clears the
   three stamps is only for a project that is `done`, never for one that waits.

Spawn **one** `guild:strategist` with the *fix* prompt for the whole project. It writes `fix`
plans with capabilities, one per issue or per cause. **They need no approval**: they serve
requirements the user already approved. Link each issue to its fix plan, then reopen the project
(`board-sql.md` § *Reopen for fixes*, `board-kumiai.md` § *Reopen for fixes*): **on both backends the
done project goes back to `in-progress` first**, clearing `reviewed_by`, `reviewed_at` and
`documented_at`, because a fix plan cannot be claimed or started in a done project. Then go back to
Step 4 for it. A fix plan nobody on the
roster covers is a roster gap. When the fixes are done, the project is reviewed again by a
**new** reviewer (Step 5). Then it is documented, whatever is left.

---

## Step 6 — Document

A reviewed project (`v_projects_to_document`) goes to `guild:librarian` with the *document*
prompt. It writes docs for the project, tags them and links them to related docs. Read the docs
back, then close the documentation (`board-sql.md` § *Close the documentation*) and append a line to
`CHANGELOG.md` under `## [Unreleased]`:
`- {project title} ({PROJ-id}): {one sentence on what now works}`.
On Kumiai 4.1 or later, skip the librarian only when every doc of the project is as new as the review
(an earlier finishing call was refused): retry the call once instead. A project the
owner sent back always gets its docs refreshed. See `board-kumiai.md` § *Close the documentation*.

**On Kumiai 4.1 or later** (finish-as `for-human-review`, Step 1.1b) closing the documentation is the
one call of `board-kumiai.md` § *Close the documentation*: it sets `status: for-human-review` and
`documented_at` together, so the finished project waits for its owner instead of staying `done`.
That page is the one source of the call, so it is not repeated here. Four rules hold:

- Only you, the orchestrator, make it. The librarian never moves a status or sets `documented_at`,
  and neither does a builder or a reviewer.
- The steps around it do not change: read the docs back first (no doc, no call), append the
  `CHANGELOG.md` line, and never move a project that was not reviewed.
- A refusal from the server is reported to the user in the server's words. Never fall back to a
  plain `documented_at` stamp on your own.
- After it works, say the project is "waiting for human review", never "done". Step 7 closes no
  goal over it.

On a local board and on a 4.0.x server the project ends `done`, as before.

---

## Step 7 — Goals that may be complete

**The board closes goals by itself.** A goal is complete when it has a done project, every project
is done or cancelled and every done project is documented. When a project becomes done or cancelled
or gets `documented_at`, the board closes a complete goal whose `auto_close` is on (the default). You
close nothing here by default.

```sql
SELECT id, auto_close, success_criteria, title FROM v_goals_complete;
```

`v_goals_complete` lists every complete goal that is still open, with its switch. A row can be a
standing goal (`auto_close` 0, which the board leaves to a person) or a goal with `auto_close` 1 that
the board has not closed. The second kind is not a fault: the board closes a goal only when a project
changes, so a goal that was complete before the upgrade, or one you reopened, stays open. Offer every
row the same way.

**Check-in only:** for each row, show the goal, its `success_criteria` and its projects, then
`AskUserQuestion`: **Close the goal** (read the goal first, because the board may have closed
it: `UPDATE goal SET status = 'done' WHERE id = ? AND status IN ('open', 'in-progress') RETURNING
id, status`. Zero rows back means the goal was already closed or cancelled: read it, tell the user,
write nothing) · **More is needed** (ask what is missing, spawn `guild:project-manager` with
*projects* and the answer, go to Step 2) · **Not now**.

A shift never closes a goal. It lists the rows in its report, "close it by hand if you agree".

A goal that holds a project waiting for human review (Kumiai 4.1 or later) is **not complete**: the
board does not close it, `v_goals_complete` does not list it, and you never offer to close it. Say
that the goal waits on its project and on the owner.

---

## Step 8 — Wrap up

```
Session summary
===============
Projects approved: {n}   built: {n}   stopped: {n}   reviewed: {n}   documented: {n}
Plans done: {n}   failed: {n}   cancelled: {n}   Issues filed: {n}

Goals
  GOAL-001 Build a CMS — 2 of 4 projects done, 1 cancelled
    PROJ-002 User registration — in progress, 3 of 5 requirements done
```

**On Kumiai 4.1 or later** the first line of the summary gains `waiting for human review: {n}`, beside
`reviewed` and `documented`, and a goal with such a project adds "{n} for review" to its line. On a
local board and on a 4.0.x server the line has no such field.

**Put these at the top, when any is non-empty:**

- projects waiting for approval (`v_projects_proposed`), the stopped ones first
- complete goals that are still open (standing goals, and goals the board has not closed)
- stuck plans, with their issue (`v_plans_stuck`)
- plans nobody can run, with the missing capability. The fix is an agent file that declares it.
- open issues left after the second review, for the user (on Kumiai 4.1 or later also a project sent
  back that sits at the cap, with the Send back reason)
- projects waiting for human review, each by name and since when (`v_projects_for_human_review`,
  Kumiai 4.1 or later). They wait for their owner, never count as finished here, and nothing in
  this session clears them
- blocked plans, with what they wait on (`v_plans_blocked`)

Then stamp the check-in, **last**:

```sql
UPDATE guild_state SET value = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
 WHERE key = 'last-checkin' RETURNING key, value;
```

## Key rules — the checklist

1. Define, then propose, then the user approves **the project** once, then build. Never build a
   project that is not `approved`. The database refuses it.
2. One builder runs the project unless plans have separate files and no dependency. A workflow
   only for a large project, and in a check-in only after the user agrees.
3. Builders change how they build. They stop the run only when a requirement itself is wrong,
   and then the project goes back to the user.
4. A failure is an `execution` issue and the plan stays `in-progress`. Never retry silently.
5. A fresh reviewer who built nothing reviews the finished project. Fixes need no new approval.
   One fix round, one more review, then the rest goes to the user.
6. The librarian documents after review.
7. The board is the record. Read it, not the agent's report.
8. The board closes a goal by itself unless its `auto_close` is off. A standing goal closes only on a
   person's word.
9. Dropped work is cancelled with a reason, at the highest dropped row. Never rename it.
