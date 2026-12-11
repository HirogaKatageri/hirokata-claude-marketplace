# Board calls for the orchestrator, on Linear

**Contents**

- The lists
- Move comments
- Set up and report
- Define
- Read back
- Project card
- Propose, approve, send back
  - Propose (Step 5)
  - Approve (Step 6)
- Cancel work
- Bring cancelled work back
- Close or reopen an issue
- Standing goal
- Check the board

The writes and reads of `board-sql.md` and `board-kumiai.md`, as `orca linear` commands and Linear MCP
tool calls, for `backend: linear`. Each heading has the same name as there, so "`board-sql.md`
§ *Cancel work*" means this page's *Cancel work*. *Move comments* is added because Linear has no event
feed.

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
| endings | an issue is always closed with a reason, then Canceled |

### The lists

Linear has no views. **Claude works out every list from the rows**: read with recipe 4.22 (the validate read
for § *Check the board*), read the rows in guild words (`linear.md` 1.8.1), and work out the lists and
`brief.facts` (1.8.2) and the breaches (1.8.4).

- Only a complete read counts; a rate limit follows `linear.md` 0.4. Never work a list out from part of the
  rows. Two reads that disagree (someone wrote between): read again before an approval.
- Nothing is kept in a file under `.guild/`.

| Area | Lists (`linear.md` 1.8.2) |
|---|---|
| plans | `plans_blocked` |
| what is missing | `goals_without_projects`, `projects_without_requirements`, `requirements_without_plans`, `plans_without_capabilities`, `projects_to_propose` |
| project steps | `projects_proposed` |
| goals, progress | standing goals, `goal_progress`, `project_progress`, `requirement_progress` |
| issues | `open_issues`, `issues_open_on_cancelled_work` |
| numbers, changes | `brief.facts`, `recent_changes`, `recent_changes_truncated`, cancelled work |
| checks | `breaches`, `checked`, `not_checked`, `ok` (1.8.4, validate read only) |

---

## Move comments

**Every move the orchestrator makes writes one move comment on the row** (recipe 4.19). Format:
`guild:move orchestrator <time> <from> -> <to> <reason>`, guild words only, the reason short and optional
(`user approved`), **never signed `user`**.

**Which moves:** propose, approve, request changes, cancel, reopen of cancelled work, closing or reopening
an issue.

| Row | Call |
|---|---|
| Project, Initiative | `save_comment` `projectId` or `initiativeId`, `body` |
| requirement, plan, guild issue | `orca linear comment add <KEY> --body-file - --write-id <uuid> --json` |

| Rule | Detail |
|---|---|
| last write | after the status is written and read back |
| not idempotent | read the newest `move` of the row first; the same text means it is recorded |
| comment failed after the status | report it, write it once on the next step, never move the row again |
| a move without its comment | nothing else finds it: keep the list of moves made this session, check the newest `move` of each at the end of the session (Step 7), write a missing one and report it. A row moved earlier or by hand is only reported |

---

## Set up and report

**Connect and check** (Step 1, the **On `backend: linear`** branch of `references/setup.md`), once per
session: Claude runs the setup check of `linear.md` 0.6, steps a to g, and shows its `stop <step> <message>`,
`skip <step> ...` and `pass ...` lines word for word. The messages live in 0.6 only. No schema, no contract
gate (Kumiai only).

**Report** (Step 2), in the two or three lines of `planning.md`, from recipe 4.22:

| Tell | List |
|---|---|
| numbers, cancelled work | `brief.facts` (`goals_open`, `work_cancelled`) |
| goals | `goal_progress` |
| waiting for the user's approval | `projects_proposed` |
| issues on cancelled work | `issues_open_on_cancelled_work` |

Close each row of `issues_open_on_cancelled_work` (§ *Close or reopen an issue*) with the reason `<KEY> is
cancelled: the issue was filed on cancelled work`, in one report line.

---

## Define

Read with recipe 4.22 and work out:

| Missing | List |
|---|---|
| a goal's projects | `goals_without_projects` |
| a project's requirements | `projects_without_requirements` |
| a requirement's plans | `requirements_without_plans` |
| a plan's capability label | `plans_without_capabilities` |
| ready to propose (Step 5) | `projects_to_propose` |

Repeat Step 4 until the first four are empty. Each agent writes with its recipe (`linear.md` 4.1 to 4.8);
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

What Step 6 shows. **Linear will not refuse this: check it first:** only a project in Backlog with
`<label_project_proposed>`. One-row reads of recipe 4.22:

| Read | Call |
|---|---|
| project (body, record, `depends_on`), goal | `get_project` `query`; `get_initiative` `query` |
| requirements, plans, issues | `orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json`, all pages |
| one requirement, its plans | `orca linear issue <REQ> --json`; `orca linear list-issues --parent-id <REQ> --limit 100 --json` |
| a plan's blockers | `orca linear issue <PLAN> --relations --json` |
| `requirement` issues, any status | `orca linear list-issues` with `--label '<label_source_requirement>'` |

Show the project and goal; each requirement with its acceptance criteria; each plan on one line (capability
words after `<label_capability_prefix>`, `files:`, blockers, the roster agent that covers the plan, by the rule of `planning.md` Step 1);
and **first**, for a project back from a stopped run (`stop_issues`), the open `requirement` issues. Only the
first paragraph of a plan body, after its `files:` line and title.

---

## Propose, approve, send back

### Propose (Step 5)

Propose the rows of `projects_to_propose` by recipe 4.3; the roster check of `planning.md` is unchanged. A
project with a requirement without a plan, or a plan without a capability label, is not in the list and
gets no write. **Linear will not refuse this: check it first.**

| Step | Call | Rule |
|---|---|---|
| check | `get_project` `query` | Backlog, no `<label_project_proposed>`. Otherwise report and leave it |
| write | `save_project` `id`, `state` `Backlog`, `labels` (the labels read plus `<label_project_proposed>`) | read back |
| comment | § *Move comments*, `draft -> proposed` | |

### Approve (Step 6)

**The user's yes is the trigger: nothing is written before it.** `AskUserQuestion`, one question per project,
up to four per call, the four answers of `planning.md` (Approve, Request changes, Drop it, Not now). No plan is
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
unfinished stop: report it and write nothing; never approve on a guess.

**Then close the stop issues as Done**: each open `requirement` issue of the project, one by one (recipe
4.12, not § *Close or reopen an issue*): `orca linear issue <ISSUE> --json` reads Todo or In Progress;
`orca linear status set <ISSUE> --to '<status_done>' --json`; move `<from> -> done user approved`.

**Request changes** (also changes typed in "Other"): the words go to the project-manager (requirements) or the
strategist (plans). Check the project is proposed; `save_project` `id`, `state` `Backlog`, `labels` without
`<label_project_proposed>`; move `proposed -> draft user asked for changes`; Step 4 writes it again.
**Drop it** is § *Cancel work* with the user's reason. **Not now** leaves it proposed.

| Rule | Detail |
|---|---|
| a person edited the description | rewrite the record alone, found by its fence (`linear.md` 1.5) |
| who stamps | only the orchestrator, on the user's yes; `references/dispatch-prompts.md` tells every other agent |
| shape | recorded at approval; a later change is one write of the `shape` line |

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

A status refused after the comment: report, repeat only the status.

**After the cancel:** (1) work the lists out again and close each row of `issues_open_on_cancelled_work` by
§ *Close or reopen an issue* with `<KEY> was cancelled: <reason>` cut to 500; (2) report rows cancelled and
issues closed; (3) say what waits: `plans_blocked` (`orca linear issue <PLAN> --relations --json`) and projects
whose `depends_on` names a cancelled one; a cancel never removes a dependency, the user decides.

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
| project | the record write clearing approval, review and documentation stamps; `save_project` `id`, `state` `Backlog`, `labels` without `<label_project_proposed>` | `cancelled -> draft`, then Steps 5 and 6 again |
| goal | the record write removing `<label_goal_cancelled>` (restoring `<label_goal_standing>` when the cancel comment says so). A Completed goal: `save_initiative` `status` `Active` (a project In Progress or Completed) or `Planned` | from its guild word |

Nothing below reopens, and **no issue reopens**.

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
the issue was filed on cancelled work`.

---

## Standing goal

A standing goal gets no close move. Initiatives have no switch: the goal record's `markers` line holds
`<label_goal_standing>` (not a Linear label; recipe 4.1). Set it at creation or later by one write:
`get_initiative`, then `save_initiative` `id`, `description` with only the record changed, then read back.

Setting it closes and reopens nothing. Write one move comment on the Initiative with the status it already
has, `<status> -> <status> standing goal set`, so the change shows in `recent_changes`. The marked goals are the standing goals list (`linear.md` 1.8.2).

---

## Check the board

After a step that should leave the board as it was, or at the end of the session: the validate read of recipe 4.22,
then the breaches of `linear.md` 1.8.4 (recipe 4.23), reported as `breaches`, `checked`, `not_checked` and
`ok`. The condition of each breach is its `Means:` line in `skills/validate/references/expectations-linear.md`, and the names of the
breaches and of the checks the rows cannot prove (`not_checked`) are listed in 1.8.4. Breaches are complete
only on the validate read: report them from no other. Read-only. No fingerprint exists on Linear: to compare
a board before and after a step, compare two results of these checks. A breach is reported with its rows and
never repaired by hand.
