---
name: brief
description: >
  This skill should be used when the user asks for "guild status", "board status",
  "what's the status", "show the board", "what's on the board", "project status",
  "show guild", "guild board", "what's happening", "brief me", "guild brief",
  "where are we", "what changed", "what moved since last time", "what should I
  work on next", or any read-only request for the state of the guild. Narrates a
  real briefing: direction, what the user must decide, what is being built, which
  plans failed and why, the open issues by severity, what moved since the last
  check-in, and what to do next. It never starts a work session.
  Also reads a Linear board (`backend: linear`) through the helper script, and writes nothing there
  either.
version: 7.0.0
user-invocable: true
---

# Guild Brief — the narrated read of the board

Read-only. This skill reports. It never starts an agent, never moves a status and never
writes a row. To start work, the user says `guild:check-in`.

Load `guild:warehouse` for the connection steps. Everything below is a `SELECT`. Turn the
rows into a briefing a person can act on.

On `backend: linear` there is no `SELECT`: the rows come from Linear and the helper script (**On Linear**
in Step 2), and the briefing is the same.

## Step 1 — is there a guild?

```bash
[ -f .guild/config.yaml ] || echo "no guild here"
```

If it is missing, say this and stop:

```
No guild board found. Run /guild:check-in to initialize and start your first work session.
```

## Step 2 — read the board

If `.guild/config.yaml` says `backend: kumiai`, skip the rest of this step and read **On Kumiai**
below. Everything after it (Steps 3 and 4) is the same on all backends.

If it says `backend: linear`, skip the rest of this step as well and read **On Linear** below. Steps 3
and 4 are the same on Linear.

Check the board version first. Version 13 still runs, with a one-line hint to upgrade to 14, version
12 needs the upgrades to 13 and then 14, version 11 needs the by-hand upgrade to 12 first, and below
11 needs a fresh start. Only `guild:check-in` does any of them:

```bash
export PATH="$HOME/.turso:$PATH"
tursodb -q -m list .guild/guild.db "SELECT version FROM schema_version WHERE id = 1"
```

- **13** → run `brief.sql` as for 14 (it reads only views that exist at 13), and add one line at
  the end of the brief: "This board is at version 13; run `/guild:check-in` to upgrade it to
  version 14." The brief never runs the upgrade, because it is read-only.
- **12** → do not run `brief.sql`. Say: "This board is at version 12 and needs the upgrades to
  version 13 and then 14. Run `/guild:check-in`, which offers them." Stop.
- **11** → do not run `brief.sql`. Say: "This board is at version 11. It is upgraded to 12 by hand
  (`upgrade-11-to-12.sh`, see `docs/migration-v11-2.md`), then `/guild:check-in` upgrades it to
  14." Stop.
- **Below 11, or no such table** → say the board is old and `/guild:check-in` offers a fresh
  start. Stop.
- **14** → go on.

Then run the checked-in script (on a version 13 board too). One script, one round trip:

```bash
tursodb -q -m list .guild/guild.db < "${CLAUDE_PLUGIN_ROOT}/skills/brief/scripts/brief.sql"
```

- Free text goes through `json_object`, so one row is always one line. Never split a row on
  `|`.
- The `'## ...'` lines mark the blocks. A marker with nothing after it means that block is
  empty. An empty block is the answer, so do not run a second query to check it.
- The cutoff for `## moved` is the recorded `last-checkin`. If the user names a window ("what
  changed this week?"), swap the `WHERE ts >=` value for their date and say which cutoff you
  used.

Nothing else runs from here. No `UPDATE`, no `INSERT`, and no `last-checkin` stamp, because
a brief that wrote to the board would pollute the feed its own "what moved" block reads. If a
question needs more than these rows (a requirement body, an issue body), name the query
instead of running a write, for example `SELECT body FROM requirement WHERE id = 'REQ-001'`.

### On Kumiai

The board is the `kumiai` MCP server. Load `guild:warehouse` → `references/kumiai.md` (sections
0.1 to 0.6 and 4.22). Call `whoami` once: `contract` must be a 4.x contract, and the warehouse's
`contract-gate.py` decides it (`references/kumiai.md` 0.6): run it after the `whoami` and keep its
first word as **finish-as** for this run (the second word, close-as, is not used by a brief), else stop
with the message of 0.6. Use one tool prefix, the workspace from `.guild/config.yaml`, and only read
tools (`whoami`, `read_view`, `get`, `list`, `get_state`): a brief writes nothing, and never
stamps `last-checkin`. Page every read to the end (`next_offset`). Each block below is one
`read_view` unless it says otherwise, with the same name and columns as the local view; the block
names are the ones Step 3 reads.

| block | call |
|---|---|
| `brief` | `read_view v_brief` |
| `direction` | `read_view v_goal_progress`, `where` `{"status": ["open", "in-progress"]}` (carries `projects_cancelled`) |
| `goals-complete` | `read_view v_goals_complete` (carries `auto_close`) |
| `decide` | `read_view v_projects_proposed`, stopped ones (`stop_issues` above 0) first |
| `stops` | `list issue` `where` `{"source": "requirement", "status": ["open", "in-progress"]}` |
| `review`, `document` | `read_view v_projects_to_review`, `v_projects_to_document` |
| `building` | `read_view v_projects_ready` |
| `running` | `read_view v_plans_running`, then `list requirement` for the project of each plan |
| `ready`, `waiting` | `read_view v_plans_ready`, `v_plans_blocked` |
| `stuck` | `read_view v_plans_stuck`, then for each plan the last line of `list plan_log` (`plan_id`, newest first, `limit` 1) |
| `issues`, `no-fix` | `read_view v_open_issues`, `v_issues_without_fix` |
| `to-write` | `read_view` of `v_goals_without_projects`, `v_projects_without_requirements`, `v_requirements_without_plans`, `v_plans_without_capabilities`, `v_projects_to_propose` |
| `cancelled` | the counts: `v_goal_progress.projects_cancelled`, `v_project_progress.requirements_cancelled` and `v_requirement_progress.plans_cancelled` (sum each column), and `list` with `type: goal` and `where: {"status": "cancelled"}` for the cancelled goals. The latest reasons: `list` `type: event` `where` `{"verb": "cancelled"}`, newest first, `limit` 10, keeping the rows whose payload has no `by` (the row cancelled directly) |
| `moved` | `read_view v_recent_activity` with `ts >=` the `last-checkin` of `get_state` (no row, or `null`, means read the last 30) |
| `for-review` | **only when finish-as is `for-human-review` (Kumiai 4.1 or later):** `read_view v_projects_for_human_review` (oldest first; `id, goal_id, priority, reviewed_at, documented_at, pull_request_url, waiting_since, title`), and the goal's `projects_for_review` column of `v_goal_progress` (a missing column reads 0) |

On a 4.0.0 server and on a local board the `for-review` block is **not read**, `projects_for_review`
and the fact `projects_for_human_review` are not asked for, and nothing about review is printed: the
brief is exactly the brief of 11.3.0.

A `last-checkin` later than the `generated_at` fact of `v_brief` is refused: say so, and read the
last 30 events. A block that the server did not answer is a gap to name, never an empty block.
For a requirement body or an issue body, `get {type, key}` is the read.

### On Linear

This subsection is only for `backend: linear`. On the local board and on Kumiai it is not read, and no
call to Orca, to a Linear tool or to the helper script is made.

The board is Linear, and a brief writes nothing there: no issue, comment, label or status change, no
`last-checkin` record and no new object. Load `guild:warehouse` → `references/linear.md` (0.1 to 0.6, 1.8,
4.20, 4.22 and 4.23). Then, in order:

1. **Setup, in its read-only form.** Run the setup check of `guild:check-in` Step 1.1 on Linear (the
   script `linear-setup-check.py`, `linear.md` 0.6). It only reads: it checks that Orca and the Linear MCP
   tools work and names what is missing, and it creates nothing (no label, no config). When something is
   missing, print the setup message of that step word for word and stop.
2. **One tool prefix for the whole run, and the team of `.guild/config.yaml`** (`linear.md` 0.1 and
   0.2). Read calls only: `orca linear` list and read commands, and the Linear MCP get and list tools.
3. **Fetch the rows with the daily read of recipe 4.22.** Page every read to the end, cursor until there
   is none. Put the rows in one JSON document and give it to the helper script with the command of
   recipe 4.22. **Read the script's output.** A call that fails, a page that is cut short, or a script
   that exits with an error or prints nothing stops the brief: report the error and stop. A partial set
   is never narrated as the whole board, and a brief is never narrated from raw rows.
4. **The cutoff of `moved`** is the time of the newest `last-checkin` record, found by the rule of
   recipe 4.20 (a comment on an Initiative of the guild, read only) and passed to the script as
   `last_checkin`. When no record is found, or its time is later than now, pass none, take the first 30
   rows of `recent_changes`, and say so. A brief never writes that record.

Each block below is a field of the script's output (`linear.md` 1.8 and 4.22), under the name of the
block that Step 3 reads. Read the field and never work the rule out yourself.

| block | field of the script's output |
|---|---|
| `brief` | `brief.facts` (`{ord, fact, value}`, with `last_checkin` and `work_cancelled`) |
| `direction` | `goal_progress`, the rows whose `status` is `open` or `in-progress` (they carry `projects_cancelled` and `success_criteria`) |
| `goals-complete` | `goals_complete` (carries `auto_close`) |
| `decide` | `projects_proposed`, the stopped ones (`stop_issues` above 0) first |
| `stops` | `open_issues`, the rows whose `source` is `requirement` |
| `review`, `document` | `projects_to_review`, `projects_to_document` |
| `building` | `projects_ready` |
| `running` | `plans_running`, then `rows.requirements` for the project of each plan |
| `ready`, `waiting` | `plans_ready`, `plans_blocked` |
| `stuck` | `plans_stuck` (carries the execution issue and its title). The last log line of the plan: **not available on Linear**, because the script prints no log line. Say so and never show it as empty |
| `issues`, `no-fix` | `open_issues`, `issues_without_fix` |
| `to-write` | `goals_without_projects`, `projects_without_requirements`, `requirements_without_plans`, `plans_without_capabilities`, `projects_to_propose` |
| `cancelled` | the counts: the fact `work_cancelled`, `goal_progress.projects_cancelled`, `project_progress.requirements_cancelled` and `requirement_progress.plans_cancelled`. The reasons of the latest cancels: **not available on Linear** from the script. Read the newest `cancelled` comment of the rows of `rows` whose `status` is `cancelled`, by the direct read of recipe 4.22, or say that the reasons were not read |
| `moved` | `recent_changes` and `recent_changes_truncated`, with the fact `changes_since_checkin` |
| `for-review` | `projects_for_human_review` (oldest first; carries `reviewed_at`, `documented_at`, `pull_request_url`, `waiting_since`), the fact `projects_for_human_review`, and `projects_sent_back` (each with its `reason`) for the projects the owner sent back |

A block that the script does not answer is written "not available on Linear" with its reason, and the
brief says so. It is never shown as empty, because an empty block is an answer and a gap is not.

**The `for-review` block is always read on Linear.** A project in the Project status `In Review`
(unconfirmed until the sandbox run (PROJ-020)) waits for its owner. Say "N for review" beside its goal, and in a line of its own, with the count taken from
the fact `projects_for_human_review`. Name each project, since when it waits (`waiting_since`) and its
pull request address when it has one, and say it waits for its owner, who marks it done or sends it back.
A goal that holds one is never called complete: never say it looks complete and never offer to close it.

**What Linear cannot tell.** Say it when it matters, and do not hide it:

- Who moved a status is shown only where a move comment names the actor. A status a person moved by hand
  shows only by its updated time, and the actor is `-`.
- The recent changes come from the Linear updated time and the move comments, so the list may be shorter
  than the event history of the other backends.
- A goal with no Initiative yet (the label fallback, or no goal): `direction` is empty, and the brief says
  so plainly.
- A team may rename its statuses. The script maps them by the names in `.guild/config.yaml`, so the brief
  maps no status itself.

The brief quotes no number that the script did not print, and never states a count of facts.

## Step 3 — read what came back

`## brief` is `v_brief`, one fact per row. Every count comes from the same view as its
listing, so a count and its list cannot disagree. Never state a number that is not in these
rows.

| block | what it holds |
|---|---|
| `direction` | open goals with project progress, `cancelled` (their cancelled projects) and `success_criteria` |
| `goals-complete` | complete goals that are still open. Both wait for the owner: `auto_close` 0 is a standing goal, `auto_close` 1 is a goal the board has not closed yet (after the upgrade or a reopen) |
| `decide` | proposed projects, **stopped ones first** (`stops` above 0) |
| `stops` | the open requirement issues behind each stopped project |
| `review` · `document` | done projects with no review yet, reviewed ones with no docs yet |
| `building` | approved or running projects with `shape` and plan counts (`cancelled` plans beside them) |
| `running` | plans an agent should be on, with `by` and `minutes` |
| `ready` · `waiting` | open plans that can start now, open plans held and `wait` says on what |
| `stuck` | plans that failed, with the execution issue and the last log line |
| `issues` · `no-fix` | all open issues, worst first, and the ones with no fix plan yet. An issue a cancel closed is `wontfix`, so it is not in either list |
| `to-write` | what the project manager or strategist still owes |
| `cancelled` | one counts row (cancelled goals, projects, requirements, plans), then the work cancelled directly, newest first, each with its reason |
| `moved` | events since the last check-in, with `from -> to` in `phrase` |

Points that are easy to get wrong:

- **A stopped project is not a new proposal.** `stops` above 0 means a builder found a
  requirement wrong and the run stopped. Name the requirement and quote the issue title. Plans
  that were done stay done.
- **`minutes` is against the wall clock.** Hundreds of minutes on a plan that normally takes
  minutes is a dead builder, not work in progress. Say so.
- **`stuck` is a failed plan.** It stays `in-progress` until its execution issue is resolved.
  Quote `log`, the agent's own last note. It is empty when the plan failed before logging.
- **`waiting` is normal while an earlier plan runs.** It is a problem only when the plan it
  waits on is itself stuck. Say that.
- **Cancelled work is not open work.** Say "N cancelled" beside the goal, project, requirement and
  plan counts you quote, and never count it as open, ready or waiting. Name the reason of the latest
  cancels. The progress totals already leave it out.
- **A complete goal that is still open waits for the owner.** Say "it looks complete: close it by
  hand if you agree". This holds whatever its `auto_close` is: a goal with `auto_close` 1 stays open
  after the upgrade or a reopen, because the board closes a goal only when a project changes.
- **A verb you do not know is data.** The event vocabulary is open. Use the printed
  transition and name the `actor`.
- **`ready` with nothing `running` and `building` not empty** means a check-in would start
  work now. That is the headline.

The number of facts in `## brief` is stated once, in the comment above `v_brief` in `schema.sql`.
It differs between a local board and Kumiai, which has no `work_cancelled` fact: it reads the
cancelled counts from the progress views. On Kumiai it is 27 facts on a 4.1 or later server (the
27th is `projects_for_human_review`) and 26 on 4.0.0. Never quote that number, and work with either.

- **A project that waits for human review is not done** (Kumiai 4.1 or later). Say "N for review"
  beside its goal, and in a line of its own, with the count taken from the fact
  `projects_for_human_review` of `v_brief`. Name each project, since when it waits
  (`waiting_since`) and its pull request address when it has one, and say it waits for its owner,
  who marks it done or sends it back. A goal that holds one is not complete: never say it looks
  complete or offer to close it. Do not call such a project done, running or lost.

## Step 4 — narrate it

A short briefing, in prose, in this order. Skip any part the data does not support. Do not
announce empty categories.

1. **Direction.** Which goals are open, their priority and project progress, with "N cancelled"
   when a goal has cancelled projects. Quote a goal's
   `success_criteria` only when it helps. If `direction` is empty, say so plainly.
2. **What you must decide.** Every `decide` row, stopped projects first. Name the project, its
   requirement and plan counts. For a stopped one, name the wrong requirement and the issue.
   Also name `review` and every `goals-complete` row here: a person has to
   rule on them ("close it by hand if you agree"). On Kumiai 4.1 or later also name every
   `for-review` row: it waits for its owner and nothing in the guild moves it.
   Nothing behind a proposed project moves until the user approves it.
3. **What is being built.** Each `building` project with its shape (`single`, `parallel`,
   `workflow` or `-` when not chosen yet), the plans running and who runs them. Call out any
   implausibly old `minutes`.
4. **What failed.** Every `stuck` plan by id and title, with the issue and the reason from the
   log. Name it. Never give only a count.
5. **Open issues.** By severity, worst first. Name every `critical` one by id and title. Then
   `major`. Say which have no fix plan (`no-fix`).
6. **What moved.** Summarize by subject, not by timestamp: "since your last check-in, PLAN-001
   finished, reviewer filed a major issue on PROJ-001, PROJ-002 went back to proposed." Never
   invent a move that is not printed.
7. **What to do next.** One concrete recommendation with its reason. Use this order unless the
   numbers say otherwise: a stopped project, then a proposed project, then a stuck plan, then
   ready plans, then a review or documentation step, then `to-write`. Say which fact decided
   it.

End once with the follow-ups, without doing them:

> Say **check in** to start working, or **dashboard** for the visual view.

## Rules

- **Read-only.** Every statement is a `SELECT`. Never `UPDATE`, `INSERT` or `DELETE`, never
  stamp `last-checkin`, never open the database with anything but `tursodb`. On Kumiai, call only
  read tools.
- **Read the view, do not rewrite its rule.** Ready, stuck, waiting and proposed each have one
  view in `schema.sql`.
- **On Linear a brief makes no write of any kind:** no issue, comment, label or status change, no
  `last-checkin` record and no new object. It reads the script's output and does not rewrite its rule:
  read the script, do not re-derive the rule.
- **Never invent a number.** If the rows do not answer, say so and name the query.
- **Free text is free text.** Titles can hold pipes and newlines. Read them through
  `json_object`.
- **Do not paste the rows and call it a briefing.** The narration is the deliverable.
- **Keep it to a screen.** If something must go, drop what moved before anything that blocks
  work.
