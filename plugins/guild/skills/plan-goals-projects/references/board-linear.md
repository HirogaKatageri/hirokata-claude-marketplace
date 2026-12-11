# Board calls for the orchestrator, on Linear

**Contents**

  - The lists
- Roll up the status
- Move comments
- Set up and report (Steps 1.1 to 1.4)
- Define (Step 2)
- Read back
- Project card
- Propose, approve, send back
  - Propose (Step 2.1)
  - Approve (Step 3)
- Start a run
- Reset a plan
- File an issue
- Requirement stop
- Link a fix plan
- Review scope
- Filing the merged findings
- Close a review
- After a Send back
- Reopen for fixes
- Close the documentation
- Cancel work
- Bring cancelled work back
- Close or reopen an issue
- Standing goal
- Goals that may be complete (Step 7)
- Wrap up (Step 8)
- Shift (the calls of `guild:shift`)
- Check the board

The writes and reads of `board-sql.md` and `board-kumiai.md`, as `orca linear` commands and Linear MCP
tool calls, for `backend: linear`. Each heading has the same name as there, so "`board-sql.md`
§ *Close a review*" means this page's *Close a review*. *Roll up the status* and *Move comments* are added
because Linear has no roll-up and no event feed.

**Load `guild:warehouse` and its `references/linear.md` first:** config (0.1), tools (0.2, 0.3), errors (0.4),
status words (0.5), Guild record (1.5), comment grammar (1.6) and the recipes (section 4). This page names
the orchestrator's calls and the recipe, and does not repeat the recipe's rules.

| Rule | Detail |
|---|---|
| tools | `orca linear` for issues, sub-issues, relations, issue labels, statuses and comments, and their reads. A Linear MCP tool only for Projects, Initiatives, Documents, creating a label, and comments or status updates on a Project or Initiative (`linear.md` 0.3) |
| prefix | MCP tools are named by bare name. Use one prefix for the run, chosen by `linear.md` 0.2 (in this plugin `mcp__plugin_guild_linear__<tool>`, for example `mcp__plugin_guild_linear__save_project`) |
| quoting | free-text and configurable values of an `orca linear` line in single quotes (a quote inside as `'\''`, never double quotes); a body through `--body-file -` from a heredoc with a quoted word (`linear.md` section 4) |
| keys | a row's key is its Linear identifier from the create answer; it stands for `PLAN-014` or `PROJ-002` in prompts and skill steps. A goal is an Initiative, named by its exact title. No *Next id* |
| writes | **read, check, write, read back** (`linear.md` 3.6); a wrong read-back is reported, never repeated blind. Page every read to its end |
| refusals | reported, never worked around. Linear refuses none of the guild's rules, so a rule the database held elsewhere is checked first, marked "**Linear will not refuse this: check it first.**" |
| comments | `guild:<kind> orchestrator <time> <text>` (`linear.md` 1.6, 3.2). Only `cancelled`, `reopened`, `closed` may name `user`, when the user decided in the chat. A `move` is always `orchestrator` |
| values | `<team>` is `linear.team`; `<now>` is `generated_at` of the read or `date -u +%Y-%m-%dT%H:%M:%SZ`; `<status_...>` and `<label_...>` are configured names (`linear.md` 0.1, 1.3) |
| endings | a project always finishes into `<status_project_in_review>` (default `In Review`), no label, no finish-as choice. An issue is always closed with a reason, then Canceled |

### The lists

Linear has no views. **Claude works out every list from the rows**: read with recipe 4.22 (the validate read
for § *Check the board*), read the rows in guild words (`linear.md` 1.8.1), and work out the lists and
`brief.facts` (1.8.2), the moves (1.8.3, applied by 3.7) and the breaches (1.8.4).

- Only a complete read counts; a rate limit follows `linear.md` 0.4. Never work a list out from part of the
  rows. Two reads that disagree (a builder wrote between): read again before a roll-up or an approval.
- Nothing is kept in a file under `.guild/`.
- **Project comments.** A waiting project is told by its status alone; a sent-back one needs the Project
  comments. Before any roll-up move, read `list_comments` (`projectId`, `orderBy` `createdAt`, all pages) of
  every Project In Progress with `reviewed_at` set, and work the lists out again. The validate read has them.

| Area | Lists (`linear.md` 1.8.2) |
|---|---|
| plans | `plans_ready`, `plans_blocked`, `plans_running`, `plans_stuck` |
| what is missing | `goals_without_projects`, `projects_without_requirements`, `requirements_without_plans`, `plans_without_capabilities`, `projects_to_propose` |
| project steps | `projects_proposed`, `projects_ready`, `projects_to_review`, `projects_to_document` |
| human review | `projects_for_human_review`, `projects_sent_back` |
| goals, progress | `goals_complete`, standing goals, `goal_progress`, `project_progress`, `requirement_progress` |
| issues, library | `open_issues`, `issues_without_fix`, `issues_open_on_cancelled_work`, `docs_current` |
| numbers, changes | `brief.facts`, `recent_changes`, `recent_changes_truncated`, cancelled work |
| roll-up, checks | `moves` (1.8.3); `breaches`, `checked`, `not_checked`, `ok` (1.8.4, validate read only) |

---

## Roll up the status

**Claude works out the moves (`linear.md` 3.7), the orchestrator applies them, nobody else does.** A
builder moves only its own plan, so Linear may lag one step during a build.

**When, and only then:** (1) after every recorded result (Step 4.4; a cancel is one); (2) at recovery (Step
1.3), after the Send backs are settled; (3) when Step 4.6 looks again; (4) after § *Close a review*; (5)
after § *Close the documentation*; (6) once in Wrap up, before the last check-in stamp. A reopen waits for
the next point.

**Applying a move:** read the row; check it reads `from` (this replaces the skill's rule 7 guard); write
`to`; read back; write the move comment last. The other rules (order, repeat until none, cancelled rows,
projects in review or sent back, a missing status) are in 3.7.

| Level | Read | Write |
|---|---|---|
| requirement | `orca linear issue <REQ> --json` | `orca linear status set <REQ> --to '<status>' --json` |
| project | `get_project` `query` | `save_project` `id`, `state` (`In Progress`, `Completed`; never `<status_project_in_review>`) |
| goal | `get_initiative` `query` | `save_initiative` `id`, `status` (`Active`, `Completed`) |

A row not at `from`: drop the move, read again, work the moves out again. A move 3.7 does not give is never
made. A status the team lacks: stop and name it with its config key, as Step 1.1 does.

---

## Move comments

**Every move the orchestrator makes or applies writes one move comment on the row** (recipe 4.19). Format:
`guild:move orchestrator <time> <from> -> <to> <reason>`, guild words only (`for-human-review` is
`<status_project_in_review>`), the reason short and optional (`user approved`), **never signed `user`**.

**Which moves:** propose, approve, request changes, the Project to In Progress (always `approved ->
in-progress`: a shift counts started projects by it), a plan reset, the requirement stop, every roll-up move,
the documentation closed, reopen for fixes, cancel, reopen of cancelled work, closing or reopening an issue,
closing a goal. The review closed moves nothing: its comment is `reviewed`. Builder claims, logs and
finishes have their own kinds.

| Row | Call |
|---|---|
| Project, Initiative | `save_comment` `projectId` or `initiativeId`, `body` |
| requirement, plan, guild issue | `orca linear comment add <KEY> --body-file - --write-id <uuid> --json` |

| Rule | Detail |
|---|---|
| last write | after the status is written and read back |
| not idempotent | read the newest `move` of the row first; the same text means it is recorded |
| comment failed after the status | report it, write it once on the next step, never move the row again |
| a move without its comment | nothing else finds it: keep the list of moves made this session, check the newest `move` of each at the end of Wrap up, write a missing one and report it. A row moved earlier or by hand is only reported |

---

## Set up and report (Steps 1.1 to 1.4)

**Connect and check** (Step 1.1, the **On `backend: linear`** branch), once per session: Claude runs the setup
check of `linear.md` 0.6, steps a to g, and shows its `stop <step> <message>`, `skip <step> ...` and
`pass ...` lines word for word. The messages live in 0.6 only. No schema, no contract gate (Kumiai only).

**Recover a run left behind** (Step 1.3), in this order:

1. **Lost move comment into review.** For each row of `projects_for_human_review`, `list_comments`
   `projectId`. When the newest `move` is not `done -> for-human-review`, write it, and the `documented`
   comment if missing, nothing else (recipe 4.14). First, because it hides a later Send back.
2. **Send backs:** the rows of `projects_sent_back`, before any roll-up (§ *After a Send back*).
3. **Running plans:** each row of `plans_running` (`id`, `claimed_by`, `since`, `minutes`), read once with
   `orca linear issue <PLAN> --comments --json`. No `log` after its `claim`: § *Reset a plan*. Newest builder
   comment `finish` or `failed`: record it with Step 4.4, do not run it again. Otherwise the project continues
   in Step 4 and the builder gets the RESUMED line. Done plans stay Done.
4. **The roll-up**, once.

**Report** (Step 1.4), in the skill's four or five lines, from recipe 4.22:

| Tell | List |
|---|---|
| numbers, cancelled work | `brief.facts` (`goals_open`, `work_cancelled`, `changes_since_checkin`) |
| goals, issues, stuck plans | `goal_progress`, `open_issues`, `plans_stuck` |
| what moved | `recent_changes`, `recent_changes_truncated` |
| waiting for human review | `projects_for_human_review` (`waiting_since`, `pull_request_url`) |
| sent back, issues on cancelled work | `projects_sent_back`, `issues_open_on_cancelled_work` |

A waiting project is named with the date it began to wait and its pull request address when known; offer
nothing that clears it; what depends on it is blocked, named "waiting for human review". Close each row of
`issues_open_on_cancelled_work` (§ *Close or reopen an issue*) with the reason `<KEY> is cancelled: the issue
was filed on cancelled work`, in one report line; a shift does it without asking.

**The last check-in** (recipe 4.20), read at the start and written last (§ *Wrap up (Step 8)*):

| Step | Call | Rule |
|---|---|---|
| Initiatives | `list_initiatives`, all pages | |
| who | `get_user` `query` `me` | unconfirmed: when the user cannot be told, stop and ask |
| mark | `list_comments` `initiativeId`, `orderBy` `createdAt`, all pages | newest `fact:last-checkin` by `orchestrator` authored by the signed-in user (1.6). Its time starts `recent_changes`. None or unreadable: read everything. Later than `generated_at`: not used, say so |

---

## Define (Step 2)

Read with recipe 4.22 and work out:

| Missing | List |
|---|---|
| a goal's projects | `goals_without_projects` |
| a project's requirements | `projects_without_requirements` |
| a requirement's plans | `requirements_without_plans` |
| a plan's capability label | `plans_without_capabilities` |
| ready to propose (Step 2.1) | `projects_to_propose` |

Repeat Step 2 until the first four are empty. Each agent writes with its recipe (`linear.md` 4.1 to 4.8);
the prompts are in `references/dispatch-prompts.md`; check what it wrote with § *Read back*.

---

## Read back

After an agent reports, before you believe it: recipe 4.22 narrowed to what it wrote. Projects come from MCP
(Orca has no Project read that carries the Guild record); the rest from Orca.

| Read | Call | Gives |
|---|---|---|
| a goal's Projects | `list_projects` `initiative`, all pages | the Projects of one goal |
| a Project's issues | `orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json`, `--cursor` to the end | requirements and plan sub-issues, with labels |
| one plan | `orca linear issue <PLAN> --comments --relations --json` | blocked-by relations, comments; its parent is its requirement |

---

## Project card

What Step 3 shows. **Linear will not refuse this: check it first:** only a project in Backlog with
`<label_project_proposed>`. One-row reads of recipe 4.22:

| Read | Call |
|---|---|
| project (body, record, `depends_on`), goal | `get_project` `query`; `get_initiative` `query` |
| requirements, plans, issues | `orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json`, all pages |
| one requirement, its plans | `orca linear issue <REQ> --json`; `orca linear list-issues --parent-id <REQ> --limit 100 --json` |
| a plan's blockers | `orca linear issue <PLAN> --relations --json` |
| `requirement` issues, any status | `orca linear list-issues` with `--label '<label_source_requirement>'` |

Show the project and goal; each requirement with its acceptance criteria; each plan on one line (capability
words after `<label_capability_prefix>`, `files:`, blockers, the roster agent from `roster.py --covers`);
and **first**, for a project back from a stopped run (`stop_issues`), the open `requirement` issues. Only the
first paragraph of a plan body, after its `files:` line and title.

---

## Propose, approve, send back

### Propose (Step 2.1)

Propose the rows of `projects_to_propose` by recipe 4.3; the roster check of the skill is unchanged. A
project with a requirement without a plan, or a plan without a capability label, is not in the list and
gets no write. **Linear will not refuse this: check it first.**

| Step | Call | Rule |
|---|---|---|
| check | `get_project` `query` | Backlog, no `<label_project_proposed>`. Otherwise report and leave it |
| write | `save_project` `id`, `state` `Backlog`, `labels` (the labels read plus `<label_project_proposed>`) | read back |
| comment | § *Move comments*, `draft -> proposed` | |

### Approve (Step 3)

**The user's yes is the trigger: nothing is written before it.** `AskUserQuestion`, one question per project,
up to four per call, the skill's four answers (Approve, Request changes, Drop it, Not now). No plan is
approved alone.

**Approve** is recipe 4.4 (its guard, write order, and the half states that continue or that are an
unfinished stop are there). **Linear will not refuse this: check it first** with `get_project`.

| Write | Call |
|---|---|
| 1 record | `save_project` `id`, `description` with `approved_by: user`, `approved_at: <now>`, `shape` (`single` unless chosen); read back |
| 2 status | `save_project` `id`, `state` `Planned`, `labels` (read, without `<label_project_proposed>`); read back |
| 3 comments | `save_comment` `projectId`: `guild:approved orchestrator <time> user` with the second line `Approved by user, <time>`; then the move `proposed -> approved` |

A repeat writes only what is missing and never asks again. Planned or In Progress with `approved_by` empty
(breach `approved-without-who-or-when`), or Backlog with the label, no stamps and a running plan, is an
unfinished stop: finish it with § *Requirement stop*. When the stopped requirement cannot be told, report and
write nothing; never approve on a guess.

**Then close the stop issues as Done**: each open `requirement` issue of the project, one by one (recipe
4.12, not § *Close or reopen an issue*): `orca linear issue <ISSUE> --json` reads Todo or In Progress;
`orca linear status set <ISSUE> --to '<status_done>' --json`; move `<from> -> done user approved`.

**Request changes** (also changes typed in "Other"): the words go to the project-manager (requirements) or the
strategist (plans). Check the project is proposed; `save_project` `id`, `state` `Backlog`, `labels` without
`<label_project_proposed>`; move `proposed -> draft user asked for changes`; Step 2 writes it again. The
approval fields are cleared only by § *Requirement stop*. **Drop it** is § *Cancel work* with the user's
reason. **Not now** leaves it proposed.

| Rule | Detail |
|---|---|
| a person edited the description | rewrite the record alone, found by its fence (`linear.md` 1.5) |
| who stamps | only a check-in (the user) or a shift; `references/dispatch-prompts.md` tells every other agent |
| in a shift | the same writes with `approved_by: orchestrator`, under `guild:shift` Step 2. Rule 1 reads `requirement` issues of any status (`stop_issues` counts only open ones): `orca linear list-issues --team '<team>' --project '<project>' --label '<label_source_requirement>' --limit 1 --json`; empty passes |
| shape | recorded at approval; a later change is one write of the `shape` line |

---

## Start a run

**Linear will not refuse this: check it first:** `get_project` reads Planned or In Progress with
`approved_by`, not `<status_project_in_review>` (frozen, § *Close the documentation*). Build the rows of
`projects_ready` one at a time in list order, and of `plans_ready`; the shape table, the four-builder limit
and the roster pick (Steps 4.1 to 4.3) are the skill's. Plan dependencies are blocked-by relations
(`orca linear issue <PLAN> --relations --json`).

**Shape** (recipe 4.6): the record write with the `shape` line, only when it differs from the approval's;
read back; no status change (the roll-up moves the project to In Progress after the first claim). In the
parallel shape each builder gets its own agent name (recipe 4.9).

**Record each result** (Step 4.4) from the board, not the report: `orca linear list-issues --parent-id <REQ>
--limit 100 --json`, `orca linear issue <PLAN> --comments --json`.

| Reported | Move |
|---|---|
| **DONE** | each assigned plan Done (one not Done counts as failed), then the roll-up |
| **FAILED** | § *File an issue*; **the plan stays In Progress** (in `plans_stuck`); others go on |
| **STOPPED — REQUIREMENT** | § *Requirement stop* |
| **NEEDS INPUT:** | as the skill: a check-in relays, a shift treats it as failed |

A stuck plan whose issue is resolved is reset once. The orchestrator never finishes a plan (a builder does,
recipe 4.9). `discovered` issues are the builders'. **Look again** (Step 4.6): from a new read work out
`plans_ready`, `projects_to_review`, `projects_to_document`, apply the roll-up, and route (Step 4.2, Step 5,
Step 6).

---

## Reset a plan

Back to Todo, **only from In Progress**, never while an agent runs it (recipe 4.10). **Linear will not
refuse this: check it first.** `get_project` is not `<status_project_in_review>` (frozen); `orca linear
issue <PLAN> --comments --json` reads In Progress.

| Write | Call |
|---|---|
| 1 | `orca linear comment add <PLAN>`, `guild:release orchestrator <time> reset: <why the plan runs again>` |
| 2 | `orca linear status set <PLAN> --to '<status_todo>' --json` |
| 3 | move comment `in-progress -> open` |

A reset is a `release` beginning `reset:` (no kind of its own, `linear.md` section 5). It ends every claim
before it, so the builder is the newest claim no later reset ended. The comment goes first, so a stop leaves
an In Progress plan with a released claim, and a repeat finishes it.

| Case | Do |
|---|---|
| a claim on a Todo plan (breach `plan-open-with-claim`) | write the `release` only; the status is already Todo. Say it |
| two builders claimed one plan | the earliest live claim wins (recipe 4.9). Record which; reset only when neither runs, and say so |

---

## File an issue

When a plan fails. **Linear will not refuse this: check it first:** `orca linear issue <PLAN> --comments
--json`; the plan's Project and parent must be this project's. A waiting project is frozen.

| Write | Call |
|---|---|
| 1 | on the plan, `guild:failed orchestrator <time> <short reason>` (recipe 4.10) |
| 2 | look by title (`orca linear list-issues` with `--label '<label_review_finding>'`); create only when absent |
| 3 | `orca linear create` `--team`, `--project`, `--title '<PLAN> failed: <short reason>'`, `--body-file -` (header `requirement`, `plan`, `found_by`, blank line, the agent's report), `--priority` (major), `--label` `<label_review_finding>`, `<label_source_execution>`, `<label_severity_major>`, `--state '<status_todo>'`, `--write-id`, `--json` |
| 4 | `orca linear relation add <ISSUE> --related <PLAN> --type related --json` |

`found_by` is `claimed_by` (`plans_running` or the claim), else `unknown`. The source is one label and is
read from the label, never the title (recipe 4.11). The key is the create answer's identifier.

---

## Requirement stop

By hand, in the order of recipe 4.5 (its start states and write order are there). The builder reports the
requirement key, a title and the reason; you file the issue. **Linear will not refuse this: check it
first:** `get_project`, and in a continue state `list_comments` `projectId` (`orderBy` `createdAt`) to
compare the requirement key of the newest `stopped` comment. A state 4.5 does not list (draft, proposed with
nothing to finish, finished, waiting) is reported, nothing written.

First **tell every other builder of the project to stop** and wait for each. Then:

| Write | Call |
|---|---|
| 1 | the record write with `approved_by`, `approved_at`, `shape` empty, every other line byte for byte; read back. First: it alone stops new claims |
| 2 | `save_project` `id`, `state` `Backlog`, `labels` (read plus `<label_project_proposed>`); read back. Second: a crash never leaves Backlog, the label and both stamps, which § *Approve (Step 3)* would finish without the owner |
| 3 | each In Progress plan: § *Reset a plan*, reason `the run stopped on <REQ>`; Done plans stay |
| 4 | per wrong requirement, after a lookup: `orca linear create` as § *File an issue* with `--title '<REQ> is wrong: <short reason>'`, `--label '<label_source_requirement>'`, header lines `requirement`, `found_by` (the builder), the reason as body; `orca linear relation add <ISSUE> --related <REQ> --type related`. Open until the owner answers; it comes before the owner can be asked again |
| 5 | `save_comment` `projectId`: `guild:stopped orchestrator <time> <REQ> <why>`, then the move `in-progress -> proposed stopped: <REQ> is wrong` (`approved -> proposed` when no plan started). Read the newest first; write only what is missing |

Then Step 3. A stop that died is finished by reading project, plans, issue and comments and writing only what
is missing (`linear.md` 3.8). After write 1 the project is never a half approval. No `stopped` event exists:
the comments are the record. A shift never approves a stopped project (its rule 1).

---

## Link a fix plan

The strategist writes the fix plan (kind `fix`) under a requirement of the issue's project. **Linear will not
refuse this: check it first.** `orca linear issue <REQ> --json` and `get_project`: neither Canceled, and the
project not `<status_project_in_review>` (recipe 4.12).

| Step | Call | Rule |
|---|---|---|
| link | `orca linear save-issue <ISSUE> --body-file - --json`: the header lines in order with `fix_plan: <FIXPLAN>` added, the text unchanged; then `relation add <ISSUE> --related <FIXPLAN> --type related` | read back |
| start | `orca linear issue <ISSUE> --json`, `status set <ISSUE> --to '<status_in_progress>'`, move `open -> in-progress` | must be Todo. One issue at a time |
| done | read; `status set <ISSUE> --to '<status_done>'`; move `in-progress -> done` | issue In Progress and fix plan Done. A Done issue needs `fix_plan` or a reference in the move comment |

A dropped issue is closed with a reason (§ *Close or reopen an issue*), check-in only. The issues of a fix
plan are the rows of `open_issues` whose `fix_plan` is that plan.

---

## Review scope

The project is a row of `projects_to_review`. Read its requirements and the Done plans under each:

| Read | Call |
|---|---|
| requirements and plans | `orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json`, all pages |
| a requirement's plans | `orca linear list-issues --parent-id <REQ> --limit 100 --json` |
| one plan with comments | `orca linear issue <PLAN> --comments --json` |

A plan's files are its `files:` line, its capabilities its labels after `<label_capability_prefix>`. Join
the files per requirement, Done plans only. For the reviewer split of Step 5.1 count the plans and distinct
capability labels; the choice is the skill's.

**Reviewer independence.** **Linear will not refuse this: check it first.** Before the review is recorded,
read the comments of every plan of the project: a `claim` whose agent is the reviewer name is a stop, nothing
is recorded and a fresh reviewer is spawned (recipe 4.13). With one reviewer per lens, `reviewed_by` is
`reviewer`. The breach `reviewer-built-a-plan` names the same fault (§ *Check the board*).

---

## Filing the merged findings

One issue per merged finding (recipe 4.11, source `review`): `orca linear create` `--team`, `--project`,
`--title`, `--body-file -` (header `requirement`, `plan`, `found_by`, `file`, `line`, blank line, why and how
to see it), `--priority` and one severity label of the same severity, `--label '<label_review_finding>'`,
`--label '<label_source_review>'`, `--state '<status_todo>'`, `--write-id`, `--json`; then `orca linear
relation add <ISSUE> --related <REQ> --type related` and the same for `<PLAN>`. `found_by` is `reviewer:`
plus every lens joined by `+`.

- **Step 5.2 rule 2** compares only with the project's rows of `open_issues`. Same title, different place:
  both filed.
- **The exact-title lookup is only for a lost response** (`linear.md` 3.5): label, title, `file`, `line`.
- **Linear will not refuse a requirement or plan outside the project, and it is wrong:** check both; one
  outside is left out of the header and its link, and the finding is still filed.

---

## Close a review

Recipe 4.13, once the findings are filed; the reviewer writes nothing. First the reviewer check (§ *Review
scope*). `get_project`: Completed, no `reviewed_at`. A sent-back project is taken in first (§ *After a Send
back*). A missing `review_rounds` reads 0.

| Write | Call | Rule |
|---|---|---|
| 1 | the record write: `reviewed_by`, `reviewed_at`, `review_rounds` plus one, together | read back the three |
| 2 | `save_comment` `projectId`, `guild:reviewed orchestrator <time> <reviewer> round <n>` | the one comment: no status moves |
| 3 | the roll-up | |

A stop between 1 and 2: read the record, write the comment only. The two-round cap and Step 5.3 are the
skill's.

---

## After a Send back

A waiting project (`<status_project_in_review>`) leaves only by the owner's act in Linear. **Mark done and
Send back are the owner's; the guild never offers or makes them** (`linear.md` 0.5).

| Owner act | In Linear | The guild |
|---|---|---|
| Mark done | Project set to Completed | done and documented; stamps kept; nothing written |
| Send back | Project set to In Progress, plus a Project comment beginning `Send back:` and the reason (1 to 500 characters) | the take-in below. `Send back:` is the owner's line, never a guild kind |

**Finding it** (Step 1.3, before any roll-up): the rows of `projects_sent_back` (the one definition is in
`linear.md` 1.8.1), never a search by hand. They need the Project comments (§ *The lists*), or the roll-up
would complete the project.

**The reason:** `list_comments` `projectId`, `orderBy` `createdAt`: the newest `Send back:` comment newer than
`moved_at` whose author is a team member (`orca linear team members --team '<team>' --json`) or the signed-in
user (`get_user` `query` `me`); you check the author, the lists do not. Written twice: the newest wins, one
issue. Another author: reported "not from the owner", not used, the project is still sent back. None
accepted: "no reason written"; a check-in tells the user, a shift files it the same way and lists it. Over
500 characters: cut to 500 in the title, whole in the body.

**The take-in** (recipe 4.14 "Sent back": order, the cap at `review_rounds` 2, and the half states are there).
**Linear will not refuse this: check it first:** read the project and check it still matches.

| Write | Call |
|---|---|
| 1 issue, at once | look with `orca linear list-issues --team '<team>' --project '<project>' --label '<label_source_user>' --limit 100 --json` (any status; a `user` issue with the same body created after `moved_at` means filed, a Done one means answered); else create by recipe 4.11 with `--title 'Sent back by the owner: <first line of the reason>'`, labels finding, source user, severity major, header `found_by: user`, the whole reason as body |
| 2 requirement | each fix plan's Done requirement: `orca linear status set <REQ> --to '<status_todo>' --json`, move `done -> open` |
| 3 move | `save_comment` `projectId`, `guild:move orchestrator <time> for-human-review -> in-progress sent back by owner: <reason>` |
| 4 record | the record write clearing `reviewed_by`, `reviewed_at`, `documented_at`, keeping `review_rounds` and approval; read back |

The take-in never makes the fix plan: the strategist does in the fix round (Step 5.4), and writes 2 to 4
follow it, only with `review_rounds` 0 or 1. With 2 they are not made: the project stays listed and the owner
sees every open issue and the reason. Never raise `review_rounds` by hand, never close an issue to pass the cap.
A project not In Progress is never taken in.

**Routing** is Step 5.4, unchanged: rounds 0 or 1 with an open issue and no fix plan go to the fix round (write
2 is the first write of § *Reopen for fixes*); existing Todo or In Progress fix plans go to Step 4; rounds 2
go to the owner. The fix round ends with new Documents and the closing write sets
`<status_project_in_review>` again.

| Edge case | Do |
|---|---|
| owner set Canceled | cancelled work; with no reason comment ask the user in a check-in (a shift lists it) and write the `cancelled` comment of recipe 4.24, without moving the project |
| owner set Planned or Backlog | not a Send back; a breach shows it. Tell the user, change nothing |
| owner set In Progress, then back to review before the guild looked | matches nothing; stamps unchanged |
| a shift | the same finding and filing; never marks done, sends back or cancels a waiting project |

---

## Reopen for fixes

Recipe 4.12 ("Fix plan in a `Completed` project": the order and its reasons). **Only a Completed project;
never a waiting one.** **Linear will not refuse this: check it first:** `get_project` reads Completed, or In
Progress with stamps and a Todo requirement (resume at write 3). A sent-back project is In Progress already:
only write 2 of § *After a Send back*. After the fix plans are linked and **before any is claimed**:

| Write | Call |
|---|---|
| 1 | each fix plan's requirement: `orca linear status set <REQ> --to '<status_todo>' --json` (first, so no roll-up finishes the project again) |
| 2 | `save_project` `id`, `state` `In Progress`, `labels` as read; skip when already In Progress; read back |
| 3 | the record write clearing `reviewed_by`, `reviewed_at`, `documented_at`, keeping `review_rounds`; read back |
| 4 | move comments `done -> open` on each requirement, `done -> in-progress` on the project |

No roll-up between the writes. A stop shows as `project-done-requirement-not-done` (after 1) or
`reviewed-before-done` (after 2); a repeat writes only what is missing.

---

## Close the documentation

Recipe 4.14 (check, skip rule, the one write, repeat, address rule). A finished project is Completed until
this step moves it to `<status_project_in_review>`. Only the orchestrator closes the documentation.

| Step | Call | Rule |
|---|---|---|
| check | `get_project`; `list_documents` `project`, all pages; `get_document` `id` | no Document on this Project (another Project's does not count): no `documented_at`, no move, report |
| skip the librarian | | only by `board-kumiai.md` § *Close the documentation*: every Document updated at or after `reviewed_at`, compared as times. A sent-back project always gets the librarian; a Document without an updated time means run it |
| 1 write | ONE `save_project`: `id`, `state` `<status_project_in_review>`, `description` with `documented_at: <now>` and `pull_request_url` when it passes the address rule; no `labels` | everything else byte for byte; read back status and record. One write, so neither half state (Completed with `documented_at`, or review without it, breach `for-human-review-unsound`) exists |
| 2 comments | `save_comment` `projectId`: `guild:documented orchestrator <time> <titles>`, then the move `done -> for-human-review` | a repeat or lost answer that finds status and stamp set writes only missing comments |

**Refused, or the status unknown: stop.** Write nothing else, never another status or a label, and show the
`in_review` message of `linear.md` 0.6 step g word for word with the configured name (message 7 of Step 1.1).
Any other failure is reported in its own words; there is no other way to stamp `documented_at`.

**`pull_request_url`** only when known (the owner gave it, or the record holds one) and valid by the address
rule of 4.14. Otherwise leave it out and report "the pull request address was not used" and why (none known,
not https, no host, too long, a space, a control character, an @ in the host). Never send it empty; never
invent, build, guess or fix one; never open a pull request; never push.

**Waiting for human review** (after success; never "done"): the frozen state of `linear.md` 0.5. The check-in
sets it only here, never moves a project out of it (no Completed; Canceled only when the user asks in a
check-in), never touches its stamps, and starts no builder, strategist, reviewer or librarian for it. The
report names it "waiting for human review". Every section that writes under a project points here.

**The changelog.** Once per project, when not there, append under `## [Unreleased]` of `CHANGELOG.md` the
line `- {project title} ({key}): {one sentence}`, the key being the Linear identifier.

**A replaced Document:** the librarian writes both sides (recipe 4.18); the orchestrator writes nothing.

---

## Cancel work

Recipe 4.24 (reason, top-down order, per-row writes, what is refused). **Only the orchestrator or the user
cancels**; other agents report work as not needed. Check the reason first (1 to 500 characters; else ask,
write nothing; never cut the owner's). Cancel the highest dropped row, never plan by plan. A Canceled row is
skipped.

| Row | Calls |
|---|---|
| requirement, plan | `orca linear comment add <KEY>` `guild:cancelled orchestrator <time> <reason>` (a child: `by <KEY>: <reason>`); `orca linear status set <KEY> --to '<status_canceled>' --json`; read back; move `<from> -> cancelled` |
| project | `get_project`; `save_comment` `projectId`; ONE `save_project` `id`, `state` `Canceled`, `labels` without `<label_project_proposed>`; read back; move |
| goal | `save_comment` `initiativeId`; the record write (`save_initiative` `id`, `description`) with `<label_goal_cancelled>`, read back; then its projects |

A status refused after the comment: report, repeat only the status. A waiting project is cancelled only in a
check-in on the user's word, **never in a shift**.

**After the cancel:** (1) work the lists out again and close each row of `issues_open_on_cancelled_work` by
§ *Close or reopen an issue* with `<KEY> was cancelled: <reason>` cut to 500; (2) report rows cancelled and
issues closed; (3) say what waits: `plans_blocked` (`orca linear issue <PLAN> --relations --json`) and projects
whose `depends_on` names a cancelled one; a cancel never removes a dependency, the user decides; (4) apply the
roll-up (point 1).

---

## Bring cancelled work back

Recipe 4.25: the row's own level only, **from the top**. **Linear will not refuse this: check it first:**
read the parent (`orca linear issue <REQ> --json`, `get_project`, `get_initiative`); under a Canceled parent,
or a requirement or plan under a Completed project, stop and name the parent. Status first, then
`guild:reopened <agent> <time> <guild word>` and the move comment.

| Level | Writes | Move |
|---|---|---|
| plan | `release` `reset: the plan was reopened`; `status set --to '<status_todo>'` | `cancelled -> open` |
| requirement | `status set --to '<status_todo>'`; its plans stay Canceled | `cancelled -> open` |
| project | the record write clearing approval, review and documentation stamps; `save_project` `id`, `state` `Backlog`, `labels` without `<label_project_proposed>` | `cancelled -> draft`, then Steps 2.1 and 3 again |
| goal | the record write removing `<label_goal_cancelled>` (restoring `<label_goal_standing>` when the cancel comment says so). A Completed goal: `save_initiative` `status` `Active` (a project In Progress or Completed) or `Planned` | from its guild word |

Nothing below reopens, **no issue reopens**, a sent-back or waiting project is never reopened by the guild,
and **a reopen waits** for the next roll-up point.

---

## Close or reopen an issue

The same rule as the other backends (recipe 4.12). **Always closed with a reason**, never in the body.
**Linear will not refuse this: check it first** with `orca linear issue <ISSUE> --json`.

| Move | Check | Writes |
|---|---|---|
| close | reason 1 to 500 characters; Todo or In Progress (else report) | `guild:closed orchestrator <time> <reason>`; `status set <ISSUE> --to '<status_canceled>' --json`; move `<from> -> wontfix` |
| reopen | Canceled or Done; its project, requirement and plan not Canceled (else reopen that first) | `guild:reopened orchestrator <time> open`; `status set <ISSUE> --to '<status_todo>' --json`; move `wontfix -> open` or `done -> open` |

A closed issue keeps `fix_plan` and relations and never gets a fix plan. Reopening work never reopens an
issue. An issue filed on cancelled work after the cancel stays open, left out of `open_issues`: it is in
`issues_open_on_cancelled_work` (breach `issue-open-on-cancelled-work`); close it with `<KEY> is cancelled:
the issue was filed on cancelled work`, a shift without asking.

---

## Standing goal

A standing goal gets no close move. Initiatives have no switch: the goal record's `markers` line holds
`<label_goal_standing>` (not a Linear label; recipe 4.1). Set it at creation or later by one write:
`get_initiative`, then `save_initiative` `id`, `description` with only the record changed, then read back.

Setting it closes and reopens nothing. Write one move comment on the Initiative with the status it already
has, `<status> -> <status> standing goal set`, so the change shows in `recent_changes`. A goal without the
marker may be closed by the roll-up. The marked goals are the standing goals list (`linear.md` 1.8.2).

---

## Goals that may be complete (Step 7)

A complete goal (`linear.md` 1.8.1) that is not standing gets a close move, applied by the orchestrator as any
roll-up move. Offer every row of `goals_complete` the same way: `auto_close` false is a standing goal that
looks complete; true is a close move not applied yet, or a goal complete before it was reopened.

**Check-in only:** show the goal, its criteria and projects; `AskUserQuestion`: **Close the goal**, **More is
needed** (ask what is missing, spawn `guild:project-manager` with *projects* and the answer, go to Step 2),
**Not now**. **Close:** `get_initiative` first; if not closed, `save_initiative` `id`, `status` `Completed`
and the move `<from> -> done`; already closed or cancelled: tell the user, write nothing.

**A shift never closes a goal**; it lists them, "close it by hand if you agree". A goal holding a waiting
project is not complete: say it waits on its project and the owner.

---

## Wrap up (Step 8)

1. **Apply the roll-up once**, read again, and check no move is left. That read feeds the summary.
2. **At the top, when not empty** (layout is the skill's): `projects_proposed` (stopped first),
   `goals_complete`, `plans_stuck` with their issue, `open_issues` left after the second review,
   `projects_sent_back` at the cap with the reason, `projects_for_human_review`, `plans_blocked` with what
   they wait on. A waiting project by key, title, `waiting_since` and pull request address, under what waits
   on the user, never counted as finished; the first line gains `waiting for human review: {n}` beside
   `reviewed` and `documented`, and its goal's line adds "{n} for review".
3. **Check the move comments** of the session (§ *Move comments*).
4. **Stamp the last check-in, last:** `save_comment` `initiativeId`, `guild:fact:last-checkin orchestrator
   <time> <facts>` on the goal worked on (recipe 4.20). Nothing after it.

---

## Shift (the calls of `guild:shift`)

A check-in with nobody watching: records as comments on one Initiative (recipe 4.21, with the reading rules
of 4.20), lists worked out like the check-in, nothing in a file (no `.guild/guild.db`, no state file). It
runs check-in Steps 1.1 to 1.3 with the setup messages of `linear.md` 0.6 and stops with the message when a
part is missing. It never sets up a board, writes `.guild/config.yaml` or creates a label: a missing label is
a stop naming each.

**The records' Initiative** (rule of 4.20): the live goal with the highest guild priority, then the first
exact title. The start record names it; the end record and stall counter go on it. A goal kept as a label:
its first Linear Project. A record counts only when by `orchestrator` and authored by the signed-in user
(`get_user` `query` `me`).

| Step | Calls | Rule |
|---|---|---|
| preflight | lists from the daily read | `brief.facts` `goals_open` 0 is a stop `idle` (a shift never creates a goal). Close each row of `issues_open_on_cancelled_work` without asking and keep the keys: the preflight's one write |
| open shift? | `list_initiatives`; `list_comments` `initiativeId`, `orderBy` `createdAt`, all pages | pair `fact:shift-start` and `fact:shift-end` by id. Open on two Initiatives: stop, report both. An open shift is resumed with its start budget, writes no comment of its own, ends with its id |
| open | `save_comment` `initiativeId`: the `fact:shift-start` record, then `guild:log orchestrator <time> shift <id> stall 0`; read both back | **Linear will not refuse this: check it first:** never a second start while one is open; read again after a timeout |
| approval rule 1 | `orca linear list-issues --team '<team>' --project '<project>' --label '<label_source_requirement>' --limit 1 --json` | empty passes; then the three writes of § *Approve (Step 3)* with `approved_by: orchestrator` |
| stop check | lists worked out with the start record's time as the mark | the seven reasons of `guild:shift`, below |
| close | `save_comment` `initiativeId`, `guild:fact:shift-end orchestrator <time> shift <id> stop reason: <reason> note: <note> projects <n> minutes <n>`; read back | the reason from `guild:shift` |

Start record format: `fact:shift-start` of `linear.md` 1.6, `<id>` `SHIFT-<YYYYMMDDTHHMMSSZ>` and the branch
`guild/shift-` with the same time. Budget 3 projects and 120 minutes unless the user named others, asked
once. The stall counter is unconfirmed (4.21).

| Stop measure | From |
|---|---|
| projects started | distinct projects with a `move` comment ending in `-> in-progress` (a reason after it still counts), newer than the start, from `recent_changes`; when `recent_changes_truncated`, read each Project's comments. A sent-back project taken in counts |
| minutes | `generated_at` minus the start time |
| stall | `changes_since_checkin`; when no agent runs, compare with the newest stall counter: the same number twice is a stop `infrastructure`. Write the counter each time as a new comment, read back |

The records' Initiative closed or cancelled during the shift: stop with `infrastructure`, naming it.

**The morning report** (start time as the mark, order of `guild:shift`): `recent_changes`,
`projects_proposed`, `plans_stuck` and `plans_blocked`, `open_issues`, `goals_complete` with their switch,
`projects_for_human_review` with since when, `projects_sent_back`, and the keys closed in the preflight. A
project that ends waiting is under what waits on the user. **A shift never cancels, marks done, sends back or
clears a waiting project.** A sent-back project is taken in (§ *After a Send back*) and gets the one fix round
at `review_rounds` 0 or 1; at 2 it is listed with its open issues and the reason.

---

## Check the board

After a step that should leave the board as it was, or at the end of a run: the validate read of recipe 4.22,
then the breaches of `linear.md` 1.8.4 (recipe 4.23), reported as `breaches`, `checked`, `not_checked` and
`ok`. The condition of each breach is its `Means:` line in `docs/expectations-linear.md`, and the names of the
breaches and of the checks the rows cannot prove (`not_checked`) are listed in 1.8.4. Breaches are complete
only on the validate read: report them from no other. Read-only. No fingerprint exists on Linear: to compare
a board before and after a step, compare two results of these checks. A breach is reported with its rows and
never repaired by hand.
