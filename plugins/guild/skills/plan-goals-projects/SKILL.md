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
  document it.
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
- `references/board-sql.md` — the writes as tables, columns and guards: ids, approval, shape, stops, issues, reviews
- `references/board-kumiai.md` — the same writes as tool calls, on `backend: kumiai`
- `references/board-linear.md` — the same writes as `orca linear` commands and Linear MCP calls, on
  `backend: linear`
- `references/setup.md` — Step 1.1: connect to the board, set it up, upgrade an old local board
- `references/define-and-approve.md` — Steps 2 and 3: write what is missing, propose, approve
- `references/execute.md` — Step 4: shape, agents, builders, results, a wrong requirement
- `references/review.md` — Steps 5.1 to 5.3: reviewers, findings, the decision
- `references/goals-and-wrap-up.md` — Steps 7 and 8: complete goals, the summary, the stamp
- `references/cancel.md` — dropped work: cancel it, bring it back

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

**On Linear** (`backend: linear`). The rules above are not reworded. This is what stands in for each rule
that is wrong on Linear, and every section named here is in `references/board-linear.md`:

- **Rule 2:** Linear has no views. Claude works out each list from the rows read, by the rules of the
  warehouse's `references/linear.md` 1.8 (*The lists*). Never decide a list another way.
- **Rule 3:** Linear has no triggers. The orchestrator applies the roll-up moves worked out by `linear.md`
  3.7, and
  no one else rolls up (*Roll up the status*). Linear may lag by one step during a long build.
- **Rule 7:** there is no `RETURNING`. Read the row, check that its status is the `from` of the move,
  write, read it back, and write the move comment last (*Roll up the status*, *Move comments*).
- **Rule 8:** Linear does not refuse a reviewer who built a plan. Check the claim comments of the
  project first (*Review scope*).
- **Rule 10:** a project waits for human review when its Project status is `In Review` and its Guild
  record holds `reviewed_by`, `reviewed_at` and `documented_at`. You set `In Review` only in the closing
  write and never take it off, and the roll-up never moves a project into or out of it. You never move
  the project to Completed or Canceled except as the user says in a check-in (cancel only), and you never
  touch its stamps. Mark done (the owner sets Completed) and Send back (the owner sets In Progress and
  writes a `Send back:` comment) are the owner's (*Close the documentation*, *After a Send back*).
  `In Review` was seen on 2026-12-10.
- **The approval** is asked in the chat first and only then written: the record, then Planned, then the
  approval comment (*Propose, approve, send back*).
- **Every status move** gets a move comment (*Move comments*).
- **Any other refusal of the database** (an approval needs a proposed project, a plan starts only in an
  approved or running project, a cancel carries a reason, no child under a cancelled or waiting parent)
  is a check you make first, in the words "Linear will not refuse this: check it first".

## Dropped work — cancel it, with a reason

Work that will not be built is **cancelled** with a reason of 1 to 500 characters, at the highest row that is dropped, and never renamed or left open. Only you (and the user) cancel. **Read `references/cancel.md` before you cancel or bring back any row**: it has the cascade, reopening, issues a cancel closes, dependants, and the Linear differences.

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
a `kumiai:` or `linear:` block: then it is not `local`, so stop and ask the user which backend the board uses.
Any value other than `local`, `kumiai` and `linear` is a stop that names the value.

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
- **`linear`** — the board is the Linear team named by the `linear:` block of `.guild/config.yaml`.
  **There is no SQL.** Load `references/board-linear.md` and the warehouse's `references/linear.md`.
  Every block of SQL in this skill has a section of the same name in `board-linear.md`. The tool split:
  `orca linear` does everything it can, and the Linear MCP tools are used only for projects,
  initiatives, documents, label creation and comments on projects and initiatives. A `backend: linear`
  with no team in the `linear:` block is a stop that tells the user to fix `.guild/config.yaml`. The
  config is read by the reader of `linear.md` section 0.1, and this skill carries no second copy of it.
  The MCP argument names and the Project and Initiative status words, the Project status `In Review`
  included, follow `linear.md` 0.3 and 0.5. The run of 2026-12-10 settled the argument names and the
  Project status `In Review`; a second run settled the Project statuses Planned, Completed and Canceled
  and the five Initiative statuses.
  Never open `.guild/guild.db`, and never fall back to `tursodb`, to Kumiai tools or to a copy of the
  board when a Linear tool is missing: stop and say so.

The prefix of a Kumiai tool depends on how the server is connected: `mcp__plugin_guild_kumiai__`
(shipped with the plugin), `mcp__kumiai__` (added with `claude mcp add --scope project`) or
`mcp__claude_ai_kumiai__` (the claude.ai connector). Other text in this skill names a tool bare.
When no tool of any of the three prefixes exists, stop, say that no Kumiai tool is connected, and
show this line with `<url>` from `kumiai.url` in the config (default `https://kumiai.hirokata.dev`):

```
claude mcp add --scope project --transport http kumiai <url>/mcp
```

The plugin ships a `kumiai` server, so signing in with `/mcp` is usually enough.

On `backend: linear` the Linear MCP tools also come under three prefixes (`linear.md` section 0.2), and
one prefix is used for the whole run.

On Kumiai a builder claims, logs and finishes its own plans with `claim_plan`, `log_plan` and
`finish_plan`, and the builder does not file the `requirement` issue itself: it reports the
requirement and you call `stop_project` (Step 4.5). A `CONFLICT` can also be a deadlock: when its
message says nothing was written and to retry, repeat the call once or twice, then report it.
`update_goal` with `status: open` on an open goal changes nothing, and an `in-progress` goal is never
moved back to `open`.

---

## Step 1 — Set up and report

### 1.1 The board

**Read `references/setup.md` and follow it now**, for every backend. It holds the Kumiai checks (a to d, and the session facts **finish-as** and **close-as** that `contract-gate.py` prints), the Linear setup check with its seven messages, the first check-in on each backend, and the local schema version check with its upgrades. Do not go on to 1.2 until it passes. A shift runs it too, but never sets up a board.

### 1.2 The roster

The roster is the frontmatter of every subagent available to the user. Read it fresh each
session and keep the output:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/roster.py"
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

**On `backend: linear`** the running plans and the projects the owner sent back are the lists
`plans_running` and `projects_sent_back`, worked out from the rows (`linear.md` 1.8.2). Settle the Send backs first, then apply the roll-up once (`board-linear.md` § *Set up and report
(Steps 1.1 to 1.4)*, § *After a Send back*, § *Roll up the status*).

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
cancelled.) An issue filed on cancelled work afterwards stays open, and `v_open_issues` and
`v_brief` leave it out, so nothing else would ever close it. **Close it now.** The last query above lists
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

**On Linear, add one line instead:** "Linear team <key>: finished projects wait for human review, issues
are closed with a reason". The Kumiai contract text, `contract-gate.py`, finish-as and close-as are not
used on Linear: Linear always finishes a project into human review, as the Project status `In Review`
(`references/board-linear.md`, *Close the documentation*). A project there waits for its owner: Mark done
is the owner setting Completed, and Send back is the owner setting In Progress and writing a `Send back:`
comment.

**On `backend: linear`** every read of this report is a list worked out from the rows (`linear.md` 1.8.2), and each issue filed
on cancelled work is closed with a reason (`board-linear.md` § *Set up and report (Steps 1.1 to 1.4)*,
§ *Close or reopen an issue*).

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

**Read `references/define-and-approve.md` now and follow its Step 2.** Spawn one project-manager or strategist per missing item, in parallel, and repeat until nothing is missing. Then propose each fully written project whose plans the roster covers (2.1).

## Step 3 — Approve: the one decision

Follow Step 3 of `references/define-and-approve.md`. **Check-in only:** one `AskUserQuestion` per proposed project (Approve, Request changes, Drop it, Not now). There is no per-plan approval. A shift approves by the rules of `guild:shift`.

---

## Step 4 — Execute approved projects

**Read `references/execute.md` now and follow it.** Build one project at a time. Pick the shape (**single** unless a rule says otherwise, 4.1), match each group to a roster agent (4.2), start the builders in the background (4.3), and read the board, not the report, for each result (4.4). A wrong requirement stops the project and sends it back to the user (4.5). After each result, look again (4.6).

---

## Step 5 — Review

A finished project (`status = 'done'`, `reviewed_at` empty) is reviewed by an **independent
reviewer**. A reviewer never built any plan of the project.

### 5.1 to 5.3 Pick the reviewers, file the findings, decide

**Read `references/review.md` now and follow it.** One fresh `guild:reviewer` by default (one per lens for a large project), never you. Merge the findings, file each as a `review` issue, close the review, then decide: no open issue to fix → Step 6; `review_rounds` 1 with issues → Step 5.4; `review_rounds` 2 → Step 6, and the open issues go to the user.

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

**On `backend: linear`** see `board-linear.md` § *Reopen for fixes*, and § *After a Send back* for a
project the owner sent back.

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

**On `backend: linear`** the closing write sets the Project status `In Review` and records
`documented_at` in one write, then writes the comments, and after it the project is "waiting for human
review" (`board-linear.md` § *Close the documentation*). Mark done is the owner setting Completed. Send
back is the owner setting In Progress and writing a `Send back:` comment. If the write is refused because
the workspace has no such Project status, message 7 of Step 1.1 is shown.

---

## Step 7 — Goals that may be complete

The board closes complete goals by itself unless `auto_close` is off. **Follow Step 7 of `references/goals-and-wrap-up.md`** for the goals `v_goals_complete` still lists. A shift never closes a goal, and a goal that holds a project waiting for human review is not complete.

## Step 8 — Wrap up

**Follow Step 8 of `references/goals-and-wrap-up.md`:** the session summary, the items that go at the top, then stamp `last-checkin` **last**.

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
