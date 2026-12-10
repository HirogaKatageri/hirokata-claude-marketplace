#!/usr/bin/env python3
r"""linear_board.py: the views, the roll-up and the validate checks of the guild board, over live Linear rows.

On the local board and on Kumiai the database holds views, triggers and checks. Linear has none of
them. This script is their counterpart on `backend: linear`. It makes no call at all: the session
reads the rows from Linear (the orca commands and the Linear MCP tools of `references/linear.md`
section 0.3), puts them in one JSON document, and runs this script. The script reads that document,
works out the lists, the roll-up moves and the breaches in guild words, and prints one JSON document.
It stores nothing, writes nothing to Linear and never refuses a move: the orchestrator applies the
`moves` it prints.

Standard library only. One file on purpose: `python3 -I` does not put this folder on the import path,
so a sibling module could not be imported.

Run
---
    python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/linear_board.py" < rows.json
    python3 -I linear_board.py --list-breaches

The rows come on standard input and the result goes to standard output. The script uses no network and
opens no file (the sample fixture is read by tests only). It writes nothing to disk and reads no
environment variable for its result. The same input and the same `now` give the same bytes.
`--list-breaches` is the only option. It reads no standard input and prints the list of breach names.

Input
-----
One JSON object. Keys and fields that this header does not name are ignored, and the result does not
change. A time is `YYYY-MM-DDTHH:MM:SSZ`, in UTC; a row time may also carry fractional seconds
(`2026-12-10T09:00:00.000Z`, the form Linear gives: unconfirmed, the run of 2026-12-10 did not show it). The names of the
fields follow `references/linear.md` (the data model of section 1). The sample fixture
`skills/warehouse/scripts/fixtures/linear-board-sample.json` holds every key and field below, and a
unit test compares the two.

Top-level keys:

    `schema`        required  The integer 1 (a float such as 1.0 too is refused). Any other value is refused.
    `team`          required  The team key of the board (`linear.team`), for example `IMA`.
    `now`           optional  The time of the run. Without it the script reads the clock. It is printed as
                              `generated_at`.
    `last_checkin`  optional  The time of the last check-in (the newest `fact:last-checkin` comment of
                              the Initiative), or null. It is the cutoff of `recent_changes`.
    `names`         optional  The team's own status and label words: the keys of the `linear:` block of
                              `linear.md` 0.1 (the constant `DEFAULT_NAMES` lists them with their
                              defaults). A key that is left out, or empty, takes its default.
    `initiatives`   required  The goals: a list of Initiative rows.
    `projects`      required  The Linear Projects: a list of project rows.
    `issues`        required  The Issues of the team: requirements, plans and guild issues, told apart
                              below.
    `documents`     required  The library: a list of Document rows.

A list may be empty. Every row is an object with an `id`. A row that is not an object, or has no `id`, is
refused (exit 1) and the line names the list and the position. A row that can be read but is wrong in
meaning (a plan whose requirement is missing, an unknown status) is kept, and the fault is a breach.
Two rows of one list with the same `id` are kept, and each repeated id is the G1 breach `duplicate-id`.

Rows of `initiatives` (a goal; the key of a goal is its exact title, `linear.md` 1.1):

    `id`               required  The key: the exact title of the Initiative.
    `title`            optional  The title; the key when left out.
    `status`           optional  The Initiative status: Proposed, Planned, Active, Completed or Canceled
                                 (write list seen on 2026-12-10; only Planned tried, rest unconfirmed).
    `description`      optional  The description, with the goal record at its end (`linear.md` 1.2, 1.5).
    `priority`         optional  The Linear priority, 0 to 4. The exact guild value is in the record.
    `success_criteria` optional  The success criteria text. The session cuts it from the Initiative
                                 description by the rule of `linear.md` 1.2 and passes it here; without it
                                 the goal shows `null`.
    `url`              optional  The Linear address of the row.
    `created_at`       optional  Time.
    `updated_at`       optional  Time.
    `comments`         optional  A list of comments (below): the facts and the cancel reason of the goal.

Rows of `projects` (a project; the key is the identifier the tools show, for example `P-IMA-12`):

    `id`           required  The key of the Linear Project.
    `title`        optional  The name of the Project.
    `status`       optional  The Linear Project status: Backlog, Planned, In Progress, In Review (the name
                             of `status_project_in_review`: a project that waits for human review),
                             Completed or Canceled (In Review was seen on 2026-12-10; Planned, Completed and
                             Canceled are unconfirmed).
    `labels`       optional  The workspace project labels, a list of names (`proposed`). No label marks
                             human review: the Project status `In Review` does.
    `description`  optional  The description, with the Guild record at its end (`linear.md` 1.5).
    `initiative`   optional  The key of the Initiative the project belongs to.
    `priority`     optional  The Linear priority, 0 to 4. The exact guild value is in the record.
    `url`          optional  The Linear address of the row.
    `created_at`   optional  Time.
    `updated_at`   optional  Time.
    `completed_at` optional  Time the project was completed in Linear.
    `comments`     optional  A list of comments: approved, reviewed, documented, move and cancelled, and
                             the owner's Project comments that start with `Send back:` (the reason of a
                             Send back; they are not guild comments, `linear.md` 1.8).

Rows of `issues`. A row is a **guild issue** (a review finding, an execution failure, a discovered,
requirement-source or user issue) when its labels hold `label_review_finding`. Else it is a **plan** when
`parent` is set, and else a **requirement**. A plan is a sub-issue of its requirement:

    `id`           required  The Linear identifier, for example `IMA-123`: the guild key.
    `title`        optional  The title.
    `status`       optional  The team status name. A row with no status reads as unknown.
    `labels`       optional  The team labels, a list of names: capability, kind, source and severity.
    `description`  optional  The body. A last line `guild-priority: 5` holds a guild priority of 5.
    `priority`     optional  The Linear priority, 0 to 4.
    `url`          optional  The Linear address of the row.
    `created_at`   optional  Time.
    `updated_at`   optional  Time.
    `parent`       optional  The identifier of the requirement. It is what makes the row a plan.
    `project`      optional  The key of the Linear Project (requirements and guild issues).
    `requirement`  optional  A guild issue: the identifier of its requirement.
    `plan`         optional  A guild issue: the identifier of its plan.
    `fix_plan`     optional  A guild issue: the identifier of its fix plan.
    `found_by`     optional  A guild issue: who found it.
    `file`         optional  A guild issue: the file it is about.
    `line`         optional  A guild issue: the line it is about.
    `files`        optional  A plan: the paths it touches, a list.
    `relations`    optional  A list of relations (below).
    `comments`     optional  A list of comments: claim, release, log, finish, move, cancelled, closed.

A guild issue keeps its requirement, plan, fix plan, file, line and finder as lines of its description
(`linear.md` 1.1). The recipes write them, so the session reads those lines and passes the values in the
fields above: the script never parses a description for them.

Rows of `documents` (a library Document):

    `id`           required  The identifier of the Document.
    `title`        optional  The title, with the prefix `[kind][keyword, keyword] Title` (`linear.md` 1.7).
    `content`      optional  The text, with the supersede marks and the links to other Documents.
    `url`          optional  The Linear address: what the supersede marks and links of other Documents name.
    `project`      optional  The key of the Linear Project it is attached to.
    `author`       optional  The author.
    `status`       optional  `draft`, `current` or `rejected`. A Linear Document has no status
                             (unconfirmed, the run of 2026-12-10 read no Document), so the default is `current`; a
                             Document that holds a `Superseded by:` line reads as `superseded`.
    `created_at`   optional  Time.
    `updated_at`   optional  Time.

Each comment of a `comments` list is an object with:

    `id`           optional  The comment id. It breaks a tie between equal created times.
    `created_at`   optional  Time: the Linear created time, which orders comments. A guild comment
                             without it is the G4 breach `bad-timestamp`.
    `body`         optional  The text. Only its first line is read, by the grammar below.

Keys are snake_case as named here: the session turns the tool key `createdAt` into `created_at`; a key the
header does not name (such as `createdAt`) is ignored.

Each relation of a `relations` list is an object with:

    `type`         optional  `blocks`, `blocked-by`, `related` or `duplicate`. Only the first two are
                             dependencies.
    `issue`        optional  The identifier of the other issue.

Output
------
One JSON object, with the keys in this order (the constant `OUTPUT_SECTIONS`). Every section is always
there: an empty list, a count of 0, `breaches` `{}` and `ok` true on an empty board.

    `generated_at`                   The time of the run: `now` of the input, or the clock.
    `plans_ready`                    Plans to build now.
    `plans_blocked`                  Open plans that wait, and on what.
    `plans_running`                  Plans in progress with no open execution issue.
    `plans_stuck`                    Plans in progress with an open execution issue.
    `goals_without_projects`         Goals that still wait for a project.
    `projects_without_requirements`  Draft projects with no live requirement.
    `requirements_without_plans`     Live requirements of a draft project with no live plan.
    `plans_without_capabilities`     Live plans of a draft project with no capability.
    `projects_to_propose`            Draft projects that are fully written.
    `projects_proposed`              Projects that wait for the user.
    `projects_ready`                 Approved or running projects whose own dependencies are done.
    `projects_to_review`             Done projects nobody has reviewed.
    `projects_to_document`           Reviewed projects nobody has documented.
    `projects_for_human_review`      Projects in the Project status `In Review`, oldest first.
    `projects_sent_back`             Projects the owner sent back from human review (In Progress, review
                                     stamps kept, the newest move is into review), with the reason.
    `goals_complete`                 Goals that may be complete.
    `goal_progress`                  Totals per goal.
    `project_progress`               Totals per project.
    `requirement_progress`           Totals per requirement.
    `open_issues`                    Open guild issues that are not on cancelled work.
    `issues_without_fix`             Open issues that need a fix plan.
    `issues_open_on_cancelled_work`  Open issues whose plan, requirement or project is cancelled.
    `docs_current`                   Live library Documents.
    `brief`                          An object with `facts`: the brief facts, as `{ord, fact, value}`.
    `recent_changes`                 The newest changes, newest first, at most 100.
    `recent_changes_truncated`       True when more than 100 changes existed.
    `moves`                          The roll-up moves to apply, as `{row, level, from, to}`.
    `breaches`                       An object keyed by invariant id: each a list of `{breach, row, detail}`.
    `checked`                        The invariant ids that ran.
    `not_checked`                    What rows cannot prove, as `{id, reason}`.
    `ok`                             True when no breach of any id exists.
    `rows`                           Every board row in guild words, for the dashboard.

The lists take their rules from the views of `schema.sql` (`v_plans_ready` and the others of the same
name), so the answer is the one the other backends give: the skills read the lists and never work out
a rule themselves. Cancelled work is never missing work and never progress.

Exit codes
----------
    0   a result was printed.
    1   a refusal: the input is empty, is not JSON, is nested too deeply to read, is not an object, has an
        unknown `schema`, lacks a
        required key, has a `now` or `last_checkin` that is not a time, or has a row that cannot be read
        (the line names the list and the position). Nothing is printed on standard output and one line is
        printed on standard error.
    2   a usage error: any argument other than `--list-breaches`, or `--list-breaches` with another
        argument. One usage line on standard error.
    3   an unexpected internal error. One line on standard error, never a traceback.

Grammar
-------
The script reads exactly two grammars, both owned by `references/linear.md`: the comment grammar of
section 1.6 (`guild:<kind> <agent> <ISO UTC time> <text>`, read on the first line of a comment) and the
Document title grammar of section 1.7 (`[kind][keyword, keyword] Title`). It reads no other. Every part
of the script that reads a comment or a title goes through the one parser (`parse_comment`,
`parse_title`, with `newest` and `of_kind`); the text of the prefix is the constant `GUILD_PREFIX`, the
kinds are the constant `COMMENT_KINDS` and the Document kinds are `DOC_KINDS`.

- A comment whose first token does not start with the prefix, or whose kind is not in `COMMENT_KINDS`,
  is ignored: it is not a breach, because people may comment on a row.
- A comment with a known kind but an agent or a time that cannot be read is ignored too, and it is the
  breach `comment-grammar` (id `G2`, the row it is on, the first 40 characters of the line).
- Only the first line of a comment is read. The newest comment of a kind is the one with the newest
  Linear `created_at`, then the larger comment id. The time written in the line is for display only. A
  guild comment with no `created_at` is reported (`bad-timestamp`), so the newest rule never guesses.
- A title that does not match the title grammar reads as kind `reference`, with no keywords, and is the
  breach `doc-prefix-unreadable`.
- When the grammar of `linear.md` changes, change two places and no other: the tables `COMMENT_KINDS`
  and `DOC_KINDS` here, and the sample fixture `evals/linear/fixtures/grammar-sample.json` named by
  `linear.md` 1.7.

The script never writes, repairs or rewrites a comment or a title.

Reading Linear words
--------------------
The part `read_board` turns the Linear rows into guild rows, so every list, move and breach works on
`draft`, `approved`, `open`, `done`, `cancelled`, `wontfix` and never on a raw Linear name. It is table
driven, and the tables are module constants that follow `linear.md` 0.5: `PROJECT_STATUS` (a Linear
Project status and the label that changes the reading), `WORK_STATUS` (requirement and plan),
`ISSUE_STATUS` (guild issues), `GOAL_STATUS` (Initiative status and the cancelled marker) and
`PRIORITY_FROM_LINEAR`. The team's own words come through `names`: a configured status word is mapped
back to its default word before the table is read, and labels are matched as written, never guessed. The
defaults are the constant `DEFAULT_NAMES`.

- A status, or a status and label pair, that the tables do not list reads as `unknown:<name>` (a project
  adds `+<label>`). The row is kept, is never ready, is never rolled up, and is the breach `<level>.status`
  of the vocabulary group. A row with no status reads as `unknown:`.
- The Guild record (`linear.md` 1.5) and the goal record (1.2) are found at the end of a description and
  the text above is ignored. No record: every stamp is empty. A record that is twice, is not the last
  block, or has a line that does not match, an unknown field or a field out of order: every stamp is
  empty, `record_ok` is false and it is the breach `record-unreadable`. A standing goal (marker
  `label_goal_standing`) reads `auto_close` false, every other goal true; both goal markers at once read
  as an unknown status.
- The priority is the exact guild value of the record (or the line `guild-priority: 5` of an issue), else
  the Linear value mapped back, else 3. A value that cannot be read is the breach `priority`.
- A plan has capabilities (the labels of the capability family, sorted, joined with `+` in `needs`, `-`
  when none), a kind (`build` or `fix`, `build` with a fault when there is no kind label), and
  dependencies: the `blocks` and `blocked-by` relations between plans, once each when both sides name
  them. `related` and `duplicate` are not dependencies. A target that is not a plan, or is not in the
  input, is kept and is a dangling link.
- Comments are read only through the parser above. The builder of a plan that is not `open` is the agent
  of its earliest live `claim` comment (a claim is ended by a newer `release` of the same agent or of
  `orchestrator`, or by a newer move back to `open`: the tie rule of linear.md 4.9), and the start time is
  the time of that comment. The cancel reason is the
  text of the newest `cancelled` comment, and a blank text reads as no reason.
- A parent that is not in the input is a dangling link (a G1 breach), never a crash.

Roll-up moves
-------------
`moves` is the work of the roll-up triggers of `schema.sql` (a plan starting starts its requirement, the
requirement starts its project, the project starts its goal, and the last plan or requirement done
finishes its parent), because Linear has no triggers. Each entry is `{row, level, from, to}` in guild
words, with `level` one of `requirement`, `project`, `goal`. The script only computes the list; whoever
applies it writes the moves, and the script never writes. The statuses that may start or finish are the
constants `REQ_MAY_START`, `REQ_MAY_FINISH`, `PROJECT_MAY_START`, `PROJECT_MAY_FINISH` and
`GOAL_MAY_START`. The project starts its goal when it is in progress, and a goal also starts when a
child project is done and the goal is not complete, because a project can finish in one run without
passing through `in-progress`. Each round works out every move from the statuses as they will be once the moves of
the earlier rounds are applied, and the rounds repeat until nothing is new, so one run prints the whole
chain, and applying the list and running again prints nothing (the roll-up is idempotent). The list is
child first (requirement, project, goal), then by identifier, so applying it in order is always valid;
the two moves of one row stay in the order they happen. A plan never moves. A project that waits for its
owner (`for-human-review`, the Project status `In Review`), and a project the owner sent back
(`is_sent_back`), is never moved and never moves its goal; the requirement moves under it still print. A cancelled row is never moved, no start
is printed for a cancelled requirement, project or goal, and a requirement or project with only
cancelled children finishes nothing; a cancelled child counts as a finished sibling when at least one
child is done. A goal that `goal_is_complete` calls complete, whose `auto_close` is true, gets the move
to `done`; a standing goal (`auto_close` false) gets none and stays in `goals_complete`. The script never
prints a cancel move. A complete goal that the board missed gets its close move on every run until it is
applied (the local board waits for the owner instead). A row with an `unknown:` status never moves
and never moves a parent, and nothing moves back, to `draft`, `proposed` or `approved`, or into or out
of `for-human-review` (the Project status `In Review`).

Brief facts
-----------
`brief.facts` is the Linear counterpart of the view `v_brief` of `schema.sql`: `{ord, fact, value}` in the
same order, with the values as text. It differs from `v_brief` in three ways only. There is no `actor`
fact, because the script has no actor. `events_since_checkin` is named `changes_since_checkin`, and it
counts the whole recent-changes list before the cut to 100. `projects_for_human_review` is added right
after `projects_to_document`. The `ord` numbers run 1 up in the order printed. Every count is the length
of the list already built (a count never has a second source) and leaves cancelled work out, as `v_brief`
does; `work_cancelled` counts the cancelled goals, projects, requirements and plans. `last_checkin` is the
input value or `null`. A change is a move comment or a cancel comment at or after the last check-in, or
an `updated` entry for a row changed since then that has no such comment. Its time is the time written in
the comment, and a time in the future of `now` is kept.

Dashboard rows
--------------
`rows` holds every board row in guild words, so the dashboard converter needs nothing but this output.
`rows.goals`, `rows.projects`, `rows.requirements`, `rows.plans`, `rows.issues` and `rows.docs` are each
ordered by priority, created time and identifier. Every row has exactly the keys of `ROW_FIELDS[level]`
(a module constant, in order), named like the columns of the local tables; a value that is not known is
`null`, never missing. Cancelled rows are present with status `cancelled`, and every project that waits
for its owner is present with status `for-human-review` (read from the Project status `In Review`). A
project row has `waiting_for_owner` (true for a project in `projects_for_human_review` or
`projects_sent_back`) and `record_ok`; with an unreadable
record its stamps and `review_rounds` are `null` and `record_ok` is false. A plan with no claim comment
has `claimed_by` null. A Document with no readable prefix has kind `reference` and no keywords. `rows`
also holds `goal_progress`, `project_progress`, `requirement_progress`, `recent_changes` and
`brief_facts` (the brief facts): the very same objects as the sections of the same name, never computed
twice. No description text of a requirement or a plan is in `rows`, only titles.

Sample fixture
--------------
`skills/warehouse/scripts/fixtures/linear-board-sample.json` is a small clean board: the contract between
this header and the sessions that call the script. It has every key and field named above.

Rules the database enforced
---------------------------
On the local board and on Kumiai the database refuses some writes. Linear refuses none of them: any
session can write any status, comment or label. So on `backend: linear` these rules are not refusals.
The script reports each one that rows can show as a breach, and it never refuses a move: it only reads
and prints. The rules, and what shows each of them here:

- A plan starts only in an approved or running project: the G6 breaches `plan-out-of-turn` and
  `plan-moved-in-unapproved-project`.
- A reviewer never built a plan of the project they review: the G7 breach `reviewer-built-a-plan`.
- A cancel needs a reason: the G9 breach `cancelled-no-reason`.
- A cancelled parent takes no live child: the G5 breach `cancelled-parent-live-child`.
- A cancelled row moves only to reopen (a goal, requirement or plan to `open`, a project to `draft`):
  no row can show it, because a row holds its latest status and not the history of its moves. It is held
  by the `move-order` entry of `NOT_CHECKED`.
- A done project is not cancelled: no row can show it either, for the same reason. It is held by the
  `move-order` entry of `NOT_CHECKED`.

A run that passes is therefore never proof of the last two. `--list-breaches` prints every name and
every `NOT_CHECKED` entry.

Breach list
-----------
The constants `BREACHES` and `NOT_CHECKED` hold the names; `--list-breaches` prints them. `BREACHES` is a
tuple of `{id, breach, meaning, same_as}`: the invariant id, the breach name, one line of meaning, and
the name of the same rule in `docs/expectations.md` (an empty string when the rule exists only here). A
check can only emit a name that is in `BREACHES`; any other name is a bug and exits with code 3.
`NOT_CHECKED` is a tuple of `{id, reason}`: what a read of Linear rows can never prove (who moved a
status, whether the owner really decided, anything that needs a history of events, the order of moves in
time, and the checks that only the SQL board can run). A run that passes is never proof of those.

The report is `breaches`: an object keyed by invariant id, a list for every id that ran (an empty list
when the board is healthy), each line `{breach, row, detail}` with three strings. The lines of one id are
ordered by breach name, then row, then detail. A row is named by its Linear identifier (or the Document
id). One fault gives one line, so a row with two faults gives two lines. `checked` lists the ids that ran,
in the order of the table `CHECKS` (one function for each group, so one id can be asked for alone).
`ok` is true when no id has a line. The groups so far are G1 (a link names a row that is in the input and
is the right kind of row, cancelled rows too; and no id is given to two rows of one list), G2 (every fault found while reading: an unknown status, a
bad word, an unreadable record, a comment that breaks the grammar) and G3 (the identifier of a
requirement, a plan or a guild issue is the team key, a dash and digits, compared as written; a Project,
an Initiative and a Document have no team identifier and are left out), G4 (the approval and review
stamps of the Guild record, and any time that cannot be read; a sent-back project keeps its review stamps
and is legal), G6 (a plan past `open` in a draft project, a running plan in a proposed project, or a
plan past `open` in a project with no `approved_at`; a done plan of a project with an earlier `approved`
comment is not out of turn), G7 (the reviewer built a plan, is not named reviewer, or a builder is named
reviewer; the builder of a plan is the agent of its earliest live `claim` comment) and C3.a (a plan past `open`
with no claim comment, an open plan whose newest claim is newer than its newest `release` or move back to
`open`, and a done plan with no `log` comment). A cancelled plan is never out of turn, and a cancelled
project is never `approved-without-who-or-when`. G5 holds the roll-up to the rows: a finished row (one
done child, every child done or cancelled, the one helper `all_finished`) must be closed, a done row
needs its children done, a cancelled parent has no live child, an open or in-progress issue is not on
cancelled work (one line for each cancelled level, from `issue_cancelled_levels`, the same issues as
`issues_open_on_cancelled_work`), and a project that waits for its owner is sound. A roll-up that waits
to be applied shows here and in `moves` at once, and applying the moves clears it. A complete goal that
is still open is not a breach. G9 has the one form that rows can show, `cancelled-no-reason`: a cancelled
goal, project, requirement or plan has no cancel reason comment, or a blank one.

G8 holds the guild issues to their links (the requirement, the plan and the fix plan are under the project
of the issue, a fix plan is of kind `fix`, a `fix` plan is linked by some issue, an open issue does not
have a done fix plan and a done issue has one), cancelled rows too. G10 reads the library through the title
and link parsers (a Document of a project with no review, a live Document with no keyword, an empty text,
a Document a current one supersedes that is not marked superseded, a marked Document nothing supersedes,
and a title that does not parse). C1.a holds the live rows of a project that is not draft or cancelled to
be fully written (a requirement, a plan, a capability, a body). A project with only cancelled
requirements, and a requirement with only cancelled plans, are not fully written: this is stricter than
the SQL of `docs/expectations.md`, which counts a cancelled child. C1.b holds the dependencies of live rows:
a plan blocked by a plan of another project, and a loop of plans or of projects of any length. The loops
come from one search written with an explicit stack (Tarjan), linear in rows plus links, and each loop is
one line named by its first id; loops that share plans are one line naming all of them. G8 and G10 hold
for cancelled rows; C1.a and C1.b do not.
"""
import json
import re
import sys
from collections import Counter, namedtuple
from datetime import datetime, timezone

SCHEMA_VERSION = 1

# The keys of the input document. The header names each of them; a test compares the header, this
# tuple and the sample fixture.
INPUT_KEYS = ("schema", "team", "now", "last_checkin", "names",
              "initiatives", "projects", "issues", "documents")
REQUIRED_KEYS = ("schema", "team", "initiatives", "projects", "issues", "documents")
ROW_LISTS = ("initiatives", "projects", "issues", "documents")

# The fields of each row type, and of a comment and a relation. The header names each of them.
ROW_KEYS = {
    "initiatives": ("id", "title", "status", "description", "priority", "success_criteria", "url",
                    "created_at", "updated_at", "comments"),
    "projects": ("id", "title", "status", "labels", "description", "initiative", "priority", "url",
                 "created_at", "updated_at", "completed_at", "comments"),
    "issues": ("id", "title", "status", "labels", "description", "priority", "url", "created_at",
               "updated_at", "parent", "project", "requirement", "plan", "fix_plan", "found_by",
               "file", "line", "files", "relations", "comments"),
    "documents": ("id", "title", "content", "url", "project", "author", "status", "created_at",
                  "updated_at"),
}
COMMENT_KEYS = ("id", "created_at", "body")
RELATION_KEYS = ("type", "issue")

# The sections of the output, in order. The header names each of them.
OUTPUT_SECTIONS = (
    "generated_at",
    "plans_ready", "plans_blocked", "plans_running", "plans_stuck",
    "goals_without_projects", "projects_without_requirements", "requirements_without_plans",
    "plans_without_capabilities",
    "projects_to_propose", "projects_proposed", "projects_ready", "projects_to_review",
    "projects_to_document", "projects_for_human_review", "projects_sent_back", "goals_complete",
    "goal_progress", "project_progress", "requirement_progress",
    "open_issues", "issues_without_fix", "issues_open_on_cancelled_work", "docs_current",
    "brief", "recent_changes", "recent_changes_truncated", "moves",
    "breaches", "checked", "not_checked", "ok", "rows",
)

def breach_entry(check_id, name, meaning, same_as=""):
    """One entry of the breach list. `same_as` is the name of the same rule in docs/expectations.md,
    or "" when the rule exists only here."""
    return {"id": check_id, "breach": name, "meaning": meaning, "same_as": same_as}


# The one list of breach names. Each check emits only names that are in this list; a name that is not
# here is a bug in the script (exit code 3). `--list-breaches` prints it, the tests read it, and the
# plans that write a group of checks add its entries here, in the order of CHECKS.
BREACHES = (
    # G1: referential health. A row names another row that is missing, or is not the right kind of row.
    breach_entry("G1", "project.goal_id", "A project has no Initiative, or its Initiative is not in the input.",
           "project.goal_id"),
    breach_entry("G1", "requirement.project_id",
                 "A requirement has no project, or its project is not in the input.",
                 "requirement.project_id"),
    breach_entry("G1", "plan.requirement_id",
                 "A plan has no requirement, or its parent is not a requirement in the input.",
                 "plan.requirement_id"),
    breach_entry("G1", "project_dependency.depends_on",
           "A project in the `depends_on` of its Guild record is not in the input.",
           "project_dependency.depends_on"),
    breach_entry("G1", "plan_dependency.depends_on",
           "A plan is blocked by, or blocks, a row that is missing or is not a plan.",
           "plan_dependency.depends_on"),
    breach_entry("G1", "issue.project_id", "A guild issue has no project, or its project is not in the input.",
           "issue.project_id"),
    breach_entry("G1", "issue.requirement_id", "A guild issue names a requirement that is not in the input.",
           "issue.requirement_id"),
    breach_entry("G1", "issue.plan_id", "A guild issue names a plan that is not in the input.", "issue.plan_id"),
    breach_entry("G1", "issue.fix_plan_id", "A guild issue names a fix plan that is not in the input.",
           "issue.fix_plan_id"),
    breach_entry("G1", "doc.project_id", "A Document names a project that is not in the input.", "doc.project_id"),
    breach_entry("G1", "duplicate-id",
                 "Two or more rows of one input list have the same id: each row after the first is hidden "
                 "from every lookup."),
    # G2: vocabulary. A word or a record that is not in its set. One line for each fault.
    breach_entry("G2", "goal.status",
                 "A goal has a status, or a status and marker pair, that the tables do not list.",
                 "goal.status"),
    breach_entry("G2", "project.status",
           "A project has a status, or a status and label pair, that the tables do not list.",
           "project.status"),
    breach_entry("G2", "project.shape", "The shape in the Guild record is not single, parallel or workflow.",
           "project.shape"),
    breach_entry("G2", "requirement.status", "A requirement has a status that the table does not list.",
           "requirement.status"),
    breach_entry("G2", "plan.status", "A plan has a status that the table does not list.", "plan.status"),
    breach_entry("G2", "plan.kind", "A plan has no kind label, or both kind labels.", "plan.kind"),
    breach_entry("G2", "issue.status", "A guild issue has a status that the table does not list.", "issue.status"),
    breach_entry("G2", "issue.source", "A guild issue has no source label, or more than one.", "issue.source"),
    breach_entry("G2", "issue.severity",
           "A guild issue has several severity labels, or a label that the Linear priority contradicts.",
           "issue.severity"),
    breach_entry("G2", "doc.kind", "A Document title names a kind that is not one of the six kinds.", "doc.kind"),
    breach_entry("G2", "doc.status", "A Document has a status that is not draft, current, superseded or rejected.",
           "doc.status"),
    breach_entry("G2", "priority",
                 "A priority outside 1 to 5, or a Linear priority of 0 on a guild row.", "priority"),
    breach_entry("G2", "review_rounds", "The review_rounds of a Guild record is not a whole number."),
    breach_entry("G2", "record-unreadable", "A Guild record or a goal record is there but cannot be read."),
    breach_entry("G2", "comment-grammar",
           "A comment has a known guild kind but an agent or a time that cannot be read."),
    # G3: identifier format.
    breach_entry("G3", "identifier",
           "The Linear identifier of a requirement, a plan or a guild issue is not the team key, a dash and "
           "digits. "
           "Projects, Initiatives and Documents have no team identifier and are left out."),
    # G4: approval and review stamps of the Guild record. A cancelled project may have no approval.
    breach_entry("G4", "approved-without-who-or-when",
                 "A project that is not draft, proposed or cancelled has no approved_by or no approved_at.",
                 "approved-without-who-or-when"),
    breach_entry("G4", "approval-half-written", "Exactly one of approved_by and approved_at is set.",
                 "approval-half-written"),
    breach_entry("G4", "approver-unknown", "approved_by is not user or orchestrator.", "approver-unknown"),
    breach_entry("G4", "review-half-written", "reviewed_at is set but reviewed_by is empty.",
                 "review-half-written"),
    breach_entry("G4", "reviewed-before-done",
                 "reviewed_at is set while the project is not done, not waiting for its owner and not sent back.",
                 "reviewed-before-done"),
    breach_entry("G4", "reviewed-without-a-round", "reviewed_at is set and review_rounds is 0.",
                 "reviewed-without-a-round"),
    breach_entry("G4", "more-than-two-rounds", "review_rounds is more than 2.", "more-than-two-rounds"),
    breach_entry("G4", "documented-before-reviewed", "documented_at is set but reviewed_at is empty.",
                 "documented-before-reviewed"),
    breach_entry("G4", "bad-timestamp",
                 "A stamp of the Guild record is not YYYY-MM-DDTHH:MM:SSZ, a row or comment time cannot be "
                 "read, or a guild comment has no created_at.",
                 "bad-timestamp"),
    # G5: the status roll-up agrees, and cancelled work. A roll-up that waits to be applied shows here.
    breach_entry("G5", "requirement-done-plan-not-done",
                 "A done requirement has a plan that is not done or cancelled.",
                 "requirement-done-plan-not-done"),
    breach_entry("G5", "requirement-done-no-plans", "A done requirement has no done plan.",
                 "requirement-done-no-plans"),
    breach_entry("G5", "requirement-open-plan-running", "An open requirement has a plan in progress.",
                 "requirement-open-plan-running"),
    breach_entry("G5", "requirement-not-closed",
                 "A requirement is still open or in progress though its plans are finished.",
                 "requirement-not-closed"),
    breach_entry("G5", "project-done-requirement-not-done",
                 "A done project has a requirement that is not done or cancelled.",
                 "project-done-requirement-not-done"),
    breach_entry("G5", "project-done-no-requirements", "A done project has no done requirement.",
                 "project-done-no-requirements"),
    breach_entry("G5", "project-not-closed",
                 "An approved or running project is not closed though its requirements are finished.",
                 "project-not-closed"),
    breach_entry("G5", "goal-open-project-started", "An open goal has a project that is running or done.",
                 "goal-open-project-started"),
    breach_entry("G5", "goal-done-project-not-done", "A done goal has a project that is not done or cancelled.",
                 "goal-done-project-not-done"),
    breach_entry("G5", "cancelled-parent-live-child",
                 "A cancelled goal, project or requirement has a child that is not done or cancelled.",
                 "cancelled-parent-live-child"),
    breach_entry("G5", "issue-open-on-cancelled-work",
                 "An open or in-progress guild issue whose own plan, requirement or project is cancelled.",
                 "issue-open-on-cancelled-work"),
    breach_entry("G5", "for-human-review-unsound",
                 "A project in the Project status In Review (it waits for its owner) lacks a review or "
                 "documentation stamp, has a done or cancelled goal, or has live work under it.",
                 "for-human-review-unsound"),
    # G6: no plan out of turn.
    breach_entry("G6", "plan-out-of-turn",
                 "A plan is past open in a draft project, or running in a proposed project.",
                 "plan-out-of-turn"),
    breach_entry("G6", "plan-moved-in-unapproved-project",
                 "A plan is past open in a project whose record has no approved_at.",
                 "plan-moved-in-unapproved-project"),
    # G7: reviewer independence.
    breach_entry("G7", "reviewer-built-a-plan", "The reviewer of a project is the builder of one of its plans.",
                 "reviewer-built-a-plan"),
    breach_entry("G7", "reviewer-is-not-a-reviewer", "reviewed_by does not contain the word reviewer.",
                 "reviewer-is-not-a-reviewer"),
    breach_entry("G7", "builder-named-reviewer", "The builder of a plan has the word reviewer in its name.",
                 "builder-named-reviewer"),
    # G8: issue consistency.
    breach_entry("G8", "issue-outside-project",
                 "The requirement or the plan of a guild issue is not under the project of the issue.",
                 "issue-outside-project"),
    breach_entry("G8", "fix-plan-outside-project", "The fix plan of a guild issue is in another project.",
                 "fix-plan-outside-project"),
    breach_entry("G8", "fix-plan-not-a-fix", "The plan that fixes a guild issue is not of kind fix.",
                 "fix-plan-not-a-fix"),
    breach_entry("G8", "fix-plan-without-issue", "A plan of kind fix is the fix plan of no guild issue.",
                 "fix-plan-without-issue"),
    breach_entry("G8", "issue-open-fix-done", "An open or in-progress guild issue whose fix plan is done.",
                 "issue-open-fix-done"),
    breach_entry("G8", "issue-done-fix-not-done", "A done guild issue whose fix plan is not done.",
                 "issue-done-fix-not-done"),
    # G9: events are written. On Linear only the form that rows can show is checked: the cancel reason.
    breach_entry("G9", "cancelled-no-reason",
                 "A cancelled goal, project, requirement or plan has no cancel reason comment, or a blank one.",
                 "cancelled-no-event"),
    # G10: library integrity.
    breach_entry("G10", "doc-before-review",
                 "A Document is attached to a project that has no reviewed_at (a cancelled project is exempt).",
                 "doc-before-review"),
    breach_entry("G10", "doc-without-tag", "A live Document has no keyword in its title prefix.",
                 "doc-without-tag"),
    breach_entry("G10", "doc-empty-body", "A Document has no text.", "doc-empty-body"),
    breach_entry("G10", "superseded-doc-still-live",
                 "A current Document supersedes this one, and it is not marked superseded. Two Documents "
                 "that supersede each other give a line on both.",
                 "superseded-doc-still-live"),
    breach_entry("G10", "superseded-without-edge",
                 "A Document is marked superseded and no Document says it supersedes it.",
                 "superseded-without-edge"),
    breach_entry("G10", "doc-prefix-unreadable",
                 "The title of a Document does not follow the title grammar (kind, keywords, title)."),
    # C1.a: everything past draft is fully written. Cancelled work is not held to it.
    breach_entry("C1.a", "project-without-requirement",
                 "A project that is not draft or cancelled has no live requirement. A cancelled requirement "
                 "does not count: stricter than the SQL, which counts any requirement.",
                 "project-without-requirement"),
    breach_entry("C1.a", "requirement-without-plan",
                 "A live requirement of a project past draft has no live plan. A cancelled plan does not "
                 "count: stricter than the SQL, which counts any plan.", "requirement-without-plan"),
    breach_entry("C1.a", "plan-without-capability",
                 "A live plan of a project past draft has no capability label.", "plan-without-capability"),
    breach_entry("C1.a", "requirement-without-body",
                 "A live requirement of a project past draft has an empty body.", "requirement-without-body"),
    breach_entry("C1.a", "plan-without-body",
                 "A live plan of a project past draft has an empty body.", "plan-without-body"),
    # C1.b: dependencies stay inside their level.
    breach_entry("C1.b", "plan-dependency-crosses-project", "A plan is blocked by a plan of another project.",
                 "plan-dependency-crosses-project"),
    breach_entry("C1.b", "plan-dependency-cycle",
                 "Live plans block each other in a loop of any length. One line for each loop; when loops "
                 "share plans, the line names all of them.",
                 "plan-dependency-two-cycle"),
    breach_entry("C1.b", "project-dependency-cycle",
                 "Live projects depend on each other in a loop of any length (the depends_on of the Guild "
                 "record). One line for each loop.",
                 "project-dependency-two-cycle"),
    # C3.a: a plan carries its builder.
    breach_entry("C3.a", "plan-moved-no-builder", "A plan is past open (not cancelled) and has no claim comment.",
                 "plan-moved-no-builder"),
    breach_entry("C3.a", "plan-open-with-claim",
                 "An open plan whose newest claim is newer than its newest release or move back to open.",
                 "plan-open-with-claim"),
    breach_entry("C3.a", "plan-done-no-log", "A done plan has no log comment at all.", "plan-done-no-log"),
)

# What a read of Linear rows can never prove. A passing run is not proof of any of these. Each entry is
# {id, reason}; the id is the invariant id of docs/expectations.md when there is one.
NOT_CHECKED = (
    {"id": "who-moved-a-status",
     "reason": "Linear rows do not say who moved a status, so a move by the wrong agent cannot be seen."},
    {"id": "owner-decision",
     "reason": "Whether the owner really decided: a Guild record names the approver, but anyone can write it."},
    {"id": "move-order",
     "reason": "The order of moves in time: the rows hold the latest status, not the history of moves."},
    {"id": "G9",
     "reason": "Events are written with known words: Linear keeps no event table, so only the cancel reason "
               "is read."},
    {"id": "G11", "reason": "Nothing was deleted: a deleted row leaves no gap in Linear that a read can see."},
    {"id": "G5.progress-counts-cancelled",
     "reason": "Local only: it compares a SQL progress view with the tables, and there are no SQL views here."},
    {"id": "G5.cancelled-work-listed",
     "reason": "Local only: it reads the SQL views of ready and blocked plans, and there are no SQL views here."},
    {"id": "C2.a", "reason": "One approval then fixes need none: needs the history of approvals and stops."},
    {"id": "C3.b", "reason": "The shape matches the staffing: needs who built each plan over time."},
    {"id": "C3.c",
     "reason": "One project at a time and no shared files: needs a view of what ran at the same moment."},
    {"id": "C3.d",
     "reason": "A failure is an issue and the plan stays stuck: needs the order of the failure and the move."},
    {"id": "C4", "reason": "A wrong requirement sends the project back: needs the history of the stop."},
    {"id": "C5.a", "reason": "A fresh reviewer and one issue per finding: needs who reviewed and when."},
    {"id": "C5.b", "reason": "One fix round then the user: needs the history of reopenings."},
    {"id": "C6", "reason": "Document then goals: needs the events of the documentation step."},
    {"id": "S", "reason": "The shift checks need the shift events, the git tree and the branch."},
    {"id": "B1", "reason": "The brief writes nothing: needs a before and after comparison of the board."},
    {"id": "B2",
     "reason": "Every view still resolves: there are no SQL views here, the lists of this script stand in "
               "for them."},
    {"id": "D1", "reason": "The dashboard page exists and is whole: it is a file, and the script reads none."},
    {"id": "D2",
     "reason": "The dashboard page carries no raw SQL error: it is a file, and the script reads none."},
)

USAGE = "usage: linear_board.py [--list-breaches] < rows.json"

# A time as the guild writes it, and a row time as Linear gives it (with optional fractional seconds).
STAMP_FORM = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
TIME_FORM = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,9}))?Z$")


class Refusal(Exception):
    """The input cannot be read at all: exit 1, one line on standard error."""


def parse_time(text):
    """Return the UTC datetime of a time text, or None when it cannot be read."""
    if not isinstance(text, str):
        return None
    match = TIME_FORM.match(text)
    if not match:
        return None
    year, month, day, hour, minute, second = (int(match.group(i)) for i in range(1, 7))
    micro = int((match.group(7) or "0").ljust(6, "0")[:6])
    try:
        return datetime(year, month, day, hour, minute, second, micro, tzinfo=timezone.utc)
    except ValueError:
        return None


def format_time(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------------------------
# The one parser of comments and Document titles. The grammar is owned by references/linear.md
# section 1.6 (comments) and section 1.7 (Document titles). Nothing else in this script reads
# either one. When the grammar changes, change the two tables below and the sample fixture of
# linear.md 1.7 (evals/linear/fixtures/grammar-sample.json), and nothing else.
# ---------------------------------------------------------------------------------------------
GUILD_PREFIX = "guild:"
# The kinds of linear.md 1.6, in the order of its table. No kind that the page does not list.
COMMENT_KINDS = ("claim", "release", "log", "finish", "move", "approved", "cancelled", "reopened",
                 "stopped", "failed", "reviewed", "documented", "closed", "fact:last-checkin",
                 "fact:shift-start", "fact:shift-end")
# The expression of linear.md 1.6, applied to the first line only.
COMMENT_LINE = re.compile(
    "^" + re.escape(GUILD_PREFIX) + "(" + "|".join(re.escape(kind) for kind in COMMENT_KINDS) + ")"
    + r" ([a-z0-9-]+) (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)(?: (.*))?$")
# The six library kinds and the expression of linear.md 1.7.
DOC_KINDS = ("business", "technical", "decision", "research", "runbook", "reference")
TITLE_PATTERN = re.compile(
    r"^\[(" + "|".join(DOC_KINDS) + r")\]\[([a-z0-9-]+(?:, [a-z0-9-]+)*)\] (\S.*)$")
# The supersede mark of linear.md 1.7, read with the multi-line flag, and a link to a Document.
SUPERSEDE_MARK = re.compile(r"^(Supersedes|Superseded by): (https://\S+)$", re.MULTILINE)
LINK_FORM = re.compile(r"https://[^\s<>()\[\]\"']+")

OLDEST = datetime.min.replace(tzinfo=timezone.utc)

Parsed = namedtuple("Parsed", "id created_at kind agent time text")
CommentFault = namedtuple("CommentFault", "id line")


def first_line(body):
    """The first line of a comment body, without trailing spacing."""
    if not isinstance(body, str):
        return ""
    return body.split("\n", 1)[0].rstrip()


def parse_comment(comment):
    """Read one comment: a Parsed, None (not a guild comment, or a kind the page does not list), or a
    CommentFault (a known kind with an agent or a time that cannot be read)."""
    if not isinstance(comment, dict):
        return None
    line = first_line(comment.get("body"))
    tokens = line.split(None, 1)
    if not tokens or not tokens[0].startswith(GUILD_PREFIX):
        return None
    if tokens[0][len(GUILD_PREFIX):] not in COMMENT_KINDS:
        return None
    identifier = comment.get("id")
    identifier = identifier if isinstance(identifier, str) else ""
    match = COMMENT_LINE.match(line)
    if not match or parse_time(match.group(3)) is None:
        return CommentFault(identifier, line[:40])
    created = comment.get("created_at")
    return Parsed(identifier, created if isinstance(created, str) else None, match.group(1),
                  match.group(2), match.group(3), (match.group(4) or "").strip())


def order_key(parsed):
    """Newest last: the Linear created time, then the comment id as text. A time that cannot be read
    counts as the oldest."""
    return (parse_time(parsed.created_at) or OLDEST, parsed.id)


def of_kind(comments, kind):
    """The parsed comments of one kind, oldest first."""
    return sorted((item for item in comments if item.kind == kind), key=order_key)


def newest(comments, kind):
    """The newest parsed comment of one kind, or None."""
    items = of_kind(comments, kind)
    return items[-1] if items else None


def live_claim(comments):
    """The earliest live `claim` comment, or None: the tie rule of linear.md 4.9 (check (e)). A claim is ended
    by a newer `release` comment of the same agent or of `orchestrator`, or by a newer `move` comment that
    goes back to `open` (it ends every claim before it). Newer is `order_key`, never the time in the line.
    The agent of the claim that is returned is the builder of the plan."""
    ends = [(order_key(item), item.agent) for item in of_kind(comments, "release")]
    for item in of_kind(comments, "move"):
        moved = move_ends(item)
        if moved is not None and moved[1] == "open":
            ends.append((order_key(item), None))
    for claim in of_kind(comments, "claim"):
        key = order_key(claim)
        if not any(later > key and agent in (None, "orchestrator", claim.agent) for later, agent in ends):
            return claim
    return None


def parse_title(title):
    """Read a Document title: kind, keywords, the title without its prefix, and `ok`. A title that does
    not parse reads as kind `reference` with no keywords. `kind_word` is the word in the first brackets
    when a title has the shape of the prefix, so a kind outside the six can be named."""
    text = title if isinstance(title, str) else ""
    match = TITLE_PATTERN.match(text)
    if match:
        return {"kind": match.group(1), "keywords": match.group(2).split(", "),
                "title": match.group(3), "ok": True, "kind_word": match.group(1)}
    kind_word = None
    if text.startswith("["):
        end = text.find("]")
        if end > 1 and text[end + 1:end + 2] == "[":
            kind_word = text[1:end]
    return {"kind": "reference", "keywords": [], "title": text, "ok": False, "kind_word": kind_word}


def supersede_marks(content):
    """The supersede marks of a Document text: a list of (`Supersedes` or `Superseded by`, address)."""
    if not isinstance(content, str):
        return []
    content = content.replace("\r\n", "\n")  # the same normal form as `parse_record`: only CRLF
    return [(found.group(1), found.group(2)) for found in SUPERSEDE_MARK.finditer(content)]


def supersedes(document, by_url):
    """The ids of the Documents that this Document says it supersedes. `by_url` maps an address to an id."""
    return [by_url[address] for kind, address in supersede_marks(document.get("body"))
            if kind == "Supersedes" and address in by_url]


def doc_links(document, by_url):
    """The ids of the other Documents that the text of this Document links to, each once."""
    found = []
    text = document.get("body")
    for address in LINK_FORM.findall(text if isinstance(text, str) else ""):
        other = by_url.get(address.rstrip(".,;:!?"))
        if other and other != document.get("id") and other not in found:
            found.append(other)
    return found


def read_comments(row_id, raw, faults):
    """Parse the comments of one row, in the order given. A fault goes to `faults` as a tuple
    (invariant id, breach, row, detail); a comment that is not a guild comment is dropped."""
    parsed = []
    for comment in raw if isinstance(raw, list) else []:
        if not isinstance(comment, dict):
            continue
        created = comment.get("created_at")
        result = parse_comment(comment)
        if created is not None and parse_time(created) is None:
            faults.append(("G4", "bad-timestamp", row_id, "comment created_at %s" % shown(created)))
        elif created is None and result is not None:
            faults.append(("G4", "bad-timestamp", row_id, "comment created_at missing"))
        if isinstance(result, CommentFault):
            faults.append(("G2", "comment-grammar", row_id, result.line))
        elif result is not None:
            parsed.append(result)
    return parsed


def shown(value):
    """A value as one short line for a message."""
    text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else repr(value)
    return text.replace("\n", " ").replace("\r", " ")[:60]


def load_input(text):
    """Read and check the input document; return the data object. Raise Refusal when it cannot be read."""
    text = text.lstrip("﻿").strip()
    if not text:
        raise Refusal("the input is empty")
    try:
        data = json.loads(text)
    except RecursionError:
        raise Refusal("the input is not JSON: it is nested too deeply")
    except ValueError as error:
        raise Refusal("the input is not JSON: %s" % str(error).replace("\n", " "))
    if not isinstance(data, dict):
        raise Refusal("the input is JSON but not an object")
    if "schema" not in data:
        raise Refusal("the required key `schema` is missing")
    schema = data["schema"]
    if type(schema) is not int or schema != SCHEMA_VERSION:
        raise Refusal("unknown `schema` value %s: this script reads schema %d" % (shown(schema), SCHEMA_VERSION))
    for key in REQUIRED_KEYS:
        if key not in data:
            raise Refusal("the required key `%s` is missing" % key)
    if not isinstance(data["team"], str) or not data["team"].strip():
        raise Refusal("`team` must be a non-empty team key, got %s" % shown(data["team"]))
    if data.get("now") is not None:
        now = data["now"]
        if not isinstance(now, str) or not STAMP_FORM.match(now) or parse_time(now) is None:
            raise Refusal("`now` is not a time of the form YYYY-MM-DDTHH:MM:SSZ: %s" % shown(now))
    if data.get("last_checkin") is not None and parse_time(data["last_checkin"]) is None:
        raise Refusal("`last_checkin` is not a time of the form YYYY-MM-DDTHH:MM:SSZ: %s"
                      % shown(data["last_checkin"]))
    if data.get("names") is not None and not isinstance(data["names"], dict):
        raise Refusal("`names` must be an object")
    for key in ROW_LISTS:
        rows = data[key]
        if not isinstance(rows, list):
            raise Refusal("`%s` must be a list" % key)
        for position, row in enumerate(rows):
            if not isinstance(row, dict):
                raise Refusal("%s[%d]: the row is not an object" % (key, position))
            identifier = row.get("id")
            if not isinstance(identifier, str) or not identifier.strip():
                raise Refusal("%s[%d]: the row has no identifier (`id`)" % (key, position))
    return data


def run_time(data):
    """The time of the run as a datetime and as text."""
    if data.get("now") is not None:
        return parse_time(data["now"]), data["now"]
    moment = datetime.now(timezone.utc).replace(microsecond=0)
    return moment, format_time(moment)


# ---------------------------------------------------------------------------------------------
# Reading Linear words as guild words (linear.md 0.5, 1.2, 1.3 and 1.5). Every list, move and breach
# below works on the guild words that read_board returns, never on a raw Linear name.
# ---------------------------------------------------------------------------------------------
# The keys of the `linear:` block of linear.md 0.1 and their defaults (`team` is the top-level `team`).
DEFAULT_NAMES = {
    "status_todo": "Todo", "status_in_progress": "In Progress", "status_done": "Done",
    "status_canceled": "Canceled", "status_project_in_review": "In Review",
    "label_review_finding": "review-finding", "label_capability_prefix": "capability-",
    "label_kind_build": "kind-build", "label_kind_fix": "kind-fix",
    "label_source_review": "source-review", "label_source_execution": "source-execution",
    "label_source_requirement": "source-requirement", "label_source_discovered": "source-discovered",
    "label_source_user": "source-user",
    "label_severity_critical": "severity-critical", "label_severity_major": "severity-major",
    "label_severity_minor": "severity-minor", "label_severity_nit": "severity-nit",
    "label_project_proposed": "proposed",
    "label_goal_standing": "goal-standing", "label_goal_cancelled": "goal-cancelled",
    "sandbox_initiative": "guild-linear-sandbox", "sandbox_project": "guild-linear-sandbox",
}
STATUS_KEYS = ("status_todo", "status_in_progress", "status_done", "status_canceled")

# The reverse tables of linear.md 0.5: a Linear status (the default word, after the configured name
# has been mapped back) and the marker that changes the reading, to the guild word. A marker is the
# config key of the label. The Project status of human review is written as its config key
# (`status_project_in_review`), like the other renamable statuses. A pair that is not in a table reads as
# `unknown:<name>`.
PROJECT_STATUS = {
    ("Backlog", None): "draft",
    ("Backlog", "label_project_proposed"): "proposed",
    ("Planned", None): "approved",
    ("In Progress", None): "in-progress",
    ("status_project_in_review", None): "for-human-review",
    ("Completed", None): "done",
    ("Canceled", None): "cancelled",
}
WORK_STATUS = {"Todo": "open", "In Progress": "in-progress", "Done": "done", "Canceled": "cancelled"}
ISSUE_STATUS = {"Todo": "open", "Backlog": "open", "In Progress": "in-progress", "Done": "done",
                "Canceled": "wontfix"}
GOAL_STATUS = {
    ("Planned", None): "open",
    ("Active", None): "in-progress",
    ("Completed", None): "done",
    ("Planned", "label_goal_cancelled"): "cancelled",
    ("Active", "label_goal_cancelled"): "cancelled",
    ("Completed", "label_goal_cancelled"): "cancelled",
}

# The priority of linear.md 0.5: Linear 1 to 4 are the guild 1 to 4; the guild 5 shares Linear 4 and is
# held by the exact value of the record or by the marker line `guild-priority: 5`.
PRIORITY_FROM_LINEAR = {1: 1, 2: 2, 3: 3, 4: 4}
NO_PRIORITY = 3
SEVERITY_FROM_LINEAR = {1: "critical", 2: "major", 3: "minor", 4: "nit"}
SEVERITY_LABELS = {"label_severity_critical": "critical", "label_severity_major": "major",
                   "label_severity_minor": "minor", "label_severity_nit": "nit"}
SOURCE_LABELS = {"label_source_review": "review", "label_source_execution": "execution",
                 "label_source_requirement": "requirement", "label_source_discovered": "discovered",
                 "label_source_user": "user"}
SHAPES = ("single", "parallel", "workflow")

# The Guild record of linear.md 1.5 and the goal record of 1.2: the fence expression and the line
# expression of the page, and the fields in the order of the page.
RECORD_FIELDS = ("approved_by", "approved_at", "shape", "reviewed_by", "reviewed_at", "review_rounds",
                 "documented_at", "pull_request_url", "depends_on", "priority")
GOAL_RECORD_FIELDS = ("markers", "priority")
RECORD_LINE = re.compile(r"^([a-z_]+):[ ]?(.*)$")
GUILD_PRIORITY_LINE = re.compile(r"^guild-priority:[ ]?(\S*)[ \t]*$")


def record_fence(info):
    """The expression that finds a record block of one info string: the last thing of the description."""
    return re.compile(r"^```" + re.escape(info) + r"\n(.*?)\n```\s*\Z", re.MULTILINE | re.DOTALL)


def parse_record(description, info="guild-record", fields=RECORD_FIELDS):
    """Read the record block at the end of a description. Returns {found, ok, values, error}. No block:
    found False and ok True. A block that is twice, not last, or has a line that does not match, an
    unknown field or a field out of order: ok False, no values."""
    text = description.replace("\r\n", "\n") if isinstance(description, str) else ""
    opens = [found for found in re.finditer(r"^```" + re.escape(info) + r"[ \t]*$", text, re.MULTILINE)]
    if not opens:
        return {"found": False, "ok": True, "values": {}, "error": ""}

    def unreadable(why):
        return {"found": True, "ok": False, "values": {}, "error": why}

    if len(opens) > 1:
        return unreadable("the record is there %d times" % len(opens))
    fence = record_fence(info).search(text)
    if fence is None or fence.start() != opens[0].start():
        return unreadable("the record is not the last block of the description")
    values = {}
    last = -1
    for line in fence.group(1).split("\n"):
        if line.startswith("#"):
            continue
        match = RECORD_LINE.match(line)
        if not match:
            return unreadable("a line does not match key: value: %s" % shown(line[:30]))
        key = match.group(1)
        if key not in fields:
            return unreadable("unknown field %s" % key)
        if fields.index(key) <= last:
            return unreadable("field %s is out of order or twice" % key)
        last = fields.index(key)
        values[key] = match.group(2).strip()
    return {"found": True, "ok": True, "values": values, "error": ""}


def split_priority_marker(description):
    """Return (the description without a last line `guild-priority: N`, N as text or None)."""
    text = description if isinstance(description, str) else ""
    lines = text.rstrip().split("\n")
    match = GUILD_PRIORITY_LINE.match(lines[-1]) if lines else None
    if match:
        return "\n".join(lines[:-1]), match.group(1)
    return text, None


def label_names(row):
    out = []
    raw = row.get("labels")
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict) and isinstance(item.get("name"), str):
            out.append(item["name"])
    return out


def text_of(value, default=""):
    return value if isinstance(value, str) else default


def optional_text(value):
    return value if isinstance(value, str) and value.strip() else None


def sort_key(row):
    """Priority, then created time (a time that cannot be read sorts last), then the identifier."""
    moment = parse_time(row.get("created_at"))
    return (row.get("priority") if isinstance(row.get("priority"), int) else NO_PRIORITY,
            (0, moment) if moment else (1, OLDEST), row["id"])


class Board:
    """The rows of the input in guild words, with every lookup built once."""


def resolve_priority(row_id, exact, linear, faults, marker=None):
    """The guild priority: the exact value (record or marker), else the Linear value mapped back, else 3.
    A value that cannot be read is a fault (G2 priority) and the Linear value is used."""
    if exact is not None:
        if exact in (1, 2, 3, 4, 5):
            return exact
        faults.append(("G2", "priority", row_id, "record priority %s" % shown(exact)))
    if marker is not None:
        if marker == "5" and linear == 4:
            return 5
        faults.append(("G2", "priority", row_id,
                       "guild-priority marker %s with Linear priority %s" % (shown(marker), shown(linear))))
    if linear is None:
        return NO_PRIORITY
    if isinstance(linear, bool) or not isinstance(linear, int) or linear < 0 or linear > 4:
        faults.append(("G2", "priority", row_id, "Linear priority %s" % shown(linear)))
        return NO_PRIORITY
    if linear == 0:
        faults.append(("G2", "priority", row_id, "Linear priority 0 (None) on a guild row"))
        return NO_PRIORITY
    return PRIORITY_FROM_LINEAR[linear]


def whole_number(text):
    return text.isdigit() and text.isascii()


def check_times(row_id, row, fields, faults):
    for field in fields:
        value = row.get(field)
        if value is not None and parse_time(value) is None:
            faults.append(("G4", "bad-timestamp", row_id, "%s %s" % (field, shown(value))))


def cancel_reason_of(comments):
    """The text of the newest cancel-reason comment; a blank text reads as none."""
    latest = newest(comments, "cancelled")
    return latest.text if latest is not None and latest.text.strip() else None


def read_goal(row, names, faults):
    row_id = row["id"]
    comments = read_comments(row_id, row.get("comments"), faults)
    check_times(row_id, row, ("created_at", "updated_at"), faults)
    record = parse_record(row.get("description"), "guild-goal-record", GOAL_RECORD_FIELDS)
    if not record["ok"]:
        faults.append(("G2", "record-unreadable", row_id, record["error"]))
    values = record["values"]
    markers = [word.strip() for word in values.get("markers", "").split(",") if word.strip()]
    standing = names["label_goal_standing"] in markers
    cancelled = names["label_goal_cancelled"] in markers
    linear_status = row.get("status") if isinstance(row.get("status"), str) else ""
    if standing and cancelled:
        status = "unknown:" + names["label_goal_standing"] + "+" + names["label_goal_cancelled"]
    else:
        marker = "label_goal_cancelled" if cancelled else None
        status = GOAL_STATUS.get((linear_status, marker))
        if status is None:
            status = "unknown:" + linear_status + ("+" + names[marker] if marker else "")
    if status.startswith("unknown:"):
        faults.append(("G2", "goal.status", row_id, status))
    exact = None
    if values.get("priority"):
        exact = int(values["priority"]) if whole_number(values["priority"]) else values["priority"]
    priority = resolve_priority(row_id, exact, row.get("priority"), faults)
    return {"id": row_id, "title": text_of(row.get("title"), row_id) or row_id, "status": status,
            "linear_status": linear_status, "priority": priority,
            "success_criteria": optional_text(row.get("success_criteria")), "auto_close": not standing,
            "link": optional_text(row.get("url")), "created_at": optional_text(row.get("created_at")),
            "updated_at": optional_text(row.get("updated_at")), "comments": comments,
            "cancel_reason": cancel_reason_of(comments), "record_ok": record["ok"]}


SEND_BACK_PREFIX = "Send back:"


def send_back_comments(raw):
    """The owner's Send back comments of a Project: the comments whose text starts with `Send back:`, as
    (created time, reason), oldest first. They are plain Linear comments, not guild comments, so the comment
    parser (`linear.md` 1.6) never reads them. A comment with no readable created time is left out: it
    cannot be said to come after a move."""
    found = []
    for comment in raw if isinstance(raw, list) else []:
        if not isinstance(comment, dict) or not isinstance(comment.get("body"), str):
            continue
        body = comment["body"].lstrip()
        moment = parse_time(comment.get("created_at")) if isinstance(comment.get("created_at"), str) else None
        if body.startswith(SEND_BACK_PREFIX) and moment is not None:
            identifier = comment.get("id") if isinstance(comment.get("id"), str) else ""
            found.append((moment, identifier, body[len(SEND_BACK_PREFIX):].strip()))
    found.sort(key=lambda item: (item[0], item[1]))
    return [(moment, reason) for moment, _identifier, reason in found]


def read_project(row, names, faults):
    row_id = row["id"]
    comments = read_comments(row_id, row.get("comments"), faults)
    check_times(row_id, row, ("created_at", "updated_at", "completed_at"), faults)
    labels = label_names(row)
    linear_status = row.get("status") if isinstance(row.get("status"), str) else ""
    proposed = names["label_project_proposed"] in labels
    # the Project status of human review is read through its config name, the others by their own words;
    # no label marks human review (a label of that old name is just an unknown label and is ignored)
    in_review = linear_status == names["status_project_in_review"]
    table_status = "status_project_in_review" if in_review else linear_status
    marker = "label_project_proposed" if proposed else None
    # a Linear status that is spelled like the config key itself is not the status of human review
    status = None if linear_status == "status_project_in_review" and not in_review \
        else PROJECT_STATUS.get((table_status, marker))
    if status is None:
        status = "unknown:" + linear_status + ("+" + names[marker] if marker else "")
    if status.startswith("unknown:"):
        faults.append(("G2", "project.status", row_id, status))
    record = parse_record(row.get("description"))
    if not record["ok"]:
        faults.append(("G2", "record-unreadable", row_id, record["error"]))
    values = record["values"]

    def stamp(key):
        return values.get(key) or None

    rounds = 0
    if values.get("review_rounds"):
        if whole_number(values["review_rounds"]):
            rounds = int(values["review_rounds"])
        else:
            rounds = None
            faults.append(("G2", "review_rounds", row_id, shown(values["review_rounds"])))
    shape = stamp("shape")
    if shape is not None and shape not in SHAPES:
        faults.append(("G2", "project.shape", row_id, shape))
    exact = None
    if values.get("priority"):
        exact = int(values["priority"]) if whole_number(values["priority"]) else values["priority"]
    depends = [word.strip() for word in values.get("depends_on", "").split(",") if word.strip()]
    initiative = optional_text(row.get("initiative"))
    return {"id": row_id, "goal_id": initiative, "title": text_of(row.get("title")), "status": status,
            "linear_status": linear_status, "labels": labels,
            "priority": resolve_priority(row_id, exact, row.get("priority"), faults),
            "shape": shape, "approved_by": stamp("approved_by"), "approved_at": stamp("approved_at"),
            "reviewed_by": stamp("reviewed_by"), "reviewed_at": stamp("reviewed_at"),
            "review_rounds": rounds, "documented_at": stamp("documented_at"),
            "pull_request_url": stamp("pull_request_url"), "depends_on": depends,
            "record_ok": record["ok"], "link": optional_text(row.get("url")),
            "created_at": optional_text(row.get("created_at")),
            "updated_at": optional_text(row.get("updated_at")),
            "completed_at": optional_text(row.get("completed_at")), "comments": comments,
            "send_backs": send_back_comments(row.get("comments")),
            "cancel_reason": cancel_reason_of(comments)}


def work_status(row, level, names, status_map, faults):
    linear_status = row.get("status") if isinstance(row.get("status"), str) else ""
    status = WORK_STATUS.get(status_map.get(linear_status, linear_status))
    if status is None:
        status = "unknown:" + linear_status
        faults.append(("G2", level + ".status", row["id"], status))
    return linear_status, status


def read_requirement(row, names, status_map, faults):
    row_id = row["id"]
    comments = read_comments(row_id, row.get("comments"), faults)
    check_times(row_id, row, ("created_at", "updated_at"), faults)
    body, marker = split_priority_marker(row.get("description"))
    linear_status, status = work_status(row, "requirement", names, status_map, faults)
    return {"id": row_id, "project_id": optional_text(row.get("project")), "title": text_of(row.get("title")),
            "status": status, "linear_status": linear_status,
            "priority": resolve_priority(row_id, None, row.get("priority"), faults, marker),
            "body": body, "link": optional_text(row.get("url")),
            "created_at": optional_text(row.get("created_at")),
            "updated_at": optional_text(row.get("updated_at")), "comments": comments,
            "cancel_reason": cancel_reason_of(comments)}


def read_plan(row, names, status_map, faults):
    row_id = row["id"]
    comments = read_comments(row_id, row.get("comments"), faults)
    check_times(row_id, row, ("created_at", "updated_at"), faults)
    body, marker = split_priority_marker(row.get("description"))
    linear_status, status = work_status(row, "plan", names, status_map, faults)
    labels = label_names(row)
    prefix = names["label_capability_prefix"]
    capabilities = sorted({label[len(prefix):] for label in labels
                           if label.startswith(prefix) and len(label) > len(prefix)})
    builds = names["label_kind_build"] in labels
    fixes = names["label_kind_fix"] in labels
    if builds and fixes:
        faults.append(("G2", "plan.kind", row_id, "both kind labels"))
    elif not builds and not fixes:
        faults.append(("G2", "plan.kind", row_id, "no kind label"))
    claim = live_claim(comments) if status != "open" else None
    files = [item for item in row.get("files", []) if isinstance(item, str)] \
        if isinstance(row.get("files"), list) else []
    return {"id": row_id, "requirement_id": optional_text(row.get("parent")), "project_id": None,
            "goal_id": None, "title": text_of(row.get("title")), "status": status,
            "linear_status": linear_status, "kind": "fix" if fixes and not builds else "build",
            "priority": resolve_priority(row_id, None, row.get("priority"), faults, marker),
            "capabilities": capabilities, "needs": "+".join(capabilities) if capabilities else "-",
            "files": files, "depends_on": [], "claimed_by": claim.agent if claim else None,
            "started_at": claim.time if claim else None, "body": body,
            "link": optional_text(row.get("url")), "created_at": optional_text(row.get("created_at")),
            "updated_at": optional_text(row.get("updated_at")), "comments": comments,
            "cancel_reason": cancel_reason_of(comments), "relations": plan_relations(row)}


def plan_relations(row):
    """The (type, other identifier) pairs of a row that are dependencies: `blocks` and `blocked-by`."""
    pairs = []
    raw = row.get("relations")
    for relation in raw if isinstance(raw, list) else []:
        if isinstance(relation, dict) and relation.get("type") in ("blocks", "blocked-by") \
                and isinstance(relation.get("issue"), str) and relation["issue"].strip():
            pairs.append((relation["type"], relation["issue"].strip()))
    return pairs


def read_issue(row, names, status_map, faults):
    row_id = row["id"]
    comments = read_comments(row_id, row.get("comments"), faults)
    check_times(row_id, row, ("created_at", "updated_at"), faults)
    linear_status = row.get("status") if isinstance(row.get("status"), str) else ""
    status = ISSUE_STATUS.get(status_map.get(linear_status, linear_status))
    if status is None:
        status = "unknown:" + linear_status
        faults.append(("G2", "issue.status", row_id, status))
    labels = label_names(row)
    sources = [word for key, word in SOURCE_LABELS.items() if names[key] in labels]
    if len(sources) != 1:
        faults.append(("G2", "issue.source", row_id,
                       "no source label" if not sources else "several source labels"))
    labelled = [word for key, word in SEVERITY_LABELS.items() if names[key] in labels]
    linear = row.get("priority")
    by_priority = None
    if isinstance(linear, int) and not isinstance(linear, bool):
        by_priority = SEVERITY_FROM_LINEAR.get(linear)
    if len(labelled) > 1:
        faults.append(("G2", "issue.severity", row_id, "several severity labels"))
    if labelled and by_priority and labelled[0] != by_priority:
        faults.append(("G2", "issue.severity", row_id,
                       "label %s but Linear priority %s" % (labelled[0], shown(linear))))
    severity = labelled[0] if labelled else (by_priority or "major")
    line = row.get("line")
    if isinstance(line, str) and whole_number(line):
        line = int(line)
    elif isinstance(line, bool) or not isinstance(line, int):
        line = None
    return {"id": row_id, "project_id": optional_text(row.get("project")),
            "requirement_id": optional_text(row.get("requirement")), "plan_id": optional_text(row.get("plan")),
            "source": sources[0] if sources else None, "severity": severity, "status": status,
            "linear_status": linear_status, "found_by": optional_text(row.get("found_by")),
            "fix_plan_id": optional_text(row.get("fix_plan")), "file": optional_text(row.get("file")),
            "line": line, "title": text_of(row.get("title")), "body": text_of(row.get("description")),
            "link": optional_text(row.get("url")), "created_at": optional_text(row.get("created_at")),
            "updated_at": optional_text(row.get("updated_at")), "comments": comments,
            "labels": labels}


DOC_STATUSES = ("draft", "current", "rejected")


def read_doc(row, faults):
    row_id = row["id"]
    check_times(row_id, row, ("created_at", "updated_at"), faults)
    title = parse_title(row.get("title"))
    body = text_of(row.get("content"))
    marked = any(kind == "Superseded by" for kind, _address in supersede_marks(body))
    status = row.get("status")
    if status is None:
        status = "current"
    elif status not in DOC_STATUSES:
        faults.append(("G2", "doc.status", row_id, shown(status)))
        status = "current"
    if not title["ok"] and title["kind_word"] is not None and title["kind_word"] not in DOC_KINDS:
        faults.append(("G2", "doc.kind", row_id, title["kind_word"]))
    return {"id": row_id, "project_id": optional_text(row.get("project")), "kind": title["kind"],
            "keywords": title["keywords"], "title": title["title"], "title_raw": text_of(row.get("title")),
            "title_ok": title["ok"], "status": "superseded" if marked else status,
            "marked_superseded": marked, "author": optional_text(row.get("author")),
            "created_at": optional_text(row.get("created_at")),
            "updated_at": optional_text(row.get("updated_at")), "body": body,
            "link": optional_text(row.get("url")), "supersedes": [], "links": [], "link_count": 0}


def read_board(data, moment, generated_at):
    """Turn the input rows into guild rows, with every lookup built once. `board.faults` holds the
    faults found while reading, as (invariant id, breach, row, detail)."""
    board = Board()
    board.team = data["team"].strip()
    board.now = moment
    board.generated_at = generated_at
    board.last_checkin = data.get("last_checkin")
    board.names = dict(DEFAULT_NAMES)
    for key, value in (data.get("names") or {}).items():
        if key in DEFAULT_NAMES and isinstance(value, str) and value.strip():
            board.names[key] = value.strip()
    names = board.names
    status_map = {names[key]: DEFAULT_NAMES[key] for key in STATUS_KEYS}
    faults = board.faults = []

    board.goals = [read_goal(row, names, faults) for row in data["initiatives"]]
    board.projects = [read_project(row, names, faults) for row in data["projects"]]
    board.requirements, board.plans, board.issues = [], [], []
    for row in data["issues"]:
        if names["label_review_finding"] in label_names(row):
            board.issues.append(read_issue(row, names, status_map, faults))
        elif optional_text(row.get("parent")):
            board.plans.append(read_plan(row, names, status_map, faults))
        else:
            board.requirements.append(read_requirement(row, names, status_map, faults))
    board.docs = [read_doc(row, faults) for row in data["documents"]]

    board.duplicates = sorted(
        (key, identifier, count)
        for key in ROW_LISTS
        for identifier, count in Counter(row["id"] for row in data[key]).items() if count > 1)

    board.goal_by = {row["id"]: row for row in board.goals}
    board.project_by = {row["id"]: row for row in board.projects}
    board.requirement_by = {row["id"]: row for row in board.requirements}
    board.plan_by = {row["id"]: row for row in board.plans}
    board.issue_by = {row["id"]: row for row in board.issues}
    board.doc_by = {row["id"]: row for row in board.docs}
    # the children of each parent, in the order of the input
    board.projects_of, board.requirements_of = {}, {}
    board.plans_of, board.issues_of, board.docs_of = {}, {}, {}
    for row in board.projects:
        board.projects_of.setdefault(row["goal_id"], []).append(row)
    for row in board.requirements:
        board.requirements_of.setdefault(row["project_id"], []).append(row)
    for row in board.plans:
        board.plans_of.setdefault(row["requirement_id"], []).append(row)
        requirement = board.requirement_by.get(row["requirement_id"])
        if requirement is not None:
            row["project_id"] = requirement["project_id"]
            project = board.project_by.get(requirement["project_id"])
            if project is not None:
                row["goal_id"] = project["goal_id"]
    board.plans_in = {}
    for row in board.plans:
        board.plans_in.setdefault(row["project_id"], []).append(row)
    for row in board.issues:
        board.issues_of.setdefault(row["project_id"], []).append(row)
    for row in board.docs:
        board.docs_of.setdefault(row["project_id"], []).append(row)

    # plan dependencies: a relation seen from both sides counts once; a target that is not a plan, or
    # not in the input, is kept (the plan stays blocked by it) and is a dangling link for G1
    depends = {row["id"]: set() for row in board.plans}
    board.dangling = []
    for row in board.plans:
        for kind, other in row["relations"]:
            if kind == "blocked-by":
                depends[row["id"]].add(other)
            elif other in depends:
                depends[other].add(row["id"])
            else:
                board.dangling.append((row["id"], other))
        for other in depends[row["id"]]:
            if other not in board.plan_by:
                board.dangling.append((row["id"], other))
    for row in board.plans:
        row["depends_on"] = sorted(depends[row["id"]])
    board.dangling = sorted(set(board.dangling))

    # the library: supersede marks and links resolve through the address of each Document
    by_url = {row["link"]: row["id"] for row in board.docs if row["link"]}
    incoming = {}
    for row in board.docs:
        row["supersedes"] = supersedes(row, by_url)
        row["links"] = doc_links(row, by_url)
        for other in row["links"]:
            incoming.setdefault(other, set()).add(row["id"])
    for row in board.docs:
        row["link_count"] = len(set(row["links"]) | incoming.get(row["id"], set()))
    return board


# ---------------------------------------------------------------------------------------------
# The lists. Each one copies the rule of the view of the same name in schema.sql (v_plans_ready and the
# others), written in guild words. The names of the lists are the names of the views without `v_`.
# ---------------------------------------------------------------------------------------------
# STATUS LIST: the project statuses that may build are named here, once (v_projects_ready).
BUILDABLE_PROJECT = ("approved", "in-progress")
OPEN_ISSUE = ("open", "in-progress")


def known(row):
    """A row whose status is one the tables list (an unknown status is a G2 fault and is left alone here)."""
    return not row["status"].startswith("unknown:")


def execution_issues(board):
    """The execution issues that are open or in progress, by plan, in the order of their identifiers."""
    found = {}
    for issue in sorted(board.issues, key=lambda row: row["id"]):
        if issue["source"] == "execution" and issue["status"] in OPEN_ISSUE and issue["plan_id"]:
            found.setdefault(issue["plan_id"], []).append(issue)
    return found


def plan_wait(board, plan):
    """The blockers of a plan, as (plan blockers, project blockers). A blocker that is not done holds the
    plan: a cancelled one stays a blocker, and an identifier that is not in the input is a blocker too."""
    plan_blockers = [other for other in plan["depends_on"]
                     if board.plan_by.get(other, {}).get("status") != "done"]
    project_blockers = []
    project = board.project_by.get(plan["project_id"])
    for key in sorted(project["depends_on"]) if project else []:
        if board.project_by.get(key, {}).get("status") != "done":
            project_blockers.append(key)
    return plan_blockers, project_blockers


def plan_wait_text(plan_blockers, project_blockers):
    if plan_blockers:
        return "plan-deps:" + ",".join(plan_blockers)
    if project_blockers:
        return "project-deps:" + ",".join(project_blockers)
    return None


def minutes_between(since, moment):
    """Whole minutes from a time text to the run time; 0 when the time is empty or cannot be read, and
    never negative."""
    start = parse_time(since)
    if start is None:
        return 0
    return max(0, int((moment - start).total_seconds() // 60))


def plan_lists(board):
    """Return (plans_ready, plans_blocked, plans_running, plans_stuck)."""
    ready, blocked, running, stuck = [], [], [], []
    open_execution = execution_issues(board)
    for plan in sorted(board.plans, key=sort_key):
        project = board.project_by.get(plan["project_id"])
        requirement = board.requirement_by.get(plan["requirement_id"])
        if plan["status"] == "open":
            if project is None or requirement is None or project["status"] not in BUILDABLE_PROJECT:
                continue
            if requirement["status"] == "cancelled" or not known(requirement):
                continue
            row = {"id": plan["id"], "requirement": plan["requirement_id"], "project": plan["project_id"],
                   "goal": plan["goal_id"], "kind": plan["kind"], "priority": plan["priority"],
                   "needs": plan["needs"], "files": list(plan["files"])}
            plan_blockers, project_blockers = plan_wait(board, plan)
            wait = plan_wait_text(plan_blockers, project_blockers)
            if wait is None:
                row["title"] = plan["title"]
                ready.append(row)
            else:
                row["wait"] = wait
                row["title"] = plan["title"]
                blocked.append(row)
        elif plan["status"] == "in-progress":
            issues = open_execution.get(plan["id"], [])
            if not issues:
                since = plan["started_at"] or plan["updated_at"] or ""
                running.append({"id": plan["id"], "requirement": plan["requirement_id"],
                                "claimed_by": plan["claimed_by"] or "-", "since": since,
                                "minutes": minutes_between(since, board.now), "title": plan["title"]})
            for issue in issues:
                stuck.append({"id": plan["id"], "requirement": plan["requirement_id"], "issue": issue["id"],
                              "severity": issue["severity"], "issue_status": issue["status"],
                              "issue_title": issue["title"], "plan_title": plan["title"]})
    return ready, blocked, running, stuck


# The text of a move comment (linear.md 1.6): `<from> -> <to>` in guild words, then an optional reason.
MOVE_TEXT = re.compile(r"^(\S+) -> (\S+)(?: (.+))?$")
FOR_REVIEW = "for-human-review"
GOAL_LIVE = ("open", "in-progress")


def move_ends(parsed):
    """The (from, to) words of a parsed move comment, or None when its text does not read."""
    match = MOVE_TEXT.match(parsed.text)
    return (match.group(1), match.group(2)) if match else None


def live(rows):
    """The rows that are not cancelled: cancelled work is never missing work and never progress."""
    return [row for row in rows if row["status"] != "cancelled"]


def newest_move_into_review(project):
    """The newest move comment, when it is the move into human review; else None."""
    latest = newest(project["comments"], "move")
    ends = move_ends(latest) if latest is not None else None
    return latest if ends is not None and ends[1] == FOR_REVIEW else None


def is_sent_back(project):
    """THE ONE DEFINITION of a project the owner sent back from human review: its Project status is
    `In Progress` (guild `in-progress`; a project in the status `In Review` reads as `for-human-review`,
    never as sent back), its record still holds `reviewed_by` and `reviewed_at`, and its newest `move`
    comment is the move into `for-human-review`. The owner's `Send back:` comment is only the reason (see
    `send_back_reason`), never a part of the test. The roll-up, the breach checks and the rows all call
    this function."""
    if project["status"] != "in-progress":
        return False
    if not project["reviewed_by"] or not project["reviewed_at"]:
        return False
    return newest_move_into_review(project) is not None


def send_back_reason(project):
    """The reason of a Send back: the text after `Send back:` of the newest Project comment that starts with
    it and was created after the move into review; empty when there is none."""
    moved = newest_move_into_review(project)
    if moved is None:
        return ""
    after = order_key(moved)[0]
    later = [(moment, reason) for moment, reason in project["send_backs"] if moment > after]
    return later[-1][1] if later else ""


def goal_is_complete(board, goal, working=None):
    """THE ONE DEFINITION of a complete goal (v_goals_complete): it is `open` or `in-progress`, has at
    least one `done` project, every project is `done` or `cancelled`, and every done project is
    documented. `working` may give other statuses, keyed by (level, row id) (the roll-up asks about the
    board as it will be once its earlier moves are applied)."""
    working = working or {}
    if working.get(("goal", goal["id"]), goal["status"]) not in GOAL_LIVE:
        return False
    states = [(project, working.get(("project", project["id"]), project["status"]))
              for project in board.projects_of.get(goal["id"], [])]
    done = [project for project, state in states if state == "done"]
    if not done:
        return False
    if any(state not in ("done", "cancelled") for _project, state in states):
        return False
    return all(project["documented_at"] for project in done)


def time_order(text):
    """A sort key for a time text: readable times in order, then the ones that cannot be read."""
    moment = parse_time(text)
    return (0, moment) if moment else (1, OLDEST)


def open_issue_count(board, project_id):
    return sum(1 for issue in board.issues_of.get(project_id, []) if issue["status"] in OPEN_ISSUE)


def stop_issue_count(board, project_id):
    return sum(1 for issue in board.issues_of.get(project_id, [])
               if issue["source"] == "requirement" and issue["status"] in OPEN_ISSUE)


def written_plans(board, project):
    """The live requirements of a project, and the count of live plans under them."""
    requirements = live(board.requirements_of.get(project["id"], []))
    plans = sum(len(live(board.plans_of.get(requirement["id"], []))) for requirement in requirements)
    return requirements, plans


def project_lists(board):
    """The define, approve, execute and after-the-work lists of the projects and goals."""
    out = {}
    goals = sorted(board.goals, key=sort_key)
    projects = sorted(board.projects, key=sort_key)

    out["goals_without_projects"] = [
        {"id": goal["id"], "priority": goal["priority"], "title": goal["title"],
         "success_criteria": goal["success_criteria"]}
        for goal in goals if goal["status"] in GOAL_LIVE
        and not live(board.projects_of.get(goal["id"], []))]

    without_requirements, without_plans, without_capabilities = [], [], []
    to_propose, proposed, ready = [], [], []
    for project in projects:
        if project["status"] == "draft":
            requirements = live(board.requirements_of.get(project["id"], []))
            if not requirements:
                without_requirements.append({"id": project["id"], "goal": project["goal_id"],
                                             "priority": project["priority"], "title": project["title"]})
            complete = bool(requirements)
            for requirement in sorted(requirements, key=sort_key):
                plans = live(board.plans_of.get(requirement["id"], []))
                if not plans:
                    complete = False
                    without_plans.append({"id": requirement["id"], "project": project["id"],
                                          "goal": project["goal_id"], "priority": requirement["priority"],
                                          "title": requirement["title"]})
                for plan in sorted(plans, key=sort_key):
                    if not plan["capabilities"]:
                        complete = False
                        without_capabilities.append({"id": plan["id"], "requirement": requirement["id"],
                                                     "project": project["id"], "title": plan["title"]})
            if complete:
                _requirements, plan_count = written_plans(board, project)
                to_propose.append({"id": project["id"], "goal": project["goal_id"],
                                   "priority": project["priority"], "requirements": len(requirements),
                                   "plans": plan_count, "title": project["title"]})
        elif project["status"] == "proposed":
            requirements, plan_count = written_plans(board, project)
            proposed.append({"id": project["id"], "goal": project["goal_id"], "priority": project["priority"],
                             "requirements": len(requirements), "plans": plan_count,
                             "stop_issues": stop_issue_count(board, project["id"]),
                             "created_at": project["created_at"], "title": project["title"]})
        elif project["status"] in BUILDABLE_PROJECT:
            if any(board.project_by.get(key, {}).get("status") != "done" for key in project["depends_on"]):
                continue
            plans = board.plans_in.get(project["id"], [])
            ready.append({"id": project["id"], "goal": project["goal_id"], "priority": project["priority"],
                          "status": project["status"], "shape": project["shape"] or "-",
                          "plans_open": sum(1 for plan in plans if plan["status"] == "open"),
                          "plans_running": sum(1 for plan in plans if plan["status"] == "in-progress"),
                          "plans_done": sum(1 for plan in plans if plan["status"] == "done"),
                          "title": project["title"]})
    out["projects_without_requirements"] = without_requirements
    out["requirements_without_plans"] = without_plans
    out["plans_without_capabilities"] = without_capabilities
    out["projects_to_propose"] = to_propose
    out["projects_proposed"] = proposed
    out["projects_ready"] = ready

    to_review = [project for project in projects if project["status"] == "done" and not project["reviewed_at"]]
    to_review.sort(key=lambda p: (p["priority"], time_order(p["completed_at"] or p["updated_at"]), p["id"]))
    out["projects_to_review"] = [
        {"id": p["id"], "goal": p["goal_id"], "priority": p["priority"], "review_rounds": p["review_rounds"],
         "done_at": p["completed_at"] or p["updated_at"], "title": p["title"]} for p in to_review]
    to_document = [p for p in projects if p["status"] == "done" and p["reviewed_at"] and not p["documented_at"]]
    to_document.sort(key=lambda p: (p["priority"], time_order(p["reviewed_at"]), p["id"]))
    out["projects_to_document"] = [
        {"id": p["id"], "goal": p["goal_id"], "priority": p["priority"], "reviewed_at": p["reviewed_at"],
         "open_issues": open_issue_count(board, p["id"]), "title": p["title"]} for p in to_document]

    waiting = [p for p in projects if p["status"] == FOR_REVIEW]
    waiting.sort(key=lambda p: (time_order(p["reviewed_at"]), p["id"]))
    out["projects_for_human_review"] = []
    for p in waiting:
        moved = newest_move_into_review(p)
        out["projects_for_human_review"].append(
            {"id": p["id"], "goal": p["goal_id"], "priority": p["priority"], "reviewed_at": p["reviewed_at"],
             "documented_at": p["documented_at"], "pull_request_url": p["pull_request_url"],
             "waiting_since": moved.time if moved else (p["updated_at"] or ""), "title": p["title"]})
    sent_back = [p for p in projects if is_sent_back(p)]
    sent_back.sort(key=lambda p: (time_order(p["reviewed_at"]), p["id"]))
    out["projects_sent_back"] = [
        {"id": p["id"], "goal": p["goal_id"], "review_rounds": p["review_rounds"],
         "reviewed_at": p["reviewed_at"], "moved_at": newest_move_into_review(p).time,
         "reason": send_back_reason(p),
         "open_issues": open_issue_count(board, p["id"]),
         "fix_plans": sum(1 for plan in board.plans_in.get(p["id"], [])
                          if plan["kind"] == "fix" and plan["status"] != "cancelled"),
         "title": p["title"]} for p in sent_back]
    board.waiting_for_owner = {row["id"] for row in out["projects_for_human_review"]} \
        | {row["id"] for row in out["projects_sent_back"]}

    out["goals_complete"] = [
        {"id": g["id"], "priority": g["priority"], "success_criteria": g["success_criteria"],
         "title": g["title"], "auto_close": g["auto_close"]}
        for g in goals if goal_is_complete(board, g)]
    return out


def progress_lists(board):
    """The three progress lists. Totals and done counts leave cancelled children out; the cancelled
    count is its own field. In-progress rows come first and cancelled rows last."""
    requirement_order = {"in-progress": 1, "open": 2, "cancelled": 4}
    project_order = {"in-progress": 1, "approved": 2, "proposed": 3, "draft": 4, "cancelled": 6}
    goal_order = {"in-progress": 1, "open": 2, "cancelled": 4}
    requirements = sorted(board.requirements, key=lambda r: (requirement_order.get(r["status"], 3),) + sort_key(r))
    projects = sorted(board.projects, key=lambda p: (project_order.get(p["status"], 5),) + sort_key(p))
    goals = sorted(board.goals, key=lambda g: (goal_order.get(g["status"], 3),) + sort_key(g))
    requirement_rows = []
    for r in requirements:
        plans = board.plans_of.get(r["id"], [])
        requirement_rows.append({
            "id": r["id"], "project": r["project_id"], "status": r["status"], "priority": r["priority"],
            "plans_total": sum(1 for p in plans if p["status"] != "cancelled"),
            "plans_done": sum(1 for p in plans if p["status"] == "done"), "title": r["title"],
            "plans_cancelled": sum(1 for p in plans if p["status"] == "cancelled")})
    project_rows = []
    for p in projects:
        requirements_of = board.requirements_of.get(p["id"], [])
        project_rows.append({
            "id": p["id"], "goal": p["goal_id"], "status": p["status"], "priority": p["priority"],
            "shape": p["shape"] or "-",
            "requirements_total": sum(1 for r in requirements_of if r["status"] != "cancelled"),
            "requirements_done": sum(1 for r in requirements_of if r["status"] == "done"),
            "open_issues": open_issue_count(board, p["id"]),
            "after_done": "documented" if p["documented_at"] else ("reviewed" if p["reviewed_at"] else "-"),
            "title": p["title"],
            "requirements_cancelled": sum(1 for r in requirements_of if r["status"] == "cancelled")})
    goal_rows = []
    for g in goals:
        children = board.projects_of.get(g["id"], [])
        goal_rows.append({
            "id": g["id"], "status": g["status"], "priority": g["priority"],
            "projects_total": sum(1 for c in children if c["status"] != "cancelled"),
            "projects_done": sum(1 for c in children if c["status"] == "done"),
            "success_criteria": g["success_criteria"], "title": g["title"],
            "projects_cancelled": sum(1 for c in children if c["status"] == "cancelled")})
    return goal_rows, project_rows, requirement_rows


# ---------------------------------------------------------------------------------------------
# The issue and library lists, the recent changes and the brief facts.
# ---------------------------------------------------------------------------------------------
SEVERITY_RANK = {"critical": 1, "major": 2, "minor": 3, "nit": 4}
RECENT_LIMIT = 100


def severity_rank(issue):
    return SEVERITY_RANK.get(issue["severity"], 4)


def issue_order(issue):
    return (severity_rank(issue), time_order(issue["created_at"]), issue["id"])


def issue_cancelled_levels(board, issue):
    """THE ONE DEFINITION of the cancelled work under an issue: a list of (level, row id) for the issue's
    own plan, requirement and project that are cancelled, most specific first. A fix plan link does not
    count. The lists below and the breach `issue-open-on-cancelled-work` both call it."""
    found = []
    for level, key, rows in (("plan", "plan_id", board.plan_by),
                             ("requirement", "requirement_id", board.requirement_by),
                             ("project", "project_id", board.project_by)):
        target = rows.get(issue[key]) if issue[key] else None
        if target is not None and target["status"] == "cancelled":
            found.append((level, target["id"]))
    return found


def issue_lists(board):
    """open_issues, issues_without_fix and issues_open_on_cancelled_work (v_open_issues,
    v_issues_without_fix and v_issue_cancelled_row)."""
    open_rows, without_fix, on_cancelled = [], [], []
    for issue in sorted(board.issues, key=issue_order):
        if issue["status"] not in OPEN_ISSUE:
            continue
        levels = issue_cancelled_levels(board, issue)
        if levels:
            on_cancelled.append({"id": issue["id"], "source": issue["source"], "severity": issue["severity"],
                                 "status": issue["status"], "title": issue["title"],
                                 "level": levels[0][0], "row": levels[0][1]})
            continue
        open_rows.append({"id": issue["id"], "project": issue["project_id"],
                          "requirement": issue["requirement_id"], "plan": issue["plan_id"],
                          "source": issue["source"], "severity": issue["severity"],
                          "severity_rank": severity_rank(issue), "status": issue["status"],
                          "found_by": issue["found_by"], "fix_plan": issue["fix_plan_id"],
                          "file": issue["file"], "line": issue["line"], "created_at": issue["created_at"],
                          "title": issue["title"]})
        if issue["status"] == "open" and not issue["fix_plan_id"] and issue["source"] != "requirement":
            without_fix.append({"id": issue["id"], "project": issue["project_id"],
                                "requirement": issue["requirement_id"], "source": issue["source"],
                                "severity": issue["severity"], "title": issue["title"]})
    return open_rows, without_fix, on_cancelled


def docs_current(board):
    """The live Documents (v_doc_current). A Document is hidden when it is superseded or rejected, or
    when a `current` Document claims to supersede it. Two Documents that claim each other both stay."""
    claimed_by = {}
    for doc in board.docs:
        if doc["status"] == "current":
            for other in doc["supersedes"]:
                claimed_by.setdefault(other, set()).add(doc["id"])
    rows = []
    for doc in sorted(board.docs, key=lambda row: (row["kind"], row["id"])):
        if doc["status"] not in ("draft", "current"):
            continue
        if any(claimer not in doc["supersedes"] for claimer in claimed_by.get(doc["id"], ())
               if claimer != doc["id"]):
            continue
        rows.append({"id": doc["id"], "project": doc["project_id"], "kind": doc["kind"],
                     "keywords": list(doc["keywords"]), "status": doc["status"], "author": doc["author"],
                     "created_at": doc["created_at"], "updated_at": doc["updated_at"],
                     "link_count": doc["link_count"], "title": doc["title"]})
    return rows


def change_rows(board):
    """Every row that can have a change, as (subject type, row)."""
    for kind, rows in (("goal", board.goals), ("project", board.projects),
                       ("requirement", board.requirements), ("plan", board.plans),
                       ("issue", board.issues), ("doc", board.docs)):
        for row in rows:
            yield kind, row


def recent_changes(board):
    """The changes since the last check-in, newest first and not cut: one entry per move comment, one per
    cancel comment, and one `updated` entry for a row that changed with no such comment after the cutoff.
    The time of an entry is the time written in the comment. Comments of other kinds are ignored."""
    cutoff = parse_time(board.last_checkin) if board.last_checkin else None
    found = []
    for subject_type, row in change_rows(board):
        marked = False
        for item in row.get("comments", []):
            when = parse_time(item.time)
            if item.kind == "move":
                ends = move_ends(item)
                if ends is None:
                    continue
                verb, phrase = "moved", "%s -> %s" % ends
            elif item.kind == "cancelled":
                verb, phrase = "cancelled", "? -> cancelled"
            else:
                continue
            if cutoff is not None and when < cutoff:
                continue
            marked = True
            found.append((when, item.id, {"ts": item.time, "actor": item.agent, "verb": verb,
                                          "subject_type": subject_type, "subject": row["id"],
                                          "subject_title": row["title"], "phrase": phrase}))
        updated = parse_time(row.get("updated_at"))
        if updated is not None and not marked and (cutoff is None or updated >= cutoff):
            found.append((updated, "", {"ts": format_time(updated), "actor": "-", "verb": "updated",
                                        "subject_type": subject_type, "subject": row["id"],
                                        "subject_title": row["title"], "phrase": ""}))
    # ties by subject, then verb, then comment id; sorted twice so the newest comes first and equal
    # times keep that order (a stable sort keeps equal keys in place, also when reversed)
    found.sort(key=lambda entry: (entry[2]["subject"], entry[2]["verb"], entry[1]))
    found.sort(key=lambda entry: entry[0], reverse=True)
    return [entry[2] for entry in found]


def brief_facts(board, out, changes_count):
    """The facts of v_brief in guild words. `actor` is left out, `events_since_checkin` is
    `changes_since_checkin`, and `projects_for_human_review` follows `projects_to_document`. Each count
    is the length of the list already built; the counts that have no list leave cancelled work out."""
    def not_closed(rows):
        return sum(1 for row in rows if row["status"] not in ("done", "cancelled"))

    names = ("generated_at", "last_checkin", "goals_open", "goals_without_projects", "goals_complete",
             "projects_open", "projects_draft", "projects_to_propose", "projects_proposed",
             "projects_stopped", "projects_ready", "projects_to_review", "projects_to_document",
             "projects_for_human_review", "requirements_open", "requirements_without_plans",
             "plans_ready", "plans_blocked", "plans_running", "plans_stuck", "plans_done",
             "issues_open", "issues_critical", "issues_without_fix", "docs_current",
             "changes_since_checkin", "work_cancelled")
    values = {
        "generated_at": board.generated_at,
        "last_checkin": board.last_checkin if board.last_checkin else "null",
        "goals_open": not_closed(board.goals),
        "projects_open": not_closed(board.projects),
        "projects_draft": sum(1 for row in board.projects if row["status"] == "draft"),
        "projects_stopped": sum(1 for row in out["projects_proposed"] if row["stop_issues"] > 0),
        "requirements_open": not_closed(board.requirements),
        "plans_done": sum(1 for row in board.plans if row["status"] == "done"),
        "issues_open": len(out["open_issues"]),
        "issues_critical": sum(1 for row in out["open_issues"] if row["severity"] == "critical"),
        "changes_since_checkin": changes_count,
        "work_cancelled": sum(1 for rows in (board.goals, board.projects, board.requirements, board.plans)
                              for row in rows if row["status"] == "cancelled"),
    }
    for name in names:
        if name not in values:
            values[name] = len(out[name])
    return [{"ord": number, "fact": name, "value": str(values[name])}
            for number, name in enumerate(names, 1)]


# ---------------------------------------------------------------------------------------------
# The roll-up. The database moves a requirement, a project and a goal when a plan moves
# (trg_plan_starts_requirement, trg_plan_finishes_requirement, trg_requirement_starts_project,
# trg_requirement_finishes_project, trg_project_starts_goal). Linear has no triggers, so the script
# works out the same moves and prints them; it never writes.
# ---------------------------------------------------------------------------------------------
# STATUS LISTS: the statuses that may start or finish are named here, once.
REQ_MAY_START = ("open",)
REQ_MAY_FINISH = ("open", "in-progress")
PROJECT_MAY_START = ("approved",)
PROJECT_MAY_FINISH = ("approved", "in-progress")
GOAL_MAY_START = ("open",)
LEVEL_RANK = {"requirement": 0, "project": 1, "goal": 2}


def goal_may_close(board, goal, working):
    """Whether the roll-up closes this goal now (trg_project_closes_goal and
    trg_project_documented_closes_goal): the goal is complete by the one definition, `goal_is_complete`,
    judged on `working`, the statuses the rows will have once the earlier moves are applied, and its
    `auto_close` is true. A standing goal is left to its owner and stays in `goals_complete`. A project
    that is not done (for human review, sent back, running) or not documented keeps the goal open, and a
    goal that is cancelled or done is never moved, because `goal_is_complete` is false for it."""
    return goal["auto_close"] and goal_is_complete(board, goal, working)


def all_finished(child_statuses):
    """The one rule of a finished row: at least one child is done and every child is done or cancelled.
    A child that is not done or cancelled (an unknown one too) stops it. The roll-up and G5 both use it."""
    return "done" in child_statuses and all(status in ("done", "cancelled") for status in child_statuses)


def finishes(parent_status, may_finish, child_statuses):
    """The finish rule of the triggers: the parent may finish and its children are finished."""
    return parent_status in may_finish and all_finished(child_statuses)


def compute_moves(board):
    """The roll-up moves, as {row, level, from, to}, child first then by identifier. Each round works out
    every move from the statuses as they will be once the moves of the earlier rounds are applied, and
    rounds repeat until nothing is new, so one run prints the whole chain. Plans never move. A project
    that waits for its owner, or that the owner sent back, is never moved and never moves its goal. An
    open goal starts when a child project is in progress, and also when a child project is done and the
    goal is not complete, because a project can finish in one run without passing through `in-progress`;
    a complete goal whose `auto_close` is true goes straight to `done` with no start first."""
    working = {}
    moves = []

    def status_of(level, row):
        return working.get((level, row["id"]), row["status"])

    def statuses(level, rows):
        return [status_of(level, row) for row in rows]

    limit = 2 * (len(board.requirements) + len(board.projects) + len(board.goals)) + 1
    for _round in range(limit):
        planned = []
        for requirement in board.requirements:
            plans = board.plans_of.get(requirement["id"], [])
            current = status_of("requirement", requirement)
            if current in REQ_MAY_START and any(plan["status"] == "in-progress" for plan in plans):
                planned.append(("requirement", requirement, "in-progress"))
            elif finishes(current, REQ_MAY_FINISH, [plan["status"] for plan in plans]):
                planned.append(("requirement", requirement, "done"))
        for project in board.projects:
            if is_sent_back(project):
                continue
            requirements = board.requirements_of.get(project["id"], [])
            current = status_of("project", project)
            states = statuses("requirement", requirements)
            if current in PROJECT_MAY_START and "in-progress" in states:
                planned.append(("project", project, "in-progress"))
            elif finishes(current, PROJECT_MAY_FINISH, states):
                planned.append(("project", project, "done"))
        for goal in board.goals:
            children = board.projects_of.get(goal["id"], [])
            current = status_of("goal", goal)
            child_states = [(status_of("project", child), child) for child in children]
            started = any(state == "in-progress" and not is_sent_back(child) for state, child in child_states) or (
                any(state == "done" for state, _child in child_states)
                and not goal_is_complete(board, goal, working))
            if current in GOAL_MAY_START and started:
                planned.append(("goal", goal, "in-progress"))
            elif goal_may_close(board, goal, working):
                planned.append(("goal", goal, "done"))
        if not planned:
            break
        for level, row, to in planned:
            moves.append({"row": row["id"], "level": level, "from": status_of(level, row), "to": to})
            working[(level, row["id"])] = to
    # a stable sort keeps the two moves of one row (for example start, then close) in the order found
    moves.sort(key=lambda move: (LEVEL_RANK[move["level"]], move["row"]))
    return moves


# ---------------------------------------------------------------------------------------------
# The breach report. Each group of checks is its own function, registered in CHECKS in order, so the
# validate skill can ask for one id later. A check only adds lines to a Report; the Report refuses a
# name that is not in BREACHES.
# ---------------------------------------------------------------------------------------------
BREACH_NAMES = {(entry["id"], entry["breach"]) for entry in BREACHES}


class Report:
    """The breach lines found so far, by invariant id."""

    def __init__(self):
        self.found = {}

    def add(self, check_id, name, row, detail=""):
        if (check_id, name) not in BREACH_NAMES:
            raise AssertionError("the breach %s %s is not in BREACHES" % (check_id, name))
        self.found.setdefault(check_id, []).append(
            {"breach": name, "row": "" if row is None else str(row),
             "detail": "" if detail is None else str(detail)})

    def result(self, checked):
        """The lines of every checked id, each list ordered by breach, then row, then detail."""
        return {check_id: sorted(self.found.get(check_id, []),
                                 key=lambda line: (line["breach"], line["row"], line["detail"]))
                for check_id in checked}


def link_target(row, key):
    """The identifier a row names in one field, or None."""
    value = row.get(key)
    return value if isinstance(value, str) and value else None


def check_g1(board, report):
    """G1 referential health: each link names a row that is in the input and is the right kind of row.
    Cancelled rows are held to it too."""
    def link(name, row, key, rows):
        target = link_target(row, key)
        if target is None or target not in rows:
            report.add("G1", name, row["id"], target or "")

    for project in board.projects:
        link("project.goal_id", project, "goal_id", board.goal_by)
        for key in project["depends_on"]:
            if key not in board.project_by:
                report.add("G1", "project_dependency.depends_on", project["id"], key)
    for requirement in board.requirements:
        link("requirement.project_id", requirement, "project_id", board.project_by)
    for plan in board.plans:
        link("plan.requirement_id", plan, "requirement_id", board.requirement_by)
    for plan_id, other in board.dangling:
        report.add("G1", "plan_dependency.depends_on", plan_id, other)
    for issue in board.issues:
        link("issue.project_id", issue, "project_id", board.project_by)
        for name, key, rows in (("issue.requirement_id", "requirement_id", board.requirement_by),
                                ("issue.plan_id", "plan_id", board.plan_by),
                                ("issue.fix_plan_id", "fix_plan_id", board.plan_by)):
            target = link_target(issue, key)
            if target is not None and target not in rows:
                report.add("G1", name, issue["id"], target)
    for doc in board.docs:
        target = link_target(doc, "project_id")
        if target is not None and target not in board.project_by:
            report.add("G1", "doc.project_id", doc["id"], target)
    for key, identifier, count in board.duplicates:
        report.add("G1", "duplicate-id", identifier, "%s %d rows" % (key, count))


def check_g2(board, report):
    """G2 vocabulary: every fault found while the rows were read, one line for each fault."""
    for check_id, name, row, detail in board.faults:
        if check_id == "G2":
            report.add("G2", name, row, detail)


def check_g3(board, report):
    """G3 identifier format: a requirement, a plan or a guild issue is `<team key>-<digits>`. The key is
    compared as written, never rewritten. Projects, Initiatives and Documents have no team identifier."""
    form = re.compile("^" + re.escape(board.team) + "-[0-9]+$")
    for rows in (board.requirements, board.plans, board.issues):
        for row in rows:
            if not form.match(row["id"]):
                report.add("G3", "identifier", row["id"], "team key " + board.team)


RECORD_STAMPS = ("approved_at", "reviewed_at", "documented_at")
APPROVERS = ("user", "orchestrator")
NOT_RUNNING = ("open", "cancelled")


def check_g4(board, report):
    """G4 approval and review stamps, read from the Guild record. A sent-back project is a legal state:
    it keeps its review stamps and does not fire `reviewed-before-done`. A cancelled project is never
    `approved-without-who-or-when`."""
    for check_id, name, row, detail in board.faults:
        if check_id == "G4":
            report.add("G4", name, row, detail)
    for project in board.projects:
        row, status = project["id"], project["status"]
        by, at = project["approved_by"], project["approved_at"]
        if known(project) and status not in ("draft", "proposed", "cancelled") and (not by or not at):
            report.add("G4", "approved-without-who-or-when", row, status)
        if (by is None) != (at is None):
            report.add("G4", "approval-half-written", row, "%s %s" % (by or "-", at or "-"))
        if by is not None and by not in APPROVERS:
            report.add("G4", "approver-unknown", row, by)
        reviewed = project["reviewed_at"]
        if reviewed and not project["reviewed_by"]:
            report.add("G4", "review-half-written", row, "-")
        if reviewed and known(project) and status not in ("done", FOR_REVIEW) and not is_sent_back(project):
            report.add("G4", "reviewed-before-done", row, status)
        if reviewed and project["review_rounds"] == 0:
            report.add("G4", "reviewed-without-a-round", row, "0")
        if project["review_rounds"] is not None and project["review_rounds"] > 2:
            report.add("G4", "more-than-two-rounds", row, str(project["review_rounds"]))
        if project["documented_at"] and not reviewed:
            report.add("G4", "documented-before-reviewed", row, project["documented_at"])
        for field in RECORD_STAMPS:
            value = project[field]
            if value and not (STAMP_FORM.match(value) and parse_time(value) is not None):
                report.add("G4", "bad-timestamp", row, "%s %s" % (field, shown(value)))


def check_g5(board, report):
    """G5 the status roll-up agrees, and cancelled work. A row is finished when it has at least one done
    child and every child is done or cancelled (`all_finished`, the rule of the roll-up). Cancelled rows
    fire only `cancelled-parent-live-child`, `issue-open-on-cancelled-work` (and G9 `cancelled-no-reason`)."""
    closed = ("done", "cancelled")
    for requirement in board.requirements:
        row, status = requirement["id"], requirement["status"]
        plans = board.plans_of.get(row, [])
        states = [plan["status"] for plan in plans]
        if status == "done":
            for plan in plans:
                if plan["status"] not in closed:
                    report.add("G5", "requirement-done-plan-not-done", row, plan["id"])
            if "done" not in states:
                report.add("G5", "requirement-done-no-plans", row, requirement["project_id"])
        if status == "open":
            for plan in plans:
                if plan["status"] == "in-progress":
                    report.add("G5", "requirement-open-plan-running", row, plan["id"])
        if known(requirement) and status not in closed and all_finished(states):
            report.add("G5", "requirement-not-closed", row, status)
    for project in board.projects:
        row, status = project["id"], project["status"]
        requirements = board.requirements_of.get(row, [])
        states = [requirement["status"] for requirement in requirements]
        if status == "done":
            for requirement in requirements:
                if requirement["status"] not in closed:
                    report.add("G5", "project-done-requirement-not-done", row, requirement["id"])
            if "done" not in states:
                report.add("G5", "project-done-no-requirements", row, "")
        if status in PROJECT_MAY_FINISH and all_finished(states) and not is_sent_back(project):
            report.add("G5", "project-not-closed", row, status)
    for goal in board.goals:
        row, status = goal["id"], goal["status"]
        # a complete goal that is still open is not a breach, whatever its auto_close says: the roll-up
        # prints its close move and `goals_complete` lists it
        waiting = status == "open" and goal_is_complete(board, goal)
        for project in board.projects_of.get(row, []):
            if status == "open" and not waiting and project["status"] in ("in-progress", "done") \
                    and not is_sent_back(project):
                report.add("G5", "goal-open-project-started", row, project["id"])
            if status == "done" and project["status"] not in closed:
                report.add("G5", "goal-done-project-not-done", row, project["id"])
    # a cancelled parent has no live child; done children under it are fine
    for goal in board.goals:
        if goal["status"] == "cancelled":
            for project in board.projects_of.get(goal["id"], []):
                if project["status"] not in closed:
                    report.add("G5", "cancelled-parent-live-child", goal["id"], project["id"])
    for project in board.projects:
        if project["status"] == "cancelled":
            for requirement in board.requirements_of.get(project["id"], []):
                if requirement["status"] not in closed:
                    report.add("G5", "cancelled-parent-live-child", project["id"], requirement["id"])
    for requirement in board.requirements:
        if requirement["status"] == "cancelled":
            for plan in board.plans_of.get(requirement["id"], []):
                if plan["status"] not in closed:
                    report.add("G5", "cancelled-parent-live-child", requirement["id"], plan["id"])
    for issue in board.issues:
        if issue["status"] in OPEN_ISSUE:
            for level, target in issue_cancelled_levels(board, issue):
                report.add("G5", "issue-open-on-cancelled-work", issue["id"], "%s %s" % (level, target))
    for project in board.projects:
        if project["status"] == FOR_REVIEW:
            for field in ("reviewed_by", "reviewed_at", "documented_at"):
                if not project[field]:
                    report.add("G5", "for-human-review-unsound", project["id"], "%s is missing" % field)
            goal = board.goal_by.get(project["goal_id"])
            if goal is not None and goal["status"] in closed:
                report.add("G5", "for-human-review-unsound", project["id"],
                           "goal %s is %s" % (goal["id"], goal["status"]))
            for requirement in board.requirements_of.get(project["id"], []):
                if requirement["status"] not in closed:
                    report.add("G5", "for-human-review-unsound", project["id"],
                               "live requirement %s" % requirement["id"])
            for plan in board.plans_in.get(project["id"], []):
                if plan["status"] not in closed:
                    report.add("G5", "for-human-review-unsound", project["id"], "live plan %s" % plan["id"])


def check_g9(board, report):
    """G9, the one form rows can show: a cancelled row has a cancel reason comment that is not blank."""
    for level, rows in (("goal", board.goals), ("project", board.projects),
                        ("requirement", board.requirements), ("plan", board.plans)):
        for row in rows:
            if row["status"] == "cancelled" and not row["cancel_reason"]:
                report.add("G9", "cancelled-no-reason", row["id"], level)


def check_g6(board, report):
    """G6 no plan out of turn. A cancelled plan never fires. A done plan of a project that was approved
    before (it holds an `approved` comment) and was sent back to draft or proposed is not out of turn."""
    for plan in board.plans:
        project = board.project_by.get(plan["project_id"])
        if project is None or not known(plan) or plan["status"] in NOT_RUNNING:
            continue
        if plan["status"] == "done" and of_kind(project["comments"], "approved"):
            continue
        row = plan["id"]
        detail = "%s %s %s" % (project["id"], project["status"], plan["status"])
        if (project["status"] == "draft" or (project["status"] == "proposed"
                                             and plan["status"] == "in-progress")):
            report.add("G6", "plan-out-of-turn", row, detail)
        if not project["approved_at"]:
            report.add("G6", "plan-moved-in-unapproved-project", row, project["id"])


def check_g7(board, report):
    """G7 reviewer independence: the builder of a plan is the agent of its earliest live claim comment."""
    for project in board.projects:
        reviewer = project["reviewed_by"]
        if not reviewer:
            continue
        if "reviewer" not in reviewer.lower():
            report.add("G7", "reviewer-is-not-a-reviewer", project["id"], reviewer)
        for plan in board.plans_in.get(project["id"], []):
            if plan["claimed_by"] == reviewer:
                report.add("G7", "reviewer-built-a-plan", project["id"], "%s %s" % (reviewer, plan["id"]))
    for plan in board.plans:
        if plan["claimed_by"] and "reviewer" in plan["claimed_by"].lower():
            report.add("G7", "builder-named-reviewer", plan["id"], plan["claimed_by"])


def gave_up_claim(plan):
    """The newest comment that ends a claim: a `release`, or a move back to `open`; None when there is none."""
    ends = [item for item in of_kind(plan["comments"], "release")]
    for item in of_kind(plan["comments"], "move"):
        moved = move_ends(item)
        if moved is not None and moved[1] == "open":
            ends.append(item)
    return max(ends, key=order_key) if ends else None


def check_c3a(board, report):
    """C3.a a plan carries its builder. A cancelled plan needs none."""
    for plan in board.plans:
        row, status = plan["id"], plan["status"]
        if not known(plan):
            continue
        if status not in NOT_RUNNING and plan["claimed_by"] is None:
            report.add("C3.a", "plan-moved-no-builder", row, status)
        if status == "open":
            claim = newest(plan["comments"], "claim")
            ended = gave_up_claim(plan)
            if claim is not None and (ended is None or order_key(claim) > order_key(ended)):
                report.add("C3.a", "plan-open-with-claim", row, claim.agent)
        if status == "done" and not of_kind(plan["comments"], "log"):
            report.add("C3.a", "plan-done-no-log", row, plan["claimed_by"] or "")


def check_g8(board, report):
    """G8 issue consistency. Cancelled rows are held to it too."""
    linked = set()
    for issue in board.issues:
        row, project = issue["id"], issue["project_id"]
        requirement = board.requirement_by.get(issue["requirement_id"])
        plan = board.plan_by.get(issue["plan_id"])
        if project and ((requirement is not None and requirement["project_id"] not in (None, project))
                        or (plan is not None and plan["project_id"] not in (None, project))):
            report.add("G8", "issue-outside-project", row, project)
        fix = board.plan_by.get(issue["fix_plan_id"])
        if fix is None:
            continue
        linked.add(fix["id"])
        if project and fix["project_id"] not in (None, project):
            report.add("G8", "fix-plan-outside-project", row, fix["id"])
        if fix["kind"] != "fix":
            report.add("G8", "fix-plan-not-a-fix", row, fix["id"])
        if issue["status"] in OPEN_ISSUE and fix["status"] == "done":
            report.add("G8", "issue-open-fix-done", row, fix["id"])
        if issue["status"] == "done" and fix["status"] != "done":
            report.add("G8", "issue-done-fix-not-done", row, fix["id"])
    for plan in board.plans:
        if plan["kind"] == "fix" and plan["id"] not in linked:
            report.add("G8", "fix-plan-without-issue", plan["id"], plan["requirement_id"])


def check_g10(board, report):
    """G10 library integrity, read from the Documents through the title and link parsers."""
    for doc in board.docs:
        row = doc["id"]
        project = board.project_by.get(doc["project_id"])
        if project is not None and not project["reviewed_at"] and project["status"] != "cancelled":
            report.add("G10", "doc-before-review", row, project["id"])
        if doc["status"] in ("draft", "current") and not doc["keywords"]:
            report.add("G10", "doc-without-tag", row, doc["kind"])
        if not doc["body"].strip():
            report.add("G10", "doc-empty-body", row, doc["kind"])
        if not doc["title_ok"]:
            report.add("G10", "doc-prefix-unreadable", row, doc["title_raw"])
    claimed = set()
    for doc in board.docs:
        for other in doc["supersedes"]:
            claimed.add(other)
            old = board.doc_by.get(other)
            if doc["status"] == "current" and old is not None and old["status"] in ("draft", "current"):
                report.add("G10", "superseded-doc-still-live", old["id"], doc["id"])
    for doc in board.docs:
        if doc["marked_superseded"] and doc["id"] not in claimed:
            report.add("G10", "superseded-without-edge", doc["id"], "")


def check_c1a(board, report):
    """C1.a everything past draft is fully written. Only live rows of a project that is not draft or
    cancelled are held to it. A cancelled child does not count: a requirement whose plans are all
    cancelled, and a project whose requirements are all cancelled, fire. This is stricter than the C1.a SQL
    of `docs/expectations.md` on purpose, because cancelled work is never written work."""
    for project in board.projects:
        if not known(project) or project["status"] in ("draft", "cancelled"):
            continue
        requirements = live(board.requirements_of.get(project["id"], []))
        if not requirements:
            report.add("C1.a", "project-without-requirement", project["id"], project["status"])
        for requirement in requirements:
            plans = live(board.plans_of.get(requirement["id"], []))
            if not plans:
                report.add("C1.a", "requirement-without-plan", requirement["id"], project["status"])
            if not requirement["body"].strip():
                report.add("C1.a", "requirement-without-body", requirement["id"], project["status"])
            for plan in plans:
                if not plan["capabilities"]:
                    report.add("C1.a", "plan-without-capability", plan["id"], project["status"])
                if not plan["body"].strip():
                    report.add("C1.a", "plan-without-body", plan["id"], project["status"])


def natural(text):
    """A sort key that puts IMA-2 before IMA-10."""
    return [int(part) if part.isdigit() else part for part in re.split(r"(\d+)", text)]


def loops(edges):
    """The loops of a directed graph, as lists of ids in natural order, one for each strongly connected
    knot (a knot of one id counts only when it points at itself). It is Tarjan's search, written with an
    explicit stack, so it is linear in ids plus edges and never recurses. `edges` maps id -> list of ids."""
    index, low, on_stack, stack, found = {}, {}, set(), [], []
    counter = 0
    for start in sorted(edges, key=natural):
        if start in index:
            continue
        work = [(start, iter(sorted(edges[start], key=natural)))]
        index[start] = low[start] = counter
        counter += 1
        stack.append(start)
        on_stack.add(start)
        while work:
            node, neighbours = work[-1]
            advanced = False
            for other in neighbours:
                if other not in edges:
                    continue
                if other not in index:
                    index[other] = low[other] = counter
                    counter += 1
                    stack.append(other)
                    on_stack.add(other)
                    work.append((other, iter(sorted(edges[other], key=natural))))
                    advanced = True
                    break
                if other in on_stack:
                    low[node] = min(low[node], index[other])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                knot = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    knot.append(member)
                    if member == node:
                        break
                if len(knot) > 1 or node in edges[node]:
                    found.append(sorted(knot, key=natural))
    return sorted(found, key=lambda knot: natural(knot[0]))


def check_c1b(board, report):
    """C1.b dependencies stay inside their level. Cancelled rows are not held to it."""
    graph = {}
    for plan in board.plans:
        if plan["status"] == "cancelled":
            continue
        graph[plan["id"]] = [other for other in plan["depends_on"]
                             if board.plan_by.get(other, {}).get("status") not in (None, "cancelled")]
        for other in graph[plan["id"]]:
            target = board.plan_by[other]
            if plan["project_id"] and target["project_id"] and plan["project_id"] != target["project_id"]:
                report.add("C1.b", "plan-dependency-crosses-project", plan["id"],
                           "%s %s" % (plan["project_id"], target["project_id"]))
    for knot in loops(graph):
        report.add("C1.b", "plan-dependency-cycle", knot[0], ", ".join(knot))
    projects = {project["id"]: [key for key in project["depends_on"]
                                if board.project_by.get(key, {}).get("status") not in (None, "cancelled")]
                for project in board.projects if project["status"] != "cancelled"}
    for knot in loops(projects):
        report.add("C1.b", "project-dependency-cycle", knot[0], ", ".join(knot))


# The groups, in the order of `checked`. The plans that write the other groups add theirs here.
CHECKS = (
    ("G1", check_g1),
    ("G2", check_g2),
    ("G3", check_g3),
    ("G4", check_g4),
    ("G5", check_g5),
    ("G6", check_g6),
    ("G7", check_g7),
    ("G8", check_g8),
    ("G9", check_g9),
    ("G10", check_g10),
    ("C1.a", check_c1a),
    ("C1.b", check_c1b),
    ("C3.a", check_c3a),
)


def run_checks(board):
    """Return (breaches, checked, not_checked, ok)."""
    report = Report()
    for _check_id, check in CHECKS:
        check(board, report)
    checked = [check_id for check_id, _check in CHECKS]
    breaches = report.result(checked)
    return (breaches, checked, [dict(entry) for entry in NOT_CHECKED],
            not any(breaches.values()))


# ---------------------------------------------------------------------------------------------
# The rows of the board for the dashboard. Field names follow the column names of the local tables.
# ---------------------------------------------------------------------------------------------
# The fields of each list of `rows`, in order. Every row has exactly these keys; a value that is not
# known is null. The dashboard converter and the tests import this constant.
ROW_FIELDS = {
    "goals": ("id", "status", "priority", "title", "success_criteria", "auto_close", "link"),
    "projects": ("id", "goal_id", "status", "priority", "shape", "title", "approved_by", "approved_at",
                 "reviewed_by", "reviewed_at", "review_rounds", "documented_at", "pull_request_url",
                 "depends_on", "waiting_for_owner", "record_ok", "created_at", "updated_at", "link"),
    "requirements": ("id", "project_id", "status", "priority", "title", "link"),
    "plans": ("id", "requirement_id", "project_id", "goal_id", "status", "kind", "priority", "needs",
              "files", "depends_on", "claimed_by", "started_at", "title", "link"),
    "issues": ("id", "project_id", "requirement_id", "plan_id", "source", "severity", "status", "found_by",
               "fix_plan_id", "file", "line", "created_at", "title", "link"),
    "docs": ("id", "project_id", "kind", "keywords", "status", "author", "created_at", "updated_at",
             "link_count", "title", "link"),
}


def shape_rows(level, rows, extra=None):
    """The rows of one level, ordered by priority, created time and identifier, each with exactly the
    fields of ROW_FIELDS[level]. A list is copied so a caller cannot change the board."""
    shaped = []
    for row in sorted(rows, key=sort_key):
        values = dict(row)
        values.update(extra(row) if extra else {})
        shaped.append({field: list(values[field]) if isinstance(values.get(field), list)
                       else values.get(field) for field in ROW_FIELDS[level]})
    return shaped


def project_extra(board):
    def extra(project):
        values = {"waiting_for_owner": project["id"] in board.waiting_for_owner}
        if not project["record_ok"]:
            values["review_rounds"] = None
        return values
    return extra


def build_rows(board, out):
    """The `rows` object. The progress lists, the recent changes and the brief facts are the very same
    objects as the top-level sections; nothing is computed twice, and no body text is carried."""
    return {
        "goals": shape_rows("goals", board.goals),
        "projects": shape_rows("projects", board.projects, project_extra(board)),
        "requirements": shape_rows("requirements", board.requirements),
        "plans": shape_rows("plans", board.plans),
        "issues": shape_rows("issues", board.issues),
        "docs": shape_rows("docs", board.docs),
        "goal_progress": out["goal_progress"],
        "project_progress": out["project_progress"],
        "requirement_progress": out["requirement_progress"],
        "recent_changes": out["recent_changes"],
        "brief_facts": out["brief"]["facts"],
    }


def blank_output(generated_at):
    """Every section of the output, empty, in order."""
    out = {}
    for section in OUTPUT_SECTIONS:
        out[section] = []
    out["generated_at"] = generated_at
    out["brief"] = {"facts": []}
    out["recent_changes_truncated"] = False
    out["breaches"] = {}
    out["ok"] = True
    out["rows"] = {"goals": [], "projects": [], "requirements": [], "plans": [], "issues": [],
                   "docs": [], "goal_progress": [], "project_progress": [], "requirement_progress": [],
                   "recent_changes": [], "brief_facts": []}
    return out


def build_output(data):
    """Work out every section from the input."""
    moment, generated_at = run_time(data)
    board = read_board(data, moment, generated_at)
    out = blank_output(generated_at)
    (out["plans_ready"], out["plans_blocked"], out["plans_running"],
     out["plans_stuck"]) = plan_lists(board)
    out.update(project_lists(board))
    out["goal_progress"], out["project_progress"], out["requirement_progress"] = progress_lists(board)
    (out["open_issues"], out["issues_without_fix"],
     out["issues_open_on_cancelled_work"]) = issue_lists(board)
    out["docs_current"] = docs_current(board)
    changes = recent_changes(board)
    out["recent_changes"] = changes[:RECENT_LIMIT]
    out["recent_changes_truncated"] = len(changes) > RECENT_LIMIT
    out["brief"] = {"facts": brief_facts(board, out, len(changes))}
    out["moves"] = compute_moves(board)
    out["breaches"], out["checked"], out["not_checked"], out["ok"] = run_checks(board)
    out["rows"] = build_rows(board, out)
    return out


def list_breaches():
    """The breach names and what is not checked, as data. The breaches are ordered by invariant id (the
    order of CHECKS: G1 to G10, C1.a, C1.b, C3.a), then by breach name."""
    order = {check_id: place for place, (check_id, _check) in enumerate(CHECKS)}
    entries = sorted(BREACHES, key=lambda entry: (order[entry["id"]], entry["breach"]))
    return {"breaches": [dict(entry) for entry in entries],
            "not_checked": [dict(entry) for entry in NOT_CHECKED]}


def render(result):
    return json.dumps(result, indent=2, ensure_ascii=False, sort_keys=False) + "\n"


def write_stdout(text):
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None:
        buffer.write(text.encode("utf-8"))
        buffer.flush()
    else:
        sys.stdout.write(text)


def read_stdin():
    buffer = getattr(sys.stdin, "buffer", None)
    if buffer is not None:
        try:
            return buffer.read().decode("utf-8")
        except UnicodeDecodeError as error:
            raise Refusal("the input is not UTF-8 text: %s" % str(error).replace("\n", " "))
    return sys.stdin.read()


def main(argv):
    try:
        if argv == ["--list-breaches"]:
            write_stdout(render(list_breaches()))
            return 0
        if argv:
            print(USAGE, file=sys.stderr)
            return 2
        try:
            data = load_input(read_stdin())
        except Refusal as refusal:
            print("linear_board: refused: %s" % refusal, file=sys.stderr)
            return 1
        write_stdout(render(build_output(data)))
        return 0
    except Exception as error:  # a bug: one line, never a traceback
        message = ("%s" % error).replace("\n", " ").replace("\r", " ")
        print("linear_board: internal error: %s: %s" % (type(error).__name__, message), file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
