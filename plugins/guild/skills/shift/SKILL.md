---
name: shift
description: >
  This skill should be used when the user asks to "work a shift", "start a shift",
  "run unattended", "keep working while I'm away", "guild shift", "take the night
  shift", "work the board while I'm out", "run autonomously", "keep going without me",
  "work overnight", "run until you need me", or any request for the guild to keep
  working with nobody watching. Runs the check-in flow with no user: approves a finished
  project on its own under strict rules, writes missing projects, requirements and plans
  without interviews, builds approved projects, reviews and documents them, commits each
  built project on its own branch, and stops when the budget runs out or only the user can
  move the board forward.
version: 7.0.0
user-invocable: true
allowed-tools: Bash(tursodb *), Bash(git *), Bash(python3 *), Bash(orca *), mcp__plugin_guild_kumiai__*, mcp__kumiai__*, mcp__claude_ai_kumiai__*, mcp__plugin_guild_linear__*, mcp__linear__*, mcp__claude_ai_Linear__*
---

# Guild Shift — the check-in flow with nobody watching

**A shift is `guild:check-in` with the user taken out.** It runs the same flow: define,
approve, build, review, document. Read `guild:check-in` and follow it exactly, including its
two references. This page only says **what changes when nobody is there.**

**Load `guild:warehouse` before the first step.** At 3am nobody notices a swallowed error, so
read every `RETURNING` and every error line.

**Backend:** `local`, `kumiai` or `linear`, as in `guild:check-in`. On `backend: kumiai` every block of SQL
on this page has a call of the same name in `check-in/references/board-kumiai.md` (see its
section *Shift*): the shift events are `record_event`, the budget reads are `list` and
`fingerprint`, and the approval is `approve_project` with `actor` and `approved_by`
`orchestrator`. The contract gate is check-in's Step 1.1b (a Kumiai 4.x server, `references/kumiai.md`
0.6): a shift on any other major stops and reports it. A shift reads nothing more of its own: it
takes the session facts **finish-as** and **close-as** that check-in's Step 1.1b recorded
(finish-as `for-human-review` on contract 4.1 or later, `done` on a 4.0.x server and on a local
board; close-as `close-issue` on contract 4.2 or later, `update-issue` before) and keeps them for the
whole shift. A shift never sets up a board, on either backend.

**On `backend: linear`** the shift runs check-in Steps 1.1 to 1.3 on Linear, and every block of SQL on
this page has a call of the same name in `check-in/references/board-linear.md` (see its section
*Shift*): the shift records and the stall counter are comments on one Initiative, the budget reads
come from the helper script, and the approval is the write sequence of that page's *Propose, approve,
send back* with `approved_by` `orchestrator`. The setup checks and their exact messages are in
`guild:check-in` Step 1.1, Linear branch, and are not repeated here: a missing part is a stop with that
message. A shift never sets up a board, never writes `.guild/config.yaml` and never creates a label. The
git rules, the quarantine, the budget and the rule that `NEEDS INPUT:` is a failed plan are the same.
The table of what a shift may and may not do below covers Linear too: no creating, changing, cancelling
or closing a goal (an Initiative), no marking an issue Canceled except to close an issue found open on
cancelled work with a reason, and no deleting anything. A shift never writes a local state file and
never opens `.guild/guild.db` on Linear.

On Linear a finished project waits for human review as the Project status `In Review`, and no label marks
it. Mark done is the owner setting Completed, and Send back is the owner setting In Progress and writing a
`Send back:` comment. A shift does neither (`board-linear.md` § *Close the documentation*).

## What changes without the user

| Check-in step | In a shift |
|---|---|
| 1.1 a board below version 11 | Stop and report it. Never archive a board on your own. |
| 1.1 a version 12 or 13 board | Run `upgrade-12-to-13.sh` (a 12 board) and then `upgrade-13-to-14.sh` without asking and say so in the report (the second closes the issues already open on cancelled work: say how many), or stop with the script's message if one fails (each backs the board up first and swaps in only a verified copy). |
| 1.1 a version 11 board | Stop and report it, and name `upgrade-11-to-12.sh`, which is run by hand. A shift never runs it. |
| 1.5 route | No question. Run the flow. No open goal ends the shift as `idle`. |
| 2 define | The project-manager **does not interview**. Every prompt says `MODE: shift`. |
| 3 approve | **The orchestrator approves a project**, only under the rules below. It never denies. |
| 4.1 workflow shape | Never. Use **parallel** instead. |
| 4.4 `NEEDS INPUT:` | Cannot be answered. The plan is recorded as **failed**, with the questions as the reason. |
| 4.5 a requirement stop | The project goes to `proposed` and **waits for the user**. A shift never approves it again. |
| 6 document | On Kumiai 4.1 or later (finish-as `for-human-review`) the shift makes the one call of `board-kumiai.md` § *Close the documentation*, as check-in does, and the project waits for human review. A refusal goes in the morning report in the server's words, never retried as a plain `documented_at` stamp. The librarian is skipped only when every doc of the project is as new as the review (an earlier call was refused): then the shift retries the call once, as that page says. A project the owner sent back always gets its docs refreshed. On a local board and on a 4.0.x server the project ends `done`. |
| 5.4 fix round | One round, as in check-in: the done project goes back to `in-progress` first (on Linear the requirement of each fix plan goes first: `board-linear.md` § *Reopen for fixes*), clearing `reviewed_by`, `reviewed_at` and `documented_at`, then the fix plans run. What is left waits for the user. |
| 5.4 after a Send back | The shift finds it in check-in's Step 1.3 (*Projects the owner sent back*), which it runs, and acts as check-in's Step 5.4 says (the one statement): on Kumiai 4.1 or later a project the owner sent back is filed as a `user` issue and gets the one fix round when `review_rounds` is 0 or 1. At `review_rounds` 2 the shift writes no fix round and runs no third review: it lists the project, with every open issue and the Send back reason, under what waits on the user, and never loops. |
| a project waiting for human review | A shift never marks it done, sends it back or cancels it, writes nothing under it and starts no agent for it. It lists it under what waits on the user. |
| 7 goals complete | A shift never closes a goal by hand. It lists every complete goal that is still open, with its switch ("close it by hand if you agree"). |
| dropped work | A shift cancels and reopens nothing on its own. It never renames work and never leaves dropped work open without saying so: it lists work that looks dropped in the report, for the user to cancel (check-in's *Dropped work*). |

## Before you walk away — what you are authorizing

Say this to the user **before the shift starts**. They are handing an unsupervised process their
working tree.

| A shift MAY | A shift MAY NOT |
|---|---|
| Write projects, requirements and plans for open goals | Create, change, cancel or close a goal |
| Approve a project that meets the rules below | Deny a project, or approve one that fails the rules |
| Build approved projects | Answer a question on the user's behalf |
| Write one round of fix plans for review findings | Cancel or reopen any work, or clear a project that waits for human review (Mark done, Send back, cancel) |
| Close an issue found open on cancelled work, with a reason (`close_issue` on Kumiai 4.2.0 or later, the old way before, the SQL of `board-sql.md` on a local board) | Mark an issue `wontfix` by hand for any other reason without the owner's word. The board closes the issues of cancelled work itself, and the user closes the rest with the tool (or the SQL) |
| Review and document finished projects | Archive or delete a board, or any row (the version 12 to 13 and 13 to 14 upgrades are the exceptions) |
| Upgrade a version 12 or 13 board to version 14 (backed up first) | Restore a backup, or touch a board that is not local |
| Commit each built project on a shift branch | Commit to the default branch, push, or rewrite history |
| File issues | Create an agent file, or start a workflow |

None of this is enforced by anything. SQL has no identity, git has no allowlist, and
`guild_state.actor` is a label. Every line is a promise you keep.

---

## Step 1 — Preflight

```bash
export PATH="$HOME/.turso:$PATH"
[ -f .guild/config.yaml ] || echo "no guild here"
```

No guild → say so and stop. Use `-m list` for every query. Run check-in Steps 1.1 to 1.3, then
read, writing nothing:

```sql
-- is a shift already open? An open shift is a `started` with no `ended`.
SELECT eo.subject_id, eo.ts, eo.payload FROM event eo
 WHERE eo.subject_type = 'shift' AND eo.verb = 'started'
   AND NOT EXISTS (SELECT 1 FROM event ec
                    WHERE ec.subject_type = 'shift' AND ec.verb = 'ended'
                      AND ec.subject_id = eo.subject_id)
 ORDER BY eo.ts DESC, eo.id DESC LIMIT 1;

SELECT fact, value FROM v_brief;

-- issues filed on cancelled work: they stay open, and no list the guild reads shows them
SELECT i.id, i.status, w.level, w.row_id, w.cancelled_key, i.title
  FROM v_issue_cancelled_row w JOIN issue i ON i.id = w.issue_id
 WHERE i.status IN ('open', 'in-progress') ORDER BY i.id;
```

```bash
f=.guild/.gitignore; all=$(git status --porcelain --untracked-files=all)
[ -z "$all" ] || {
  [ "$all" = "$(git status --porcelain --untracked-files=all -- "$f")" ] && [ -f "$f" ] &&
  [ "$(git show "HEAD:./$f" 2>/dev/null | grep -vxF 'guild.v*'; echo x)" = "$(grep -vxF 'guild.v*' "$f"; echo x)" ] &&
  [ "$(git show "HEAD:./$f" 2>/dev/null | grep -cxF 'guild.v*')" -le "$(grep -cxF 'guild.v*' "$f")" ]
} || echo "working tree is dirty"
```

It prints nothing when the tree is clean. The tree counts as clean when `git status --porcelain`
prints nothing, or prints only `.guild/.gitignore` and the whole difference from HEAD in that file
is added `guild.v*` lines (a new file that holds only `guild.v*` also counts). The upgrades from
schema 11 to 12, from 12 to 13 and from 13 to 14 make that change, and it can be left by an earlier shift that ended without a
commit.

- **A shift is already open** → resume it with the budget in its `started` payload.
- **The working tree is dirty** (the command printed `working tree is dirty`) → stop with reason
  `operator` and say what is dirty. The one change that does not count as dirty is the one above:
  `.guild/.gitignore` with only added `guild.v*` lines, in every shift, not only the shift that ran
  the upgrade. The shift puts that file in the first commit it makes on its branch. Never stash,
  commit or clean the user's work.
- **No open goal** → stop with reason `idle`. A shift never invents a goal.
- **An issue is filed on cancelled work** (the last query lists a row, or, on Kumiai 4.2.0 or later,
  `check_invariants` returns the breach `issue-open-on-cancelled-work`; below 4.2.0 skip it) → close
  each one without asking, with the close of check-in's `references/board-sql.md` (local) or
  `references/board-kumiai.md` (Kumiai) and a reason such as "PLAN-014 is cancelled: the issue was
  filed on cancelled work". It is the only write of the preflight, it is the orchestrator's, and it
  is not a plain move to `wontfix` (S4 allows a close with a reason on cancelled work). Keep the
  keys for the morning report.

**On `backend: linear`** the preflight reads, and closes the issues filed on cancelled work, which is its
one write. It reads from the helper script and the Initiative comments (`board-linear.md` § *Shift*):
whether a shift is open (a `fact:shift-start` comment with no `fact:shift-end` of the same id), `brief`,
and `issues_open_on_cancelled_work`, which are closed with a reason. No open goal (no Initiative, or every one Completed) is `idle`, and the shift never creates an
Initiative. Two Initiatives that each hold an open start record are a stop: report and write nothing.
The git check above is unchanged.

**Agree the budget before the first step.** Defaults: **3 projects** and **120 minutes**. If the
user did not name one, ask once with `AskUserQuestion`, then never again. The budget is fixed when
the shift opens.

### Open the shift

The `started` and `ended` events are the only hand-written rows in `event`:

```sql
PRAGMA foreign_keys = ON;
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';

INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
SELECT strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), 'orchestrator', 'started', 'shift',
       'SHIFT-' || strftime('%Y%m%dT%H%M%SZ', 'now'),
       json_object('max_projects', 3, 'max_minutes', 120,
                   'branch', 'guild/shift-' || strftime('%Y%m%dT%H%M%SZ', 'now'))
 WHERE NOT EXISTS (SELECT 1 FROM event eo
                    WHERE eo.subject_type = 'shift' AND eo.verb = 'started'
                      AND NOT EXISTS (SELECT 1 FROM event ec
                                       WHERE ec.subject_type = 'shift' AND ec.verb = 'ended'
                                         AND ec.subject_id = eo.subject_id))
RETURNING subject_id, ts, payload;

INSERT INTO guild_state (key, value) VALUES ('shift:events', '0')
ON CONFLICT(key) DO UPDATE SET value = excluded.value;
```

Zero rows back means a shift was already open. Read it and use its budget.

**On `backend: linear`** the start record and the stall counter are two comments on the Initiative of the
goal the shift works first, written with the MCP tools and read back. The shift id is `SHIFT-` and the
compact UTC time (for example `SHIFT-20261210T220000Z`), and the start record holds the Initiative title, `max_projects`,
`max_minutes` and the branch `guild/shift-20261210T220000Z`, which has the same time. The stall counter is
the one allowed form of recipe 4.21 (unconfirmed: the run of 2026-12-10 did not use it). After a
timeout read the Initiative comments before writing again (`board-linear.md` § *Shift*). The defaults, 3
projects and 120 minutes, and the one budget question are unchanged.

### The branch

One branch per shift, named in the `started` payload.

```bash
default=$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||')
default=${default:-$(git config --get init.defaultBranch || echo main)}
git switch -c "guild/shift-<ts>" 2>/dev/null || git switch "guild/shift-<ts>"
```

**Never commit while the default branch is checked out.** The git commands a shift may run are
exactly: `status`, `rev-parse`, `symbolic-ref`, `config --get`, `branch`, `switch`, `diff`, `log`,
`show` (read only, used by the clean-tree command in Step 1), `add -- <paths>`, `commit`,
`checkout -- <paths>`. Never `push`, `fetch`, `pull`, `rebase`,
`reset`, `stash`, `tag`, `cherry-pick`, `worktree`, or anything with `-f` or `--force`.

---

## Step 2 — Approve a project, by the orchestrator

For each row of `v_projects_proposed`, approve it **only when all of these hold**:

1. **It never stopped.** No `requirement` issue was ever filed against it. The user alone decides
   about a project whose requirement was found wrong.
   ```sql
   SELECT COUNT(*) FROM issue WHERE project_id = 'PROJ-002' AND source = 'requirement';  -- must be 0
   ```
2. **Every requirement has acceptance criteria**: a body that says how to check it. A one-line
   body is not a requirement.
3. **Every plan has a capability the roster covers** (`roster.py --covers`), and every plan it
   depends on exists.
4. **It fits one agent.** `stop_issues` is 0 and no strategist reported `TOO BIG`.

```sql
UPDATE project SET status = 'approved', approved_by = 'orchestrator', approved_at = <now>
 WHERE id = 'PROJ-002' AND status = 'proposed'
RETURNING id, status, approved_by;
```

A project that fails a rule stays `proposed` for the user, and the report names the rule. Rule 3
failing is a roster gap. The fix is an agent file, which a shift never writes.

**On `backend: linear`** the four rules are unchanged. Rule 1 reads the issues of the project with the
source label `requirement`, and the approval is the three writes of `board-linear.md` § *Propose, approve,
send back* with `approved_by` `orchestrator` (the record, then Planned, then the comments).

---

## Step 3 — Build, then commit each project

Run check-in Steps 4 to 6 as written. Three things change.

### 3.1 Commit each built project

When a project is `done`, commit **only the files of its done plans**, one commit per project:

```bash
git add -- src/routes/signup/+page.svelte src/lib/server/users.ts
git commit -m "$(printf 'feat(registration): sign-up form\n\nGuild-Project: PROJ-002\nGuild-Plans: PLAN-014, PLAN-015\n')"
```

Use Conventional Commits for the subject. If the agent reported touching other files, stage them
too, and only when no running plan lists them. A fix round adds a second commit.

On Kumiai 4.1 or later a project that ends waiting for human review counts as built, reviewed and
documented: its done plans are committed as above, and it counts as one of the shift's projects for the
budget (Step 4).

### 3.2 Quarantine a failed plan's edits

When a plan fails, after filing its `execution` issue, move its partial edits aside so the next
step starts from a clean tree. Commit the files of the plans that are `done` first. Never delete
the rest:

```bash
q=".guild/quarantine/PLAN-014-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$q"
git diff -- <the failed plan's files> > "$q/partial.diff"
git checkout -- <the failed plan's files>
```

Files the plan created are **moved** into the quarantine folder, not removed. Put the folder path
in the issue's body. A stuck plan whose fix is done is set back to `open` once. If it fails a
second time, leave it for the user.

### 3.3 A file collision stops new work

If a finished plan changed a file that a still-running plan lists, two agents wrote one file. Stop
starting builders, let the running ones finish and record them, file a `discovered` issue naming
both plans and the file, and end the shift with reason `collision`. **Leave the tree exactly as it
is.** Reconciling it is the user's job.

---

## Step 4 — The stop check, after every recorded result

```sql
-- projects started this shift
SELECT COUNT(DISTINCT subject_id) FROM event
 WHERE subject_type = 'project' AND verb = 'moved'
   AND json_extract(payload, '$.to') = 'in-progress'
   AND ts >= (SELECT ts FROM event WHERE subject_type = 'shift' AND verb = 'started'
                AND subject_id = 'SHIFT-…');

-- minutes spent
SELECT CAST((julianday('now') - julianday(
         (SELECT ts FROM event WHERE subject_type = 'shift' AND verb = 'started'
            AND subject_id = 'SHIFT-…'))) * 1440 AS INTEGER);

-- events since the shift opened, for the stall check
SELECT COUNT(*) FROM event
 WHERE ts >= (SELECT ts FROM event WHERE subject_type = 'shift' AND verb = 'started'
                AND subject_id = 'SHIFT-…');
```

**Budget reached** → start no new project, fill or review. Let running agents finish, record
them, then stop.

**Stall check.** When no agent is running, compare the event count with
`guild_state['shift:events']`. The same number twice in a row means the loop is spinning: stop
with `infrastructure`. Write the key back every time.

**Stop on the first of these, in this order:**

| # | Reason | When |
|---|---|---|
| 1 | `collision` | Step 3.3 |
| 2 | `infrastructure` | the stall check fired, or an agent never reported back |
| 3 | `max-projects` | projects started ≥ `max_projects` |
| 4 | `max-minutes` | minutes ≥ `max_minutes` |
| 5 | `needs-user` | nothing can run, and something waits on the user: projects the rules would not approve, stopped projects, issues left after the second review, stuck plans, standing goals that look complete, projects that wait for human review |
| 6 | `idle` | nothing can run and nothing waits on the user |
| 7 | `operator` | the user ended it |

`needs-user` is the shift succeeding. It did everything it was allowed to and stopped at a
decision only a person can make.

**On `backend: linear`** the seven reasons, their order and their rules are the same. The counts come from
the helper script and the comments of the Initiative (`board-linear.md` § *Shift*): projects started are the
distinct projects with a `move` comment into In Progress newer than the start record, minutes are the
`generated_at` of the script minus the time of the start record, and the stall count is compared with the
counter comment and written back as a new comment every time. No count is kept in a file. An Initiative
that holds the records and was closed or cancelled during the shift is `infrastructure`.

### Close the shift

```sql
INSERT INTO event (ts, actor, verb, subject_type, subject_id, payload)
SELECT strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), 'orchestrator', 'ended', 'shift',
       eo.subject_id,
       json_object('reason', 'needs-user', 'note', CAST(x'<hex>' AS TEXT),
                   'projects', 2, 'minutes', 48)
  FROM event eo
 WHERE eo.subject_type = 'shift' AND eo.verb = 'started'
   AND NOT EXISTS (SELECT 1 FROM event ec
                    WHERE ec.subject_type = 'shift' AND ec.verb = 'ended'
                      AND ec.subject_id = eo.subject_id)
 ORDER BY eo.ts DESC, eo.id DESC LIMIT 1
RETURNING subject_id, payload;
```

`reason` comes only from the table above. The morning report and `guild:brief` read it back.

**On `backend: linear`** the end record is a `fact:shift-end` comment on the same Initiative, with the
shift id, the reason from the table above, a note, the projects and the minutes, read back.

---

## Step 5 — The morning report

Its window starts where the shift started:

```sql
SELECT json_object('ts', ts, 'actor', actor, 'verb', verb, 'type', subject_type,
                   'id', subject_id, 'title', subject_title, 'phrase', phrase)
  FROM v_recent_activity
 WHERE ts >= (SELECT ts FROM event WHERE subject_type = 'shift' AND verb = 'started'
               ORDER BY ts DESC, id DESC LIMIT 1);

SELECT id, stop_issues, title FROM v_projects_proposed;
SELECT id, issue_id, issue_title, title FROM v_plans_stuck;
SELECT id, wait, title FROM v_plans_blocked;
SELECT id, project_id, source, severity, title FROM v_open_issues;
SELECT id, auto_close, success_criteria, title FROM v_goals_complete;
```

On Kumiai 4.1 or later also read `v_projects_for_human_review` (`board-kumiai.md`).

The issues the preflight closed on cancelled work go in the report too, by key, under what got done
("Closed ISSUE-020: filed on cancelled work").

**On `backend: linear`** the same facts come from the helper script, run with the time of the start record
as `last_checkin` (`board-linear.md` § *Shift*): `recent_changes`, `projects_proposed`, `plans_stuck`,
`plans_blocked`, `open_issues`, `goals_complete`, `projects_for_human_review` and `projects_sent_back`.
The issues closed on cancelled work are listed by key. A project that ends waiting for human review (on
Linear, the Project status `In Review`, seen on 2026-12-10) goes under what waits on the user.

Say it in this order, naming things rather than counting them:

1. **Why it stopped**, in one sentence.
2. **What waits on the user**: projects it would not approve and which rule failed, stopped
   projects with the requirement a builder found wrong, issues left after the second review, stuck
   plans with their quarantine folder, every complete goal that is still open, with its
   switch ("close it by hand if you agree"). On Kumiai 4.1 or later also every project that waits
   for human review (by name, since when), and every project the owner sent back that sits at the
   cap of two rounds, with its open issues and the Send back reason. A project sent back inside the
   shift window counts as started for the budget (the contract's rule): the report says so when it
   applies, and it is not a fault.
3. **What got done**: projects built with their commits, reviewed and documented, docs written. A
   project that ends waiting for human review is listed under what waits on the user, by name, and
   not here as done.
4. **What it would do next.**

"PLAN-014 failed twice; its edits are in `.guild/quarantine/PLAN-014-…`" is a report. "1
failure" is not.

## Arming it, and notifying on it

Running shifts on a schedule, and push notifications when a shift needs the user, are both
opt-in. Set them up only when asked: `references/automation.md`.

## Rules — the checklist

1. A shift is check-in without the user. Follow check-in. This page only lists the changes.
2. Approve only under the Step 2 rules. Never deny, never answer for the user, never close a
   goal, never cancel work, never approve a project that came back from a stop.
3. One fix round per project, as in check-in, and none for a project sent back at the cap of two
   rounds (it goes to the owner). Never clear a project that waits for human review.
4. Commit each built project on the shift branch, its files only. Never push, never commit to
   the default branch.
5. Quarantine a failed plan's edits. Never delete them.
6. The budget is fixed when the shift opens.
7. `started` and `ended` are the only hand-written events.
8. End with the reason first, then what waits on the user.
