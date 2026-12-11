# Board calls for the orchestrator, on Linear

**Contents**

  - The helper script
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

The same writes and reads as `board-sql.md` and `board-kumiai.md`, as `orca linear` commands and
Linear MCP tool calls, for `backend: linear`. Each heading here has the same name as the heading
there, so a step that says "see `board-sql.md` § *Close a review*" means this page's *Close a review*
on Linear. Two sections are added, *Roll up the status* and *Move comments*, because Linear has no
roll-up and no event feed of its own. A section that has no meaning on Linear keeps its heading and
says what Linear does instead.

**Load `guild:warehouse` and its `references/linear.md` first.** It has the config reader, the status
words, the comment grammar, the Guild record, the error table and every recipe. This page shows only
the orchestrator's calls and points at the recipe of `linear.md` section 4 by number and title. It
does not repeat the rules of `linear.md`.

What changes from SQL, in short:

- Unlike the SQL page, there is no hex and no `PRAGMA`. Free text is a plain string. An `orca linear`
  line follows the quoting rule of `linear.md` section 4 (layout, item 7): every free-text or
  configurable value in single quotes, a single quote inside a value written `'\''`, never a double
  quote, and a heredoc
  with a quoted word for a body.
- The key of a row is its Linear identifier (for example `ENG-123`). Read it from the result of the
  create call. There is no *Next id*.
- There is no transaction and no guarded move. Every write is **read, check, write, read back**
  (`linear.md` 3.6). A write that does not read back as written is reported, never repeated blind.
- Page every read until the cursor ends. A read that stopped at the first page is not the answer.
- A refusal is reported and never worked around. Linear refuses nothing of the guild's rules, so a
  rule the database enforced on the other backends is a check you make first. Each such check is
  written in the section where the rule applied, with the words "Linear will not refuse this: check it
  first".
- Who wrote a comment is the agent name at the start of its first line (`linear.md` 1.6, 3.2),
  because Linear writes every comment as the signed-in user. Every comment this page writes begins
  `guild:<kind> orchestrator <time>`. Only a `cancelled`, `reopened` or `closed` comment may begin
  `user` instead, where the user decided in the chat (`linear.md` 1.6). A `move` comment is always
  the orchestrator's.

**The tool split, and the one prefix, written once** (`linear.md` 0.2 and 0.3). An `orca linear ...`
command does everything Orca can do: issues, sub-issues, relations, labels on an issue, statuses of an
issue, comments on an issue, and every read of them. A Linear MCP tool is used only for what Orca cannot
do: Linear Projects, Initiatives, Documents, creating a label, and comments and status updates on a
Project or an Initiative. An MCP tool is never used for something Orca can do. One callable prefix is
used for every Linear MCP call of the run (`linear.md` 0.2) and prefixes are never mixed. The MCP tools
are shown here by their bare name.

`<team>` is the team key from `.guild/config.yaml`. `<now>` is the `generated_at` fact of the helper
script, or `date -u +%Y-%m-%dT%H:%M:%SZ`. A Linear identifier (for example `ENG-123`) takes the place of
`PLAN-014`: a prompt or a step of the skill that names `PLAN-014` or `PROJ-002` means the Linear
identifier of that row on Linear. A goal is an Initiative, named by its exact title.

On Linear a project always finishes into human review, as the Project status `In Review`: there is no
finish-as fact and no close-as fact, so none of the two-way text of the Kumiai page is copied here
(§ *Close the documentation*). There is no label for it. An issue is always closed with a reason: a
reason comment first, then the status Canceled (§ *Close or reopen an issue*).

The MCP argument names and the Project and Initiative status words, the Project status In Review
included, follow `linear.md` 0.3 and 0.5. The run of 2026-12-10 settled the argument names and the
Project status `In Review`; a second run settled the Project statuses Planned, Completed and Canceled
and the five Initiative statuses.

### The helper script

Linear has no views. Every board read of the flow goes through one helper script, and a step reads
its output and never works a rule out from the rows by hand (`linear.md` 1.8). The script makes no
call and writes nothing. The call is written here once, and each section says only which output field
it reads.

```sh
rows=$(mktemp)
# write the one input document of linear.md 1.8 to "$rows"
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/linear_board.py" < "$rows"
rm -f "$rows"
```

- **The input** is one JSON document on standard input. Fetch its rows with the recipe 4.22 *Daily
  reads* of `linear.md` and follow every cursor to its end. Orca reads the issues, the sub-issues,
  their relations, comments, labels and states. The MCP tools read only the Projects, the Initiatives,
  the Documents and their comments. Check-the-board needs the validate read of the same recipe.
- **The output** is one JSON document on standard output.
- **The exit codes** are the script header's: 0 a result, 1 a refusal (the input is empty, not JSON, or
  has a row that cannot be read), 2 a usage error, 3 a bug in the script.
- **A non-zero exit, or an output that is not JSON, stops the step.** Show the script's message. Never
  fall back to a hand-made answer.
- **The script is not found, or `python3` is missing:** stop with a message that names the file or the
  program.
- **A fetch cut by a rate limit:** stop and report it in the words of the error table of `linear.md`
  0.4 (wait 30 seconds, retry the same call at most twice, then report it). A half-fetched document is
  never piped in.
- **Two readings that disagree** because a builder wrote between them: read again before you act on a
  roll-up or an approval.
- **A reading is never kept in a file under `.guild/`.** `mktemp` makes the scratch file outside the
  repository, and it is deleted after the run.
- **Project comments (a known limit, `linear.md` section 5).** The script tells a Project that
  waits for human review by its Project status `In Review` alone, with no comment. It tells a Project the
  owner sent back by its newest move comment and by the owner's `Send back:` comment, so those comments must
  be in its input. So before you apply any roll-up move, add the comments of every Project that is In
  Progress and whose Guild record has `reviewed_at` to the input, and run the script again. The validate
  read has them already.

```json
list_comments {"projectId": "<project>", "orderBy": "createdAt"}
```

The output fields this page reads, names only (a change to the script's output is one edit here):

| Reads | Fields |
|---|---|
| plans | `plans_ready`, `plans_blocked`, `plans_running`, `plans_stuck` |
| writing what is missing | `goals_without_projects`, `projects_without_requirements`, `requirements_without_plans`, `plans_without_capabilities`, `projects_to_propose` |
| the project steps | `projects_proposed`, `projects_ready`, `projects_to_review`, `projects_to_document` |
| human review | `projects_for_human_review`, `projects_sent_back` |
| goals and progress | `goals_complete`, `goal_progress`, `project_progress`, `requirement_progress` |
| issues | `open_issues`, `issues_without_fix`, `issues_open_on_cancelled_work` |
| the library | `docs_current` |
| the numbers | `brief` (its `facts`), `generated_at` |
| what moved | `recent_changes`, `recent_changes_truncated` |
| the roll-up | `moves` |
| the checks | `breaches`, `checked`, `not_checked`, `ok` |
| the rows as read | `rows`, with the lists `rows.goals`, `rows.projects`, `rows.requirements`, `rows.plans`, `rows.issues` and `rows.docs` |


---

## Roll up the status

On Kumiai and on the local board a trigger moves a requirement, a project and a goal when a plan
moves. Linear has none (`linear.md` 1.4), so **the helper script lists the moves, the orchestrator
applies them, and nobody else does** (`linear.md` 3.7 *Status roll-up: who rolls up, and applying the
moves*). The script prints them in `moves`, each as `{row, level, from, to}` in guild words (§ *The
helper script*).

**Who.** Only the orchestrator. A builder, a strategist, a reviewer and every other agent never roll up.
A builder's own claim and finish move only its plan. The requirement, the project and the goal move
when the orchestrator next applies the moves, so Linear may lag by one step during a long build. That
is expected.

**When, and only then:**

1. after every recorded result (Step 4.4);
2. at recovery (Step 1.3), after the owner's Send backs are settled (§ *After a Send back*);
3. when Step 4.6 looks again;
4. after the review is closed (§ *Close a review*);
5. after the documentation is closed (§ *Close the documentation*);
6. once in Wrap up (Step 8), before the `last-checkin` stamp.

A cancel is a recorded result, so it is point 1 and there is no seventh point. A reopen waits for the next
of these points. No other step applies a move.

**How a move is applied.** For each entry, in the order the script printed it:

1. **Read the row** by its level.
2. **Check** that its status, read as a guild word (the reverse table of `linear.md` 0.5), is the
   `from` of the move. This is the Linear form of a guarded move, and it replaces rule 7 of the
   check-in skill, "guard every write and read what it returns": on the other backends the guard is
   `expect_status` or a `RETURNING` clause, and on Linear it is this read and check.
3. **Write** the status of `to`.
4. **Read the row back** and check that its status is `to`.
5. **Write the move comment** (§ *Move comments*), the last write of the move.

A requirement is read and written with Orca. A Linear Project and an Initiative are read and written
with the MCP tools:

```bash
orca linear issue <REQ> --json
```

```bash
orca linear status set <REQ> --to '<status_done>' --json
```

```json
get_project {"query": "<project>"}
```

```json
save_project {"id": "<project>", "state": "Completed"}
```

```json
get_initiative {"query": "<initiative>"}
```

```json
save_initiative {"id": "<initiative>", "status": "Completed"}
```

The status words are the forward tables of `linear.md` 0.5. A requirement uses the team's names
(`<status_todo>`, `<status_in_progress>`, `<status_done>`). A Project uses `In Progress` and
`Completed`; the roll-up never writes `In Review` (§ *Close the documentation*). An Initiative uses
`Active` and `Completed`.

- **A row whose status is not `from`** was moved by someone else. Drop the move, read the row again,
  run the script again and go on with the new answer. A move applied twice by two sessions is dropped
  by the second one for this same reason.
- **Order.** Bottom to top, as the script lists them: requirement, then project, then goal. Run the
  script again after the list is applied, until it prints no move. A move that is listed again after it
  was applied is reported and is never applied a third time.
- **A move the script does not list is never made.** The orchestrator never decides by itself that a
  requirement or a project is done.
- **A cancelled row is never rolled up and never finishes a parent by itself.** The script prints no cancel move and no
  move onto a cancelled row, and a cancelled child does not close its parent unless another child is
  done. Never apply a move onto a cancelled row.
- **A project in the Project status `In Review`, or one that matches the Send back rule**
  (§ *After a Send back*), is never moved by the roll-up: not into `In Review`, not out of it, and not to
  Completed. The script lists no move for it. A move that is listed for such a project anyway is skipped
  and reported.
- **A status the script names that the team lacks** (the team renamed it): stop, name the status and
  the config key that holds its name the way the setup message of Step 1.1 does, and write nothing.

---

## Move comments

Kumiai writes an event for every move. Linear has no event feed (`linear.md` 1.4), so **every status
move the orchestrator makes or applies writes one move comment on the row it moved** (`linear.md` 4.19
*Move comments (the event feed)*). The line is the grammar of `linear.md` 1.6:

```text
guild:move orchestrator <time> <from> -> <to> <reason>
```

`<from>` and `<to>` are guild status words (`open`, `in-progress`, `done`, `cancelled`, `draft`,
`proposed`, `approved`, `for-human-review`, `wontfix`), never the Linear names. `for-human-review` is the
guild word of the Project status `In Review`. The reason is short and
optional: the roll-up cause, or what the user decided. The agent in the line is `orchestrator`, because
only the orchestrator writes a move comment. **A move comment is never signed `user`.** When the user
decided in the chat, the reason says so (`user approved`, `user dropped it`). The time is the clock of
`linear.md` 3.2, read once for the call.

**Which moves have one:** propose, approve, request changes, the start of a run (the Project moving to
In Progress), the reset of a plan, the requirement stop, every roll-up move, the documentation closed
(into human review), reopen for fixes, cancel, the reopen of cancelled work, closing or reopening an
issue, and closing a goal. The review closed has no status move: its one comment is the `reviewed`
comment of recipe 4.13 (§ *Close a review*). A builder's claim, log and finish are not moves of the
orchestrator and have their own kinds.

**The calls.** A Linear Project and an Initiative are commented with the MCP tool. An issue and a
sub-issue are commented with Orca:

```json
save_comment {"projectId": "<project>", "body": "guild:move orchestrator <time> approved -> in-progress"}
```

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:move orchestrator <time> open -> in-progress"}
```

```bash
orca linear comment add <REQ> --body-file - --write-id <uuid> --json <<'BODY'
guild:move orchestrator <time> in-progress -> done
BODY
```

- **The move comment is the last write of its step.** The status is written, read back, and only then
  commented.
- **A comment write is not idempotent.** Before you write a second one, read the newest `move` comment
  of the row. If the same text is there, the move was recorded: do not write it again.
- **The format is exact.** The script's list of recent changes and the stop check of a shift read these
  comments. A project that moves to In Progress always carries its `approved -> in-progress` comment,
  because a shift counts the projects it started from it.
- **The comment cannot be written after the status was.** Report it, write the comment once on the next
  step, and never move the row again.
- **A move without its comment.** The script has no check for it. Keep the list of the moves you made
  or applied in this session, and at the end of Wrap up read the newest `move` comment of each row on
  the list. A comment missing for a move made in this session is written then, and reported. A row
  moved in an earlier session, or by a person in Linear, that has no comment is only reported: a
  status that a person moved by hand shows in the changes only by its updated time (`linear.md` 4.19).

---

## Set up and report (Steps 1.1 to 1.4)

**Connect and check** (Step 1.1), once per session. It is the **On `backend: linear`** branch of Step
1.1 in the check-in skill: the checks, the labels and the first config. The setup script
(`linear-setup-check.py`) and `linear.md` section 0.6 hold the messages for what is missing, and the
skill shows them. They are not repeated here, and a shift points at them too. There is no schema and no
schema version on Linear, and the contract gate belongs to the Kumiai page. Use one tool prefix for the
run (§ the introduction).

**Recover a run left behind** (Step 1.3). **First, the lost move comment into review.** For each row of
`projects_for_human_review`, read the Project comments (the *One row* read of recipe 4.22). When the
newest `move` comment is not the `done -> for-human-review` one, the project lost only its comments: write
the missing `done -> for-human-review` move comment, and the `documented` comment when that is missing
too, and nothing else. Never write a comment twice. The comment lines are in § *Close the documentation*,
and recipe 4.14 states the rule. This check goes first because a lost move comment hides a later Send
back: the script reads the newest `move` comment, and without the move into review it cannot match one.
**Then** the projects the owner sent back (the rows of `projects_sent_back`) are found, before any
roll-up is applied: § *After a Send back*. Then read the running plans from the helper script (§ *The helper script*), with the daily read of recipe 4.22.
The rows of `plans_running` have `id`, `claimed_by`, `since` and `minutes`. For each plan read its
comments once, as the *One row* read of recipe 4.22 *Daily reads* says:

```bash
orca linear issue <PLAN> --comments --json
```

- **No `log` comment after its `claim` comment:** it never really started. Reset it, § *Reset a
  plan*.
- **The newest comment of the builder reports done or failed** (a `finish` or a `failed` comment):
  record it with Step 4.4. Do not run it again.
- **Anything else:** the project continues in Step 4. Give the builder the RESUMED line.

Plans that are Done stay Done. Then apply the roll-up once, § *Roll up the status*, after the Send
backs are settled.

**Report** (Step 1.4). Fetch with recipe 4.22 *Daily reads*, run the script, and read these output
fields:

| Tell the user | Field |
|---|---|
| the numbers, and cancelled work | `brief` (`facts`, with `goals_open`, `work_cancelled` and `changes_since_checkin`) |
| how far each goal is | `goal_progress` |
| open issues | `open_issues` |
| stuck plans | `plans_stuck` |
| what moved since the last check-in | `recent_changes` (and `recent_changes_truncated`) |
| projects waiting for human review | `projects_for_human_review`: its `waiting_since` and `pull_request_url` |
| projects the owner sent back | `projects_sent_back` |
| issues filed on cancelled work | `issues_open_on_cancelled_work` |

Report in the four or five lines of the skill, not as rows. A project that waits for human review is
named with the date it began to wait and its pull request address when the record has one. It waits for
its owner: offer nothing that clears it (§ *After a Send back*). A project or plan that depends on it is
blocked by it, and the report names its status as "waiting for human review". It is the Project status
`In Review`, which was seen on 2026-12-10.

**Issues filed on cancelled work.** Linear closes none. Close each row of
`issues_open_on_cancelled_work` with the close of § *Close or reopen an issue*, with a reason such as
`ENG-14 is cancelled: the issue was filed on cancelled work`, and say it in one line of the report. A
shift does the same without asking (§ *Shift*).

**The last check-in** is a comment on the Initiative, one for each person, and nothing is kept in
`.guild/` (recipe 4.20 *Last check-in*). Read it at the start and write it last, in § *Wrap up (Step
8)*:

```json
list_initiatives {"cursor": "<cursor>"}
```

```json
get_user {"query": "me"}
```

```json
list_comments {"initiativeId": "<initiative>", "orderBy": "createdAt", "cursor": "<cursor>"}
```

Keep the guild comments of the kind `fact:last-checkin` whose agent is `orchestrator` and whose author is
the signed-in user, take the newest by the rule of `linear.md` 1.6 and page to the end. Pass its time to
the script as `last_checkin`. No such comment, or one the script cannot read, is a first check-in: read
everything. A time later than the `generated_at` of the script is not used, and the report says so.
`get_user` is the one read of the recipe that the owner has not yet confirmed (`linear.md` 0.3): when
the signed-in user cannot be told, stop and ask the user, never guess.

---

## Define (Step 2)

Fetch with recipe 4.22 *Daily reads*, pipe the rows to the script (§ *The helper script*), and read
these output fields:

| What is missing | Field |
|---|---|
| a goal's projects | `goals_without_projects` |
| a project's requirements | `projects_without_requirements` |
| a requirement's plans | `requirements_without_plans` |
| a plan's capability label | `plans_without_capabilities` |
| ready to propose (Step 2.1) | `projects_to_propose` |

Repeat Step 2 until the first four fields are empty. Each agent writes with the calls of its recipe
(`linear.md` 4.1 to 4.8) and § *Read back* shows how to read what it wrote. The prompts of the agents
are in `references/dispatch-prompts.md`.

---

## Read back

After an agent reports, before you believe it. This is the daily-reads recipe of `linear.md`
(4.22 *Daily reads*), narrowed to what the agent wrote. The Projects of a goal come from MCP, because
Orca has no Project read that carries the Guild record. The requirements, the plan sub-issues, their
labels and their blocked-by relations come from Orca:

```json
list_projects {"initiative": "<initiative>"}
```

```bash
orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json
```

```bash
orca linear issue <PLAN> --comments --relations --json
```

The first call lists the Projects of one goal (follow its cursor). The second lists the requirements
and the plan sub-issues of one Project, with their labels (follow its cursor with `--cursor`). The
third reads one plan with its blocked-by relations and its comments. A plan is a sub-issue of its
requirement, so its parent says which requirement it is under.

---

## Project card

What Step 3 shows for one proposed project. **Linear will not refuse this: check it first.** Show a
card only for a project that is proposed: its status is Backlog and it carries the label `proposed`.
Read the Project and its goal with the MCP tools, and the requirements and plans with Orca:

```json
get_project {"query": "<project>"}
```

```json
get_initiative {"query": "<initiative>"}
```

```bash
orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json
```

```bash
orca linear issue <REQ> --json
```

```bash
orca linear list-issues --parent-id <REQ> --limit 100 --json
```

```bash
orca linear issue <PLAN> --relations --json
```

```bash
orca linear list-issues --team '<team>' --project '<project>' --label '<label_source_requirement>' --limit 100 --json
```

These are the one-row reads of recipe 4.22 *Daily reads*, and the lists that choose the project come from
the helper script (§ *The helper script*). The first two read the project (its body and its Guild
record, with `depends_on`) and its goal. The
third lists its requirements, plans and guild issues (follow its cursor). The fourth reads one
requirement with its acceptance criteria. The fifth lists the plans of that requirement, and the sixth
reads one plan with its blocked-by relations. The last lists the issues with the source label
`requirement`, whatever their status.

Show:

- the project and its goal (the Initiative);
- every requirement with its acceptance criteria;
- every plan in one line: its capability labels (the words after the prefix `label_capability_prefix`),
  its files (the `files:` header line), what it is blocked by, and the roster agent that would run it
  (`roster.py --covers` with those capability words);
- the open issues with the source label `requirement` **first** when the project came back from a stopped
  run (`stop_issues` of `projects_proposed`, § *The helper script*): which requirement a builder found
  wrong, and why.

Show only the first paragraph of each plan body on the card, after its `files:` header line and its title.

---

## Propose, approve, send back

### Propose (Step 2.1)

The projects to propose are the rows of `projects_to_propose` (§ *Define (Step 2)*). The roster check
of the skill is unchanged. A fully written project is proposed by recipe 4.3 *Propose*: its status stays
Backlog and the label `proposed` is added. **Linear will not refuse this: check it first.** A project
whose requirement has no plan, or whose plan has no capability label, is never proposed: the script
does not list it, and nothing is written for it. Read the project, check that its status is Backlog and
that it does not carry the label `proposed` yet, then write, read back, and write the move comment:

```json
get_project {"query": "<project>"}
```

```json
save_project {"id": "<project>", "state": "Backlog", "labels": ["<labels read>", "<label_project_proposed>"]}
```

```text
guild:move orchestrator <time> draft -> proposed
```

The move comment is written as § *Move comments* says. A project that is not a draft is reported and
left alone.

### Approve (Step 3)

**The user's yes is the trigger, and nothing is written to Linear before it.** Ask the question in the
chat (`AskUserQuestion`, one question for each project, up to four to a call) with the four answers of
the skill: Approve, Request changes, Drop it, Not now. There is no approval for a single plan.

**Linear will not refuse this: check it first.** An approval needs a project that is proposed: read it
(`get_project`) and check that its status is Backlog, that it carries the label `proposed`, and that its
record has no `approved_by` and no `approved_at`. Anything else is not approved here: report what you
read. (Recipe 4.4 *Approve* has the guard and the two half states that continue.)

**Approve** writes three things, in this order (recipe 4.4 *Approve*). Read the project back after each of
the first two and check what you wrote:

1. **The Guild record** gets `approved_by: user`, `approved_at: <now>` and `shape: <shape>` (`single`
   unless the orchestrator chose another). The whole description is rewritten, the record block alone
   changes, and every other line of the record and the text above it stay as they are (`linear.md`
   1.5):

   ```json
   save_project {"id": "<project>", "description": "<description with approved_by, approved_at and shape set>"}
   ```

2. **The status** becomes Planned and the label `proposed` is taken off. Send the labels you read
   without it:

   ```json
   save_project {"id": "<project>", "state": "Planned", "labels": ["<labels read, without proposed>"]}
   ```

3. **The comments**, which are the last writes: the approval comment of the kind `approved`, whose
   second line reads "Approved by user, <time>", and then the move comment:

   ```json
   save_comment {"projectId": "<project>", "body": "guild:approved orchestrator <time> user\nApproved by user, <time>"}
   ```

   ```json
   save_comment {"projectId": "<project>", "body": "guild:move orchestrator <time> proposed -> approved"}
   ```

**A write that failed in the middle is finished, never repeated.** Read the project and write only what
is missing, from the first missing step. The user is not asked again, and the record is not cleared:

- Backlog with the label `proposed` and a record that already holds `approved_by` and `approved_at`: this
  is the half of an approval. The run stopped after step 1. Continue at step 2. The user is not asked
  again.
- Planned, with the record set and no approval comment: write the comments only.
- **Planned or In Progress with `approved_by` empty is never a half approval.** It is a half-finished
  requirement stop that died after its first write, and the script reports it as
  `approved-without-who-or-when`. Do not approve it: finish the stop with § *Requirement stop* (recipe 4.5
  names this state). The same holds for a Backlog project with the label `proposed`, `approved_by` empty
  and a plan still In Progress: it is a stop that died after its second write. If you cannot tell which
  requirement stopped it (no `stopped` comment, no builder report), report it to the user and write
  nothing. Never write an approval on a guess.

**Then close the stop issues as Done.** The owner's approval answers them. Close each open issue of the
project with the source label `requirement` as **Done** with the reason `user approved`, one by one, as
recipe 4.12 *Fix plans, closing and reopening an issue* shows. This is not § *Close or reopen an issue*,
which writes Canceled (`wontfix`). Read the issue and check that it is Todo or In Progress, set it to
Done, and write the move comment last. A Done issue needs a reference, and the reference is the words
`user approved` after the two status words of the move comment:

```bash
orca linear issue <ISSUE> --json
```

```bash
orca linear status set <ISSUE> --to '<status_done>' --json
```

```bash
orca linear comment add <ISSUE> --body-file - --write-id <uuid> --json <<'BODY'
guild:move orchestrator <time> open -> done user approved
BODY
```

Use `in-progress -> done user approved` for an issue that was In Progress. The move comment is signed
`orchestrator`, and the user's decision is its reason.

**Request changes** (also when the user types changes in "Other"). Send the words to the agent that
owns the part: the project-manager for requirements, the strategist for plans. Move the project back to
Backlog and take the label `proposed` off, then write the move comment, and let Step 2 write it again.
Read the project first and check that it is proposed:

```json
save_project {"id": "<project>", "state": "Backlog", "labels": ["<labels read, without proposed>"]}
```

```text
guild:move orchestrator <time> proposed -> draft user asked for changes
```

The approval fields in the record are cleared only when an approved project is stopped
(§ *Requirement stop*). Request changes on a project that was never approved never touches them.

**Drop it** cancels the project with the reason the user gives (§ *Cancel work*). **Not now** leaves it
proposed.

**A person edited the description** while the check-in ran: the record block is found by its fence
(`linear.md` 1.5) and rewritten alone, and every other line of the description is kept.

**Only a check-in (the user) or a shift writes `approved_by` and `approved_at`.** A builder, a
strategist, a project-manager, a reviewer and every other agent never do; the header of
`references/dispatch-prompts.md` says it to them.

**In a shift** the same three writes are made with `approved_by: orchestrator`, under the four rules of
`guild:shift` Step 2, which are not copied here. Its rule 1, that the project never stopped, reads the
issues of the project with the source label `requirement`, whatever their status. The script's
`stop_issues` counts only the open ones, so read the label:

```bash
orca linear list-issues --team '<team>' --project '<project>' --label '<label_source_requirement>' --limit 1 --json
```

An empty answer passes.

**The shape** is recorded at approval (`single` unless the orchestrator chose another). A later change is
one write of the `shape` line of the record (§ *Start a run*).

---

## Start a run

**Linear will not refuse this: check it first.** No builder is started for a project that is not
approved (Planned) or running (In Progress), or that is in the Project status `In Review`. Read the
project, and check its status and that its record has `approved_by`:

```json
get_project {"query": "<project>"}
```

A project that waits for human review is frozen (§ *Close the documentation*, waiting for human
review): nothing is written under it.

The projects to build are the rows of `projects_ready` and the plans to build are the rows of
`plans_ready` (§ *The helper script*). Build one project at a time, in the order the field returns
them. The shape table, the limit of four builders at once and the roster pick of Steps 4.1 to 4.3 are
the skill's and are not repeated or changed here. The dependencies between plans are their blocked-by
relations:

```bash
orca linear issue <PLAN> --relations --json
```

**Record the shape when you start** (recipe 4.6 *Shape of a run*). It is one field of the Guild record.
Write it only when it differs from the one the approval wrote (`single`). Read the project first and
rewrite the record alone, as § *Propose, approve, send back* says:

```json
save_project {"id": "<project>", "description": "<description with the shape line set>"}
```

Read the project back and check the record. The status does not change here: the project moves to In
Progress when the first plan is claimed, by the roll-up (§ *Roll up the status*), with its move comment.
In the parallel shape give each builder its own agent name: a claim carries no run id, so two builders
that share a name cannot be told apart (`linear.md` 4.9, the one limit left).

**Record each result** (Step 4.4). Read the board, not the report. Read the plan sub-issues of the
project and their comments:

```bash
orca linear list-issues --parent-id <REQ> --limit 100 --json
```

```bash
orca linear issue <PLAN> --comments --json
```

| The builder reported | Your move |
|---|---|
| **DONE** | Check that each assigned plan is Done. One that is not counts as failed. Then apply the roll-up (§ *Roll up the status*). |
| **FAILED** | § *File an issue*. **The plan stays In Progress** and shows in `plans_stuck`. Other builders keep going. |
| **STOPPED — REQUIREMENT** | § *Requirement stop*. |
| **NEEDS INPUT:** | The same rules as the skill: a check-in relays it, a shift treats it as failed. |

A stuck plan whose issue is resolved is set back to Todo once, § *Reset a plan*. Linear has no recipe for
the orchestrator to finish a plan: a plan that the fix already covers is finished by a builder with the
finish of recipe 4.9, never by you. Builders file the `discovered` issues of their own recipe, and you do
nothing with those here.

**After each result, look again** (Step 4.6): read `plans_ready`, `projects_to_review` and
`projects_to_document` from a new run of the script, then apply the roll-up. New ready plans in a running
project go to a builder (Step 4.2), a project to review goes to Step 5, a project to document goes to
Step 6.

---

## Reset a plan

A plan nobody is running goes back to Todo. **Only a plan that is In Progress**, and never while an
agent runs it. **Linear will not refuse this: check it first.** A project that waits for human review is
frozen (§ *Close the documentation*, waiting for human review): nothing is written under it. Read the
project and check that its status is not `In Review`. Read the plan and check its status too (recipe 4.10
*A failed plan and a retry*):

```bash
orca linear issue <PLAN> --comments --json
```

Then write, in this order: the reset comment, the status, and the move comment. A reset has no kind of
its own in the grammar, so it is a `release` comment that begins `reset:` (a known limit,
`linear.md` section 5). It ends every claim before it, so the script reads the builder of the plan from the
newest claim that no later reset ended:

```bash
orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
guild:release orchestrator <time> reset: <why the plan runs again>
BODY
```

```bash
orca linear status set <PLAN> --to '<status_todo>' --json
```

```bash
orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
guild:move orchestrator <time> in-progress -> open
BODY
```

The comment comes before the status, so a stop between the two leaves a plan that is still In Progress
with a released claim, and a repeat finishes it.

- **A claim comment on a plan that is Todo** (the builder stopped between its two writes): the script
  reports `plan-open-with-claim`. Write the `release` comment only, because the status is already Todo
  and nothing moved. Say it in the report.
- **Two builders claimed one plan** (Linear has no compare-and-set): the earliest live claim wins (the tie
  rule of recipe 4.9 *Claim, log, finish: the builder's own calls*). Record which claim is the earliest.
  Reset the plan only when neither agent is running, and say so in the report.

---

## File an issue

When a plan fails. The agent's reason goes in the body, and `found_by` is the agent that failed (its name
is `claimed_by` in `plans_running` or in the claim comment).
**Linear will not refuse this: check it first.** The plan must be a plan of this project: read it and
check its Linear Project and its parent requirement. A link to a plan of another project is accepted by
Linear and is wrong. A project that waits for human review is frozen (§ *Close the documentation*,
waiting for human review): nothing is written under it.

```bash
orca linear issue <PLAN> --comments --json
```

The source is exactly one label of `execution`, `requirement`, `discovered`, `review` and `user`
(recipe 4.11 *Issues by source*). A step that needs the source reads the label, never the title. The
severity is written as the Linear priority and as the severity label of the same recipe. Write, in this
order, the `failed` comment on the plan (recipe 4.10), then look for the issue by its title and create it
only when it is not there, then link it:

```bash
orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
guild:failed orchestrator <time> <short reason>
BODY
```

```bash
orca linear create --team '<team>' --project '<project>' --title '<PLAN> failed: <short reason>' --body-file - --priority <priority> --label '<label_review_finding>' --label '<label_source_execution>' --label '<label_severity_major>' --state '<status_todo>' --write-id <uuid> --json <<'BODY'
requirement: <REQ>
plan: <PLAN>
found_by: <claimed_by or unknown>

<the agent report>
BODY
```

```bash
orca linear relation add <ISSUE> --related <PLAN> --type related --json
```

The key of the issue is the identifier in the result of the create call. The script lists the plan in
`plans_stuck` for as long as the issue is open and names the plan.

---

## Requirement stop

Linear has no stop call (the one-call stop belongs to Kumiai), so the orchestrator does it by hand, in
the order of recipe 4.5 *Stop on a wrong requirement*. A builder does not file the `requirement` issue
itself: it reports the requirement key, a title and the reason, and you file the issue.

**Linear will not refuse this: check it first.** Stop only a project that is Planned or In Progress and
that is not in the Project status `In Review`, which is the freeze of § *Close the documentation*.
Read it (recipe 4.5):

```json
get_project {"query": "<project>"}
```

The project is in one of three states. The first is a stop that has not begun. The other two are a stop
that an earlier run began and did not finish, and each one continues instead of stopping. Recipe 4.5 names
them, and they are not copied here:

- **Planned or In Progress, and `approved_by` set.** Start at write 1.
- **Planned or In Progress, `approved_by` empty, and no `stopped` comment for this requirement yet.** The
  run stopped after write 1. Continue at write 2.
- **Backlog with the label `proposed`, `approved_by` empty, and a plan still In Progress, or the
  `stopped` comment or its move comment not written yet.** The run stopped after write 2, or later and
  before the end of write 5. Continue at write 3.

In the two continue states read the comments of the Project too, and compare the requirement key of the
newest `stopped` comment (recipe 4.5):

```json
list_comments {"projectId": "<project>", "orderBy": "createdAt"}
```

Any other state (a draft, a proposed project with no stop to finish, a finished project, one that waits
for human review) is not stopped here: report what you read and write nothing.

First, **tell every other builder of the project to stop** and wait for each to end. Then make the
writes, in this order:

1. **Clear `approved_by`, `approved_at` and `shape` in the Guild record, first.** This is the record write
   of § *Propose, approve, send back*, with the three fields left empty and every other line kept byte
   for byte. It goes first because it alone stops a new claim at once: the claim of recipe 4.9 needs
   `approved_by` (check (a)). Read the project back and check the empty fields:

   ```json
   save_project {"id": "<project>", "description": "<description with approved_by, approved_at and shape empty>"}
   ```

2. **Move the project back to Backlog with the label `proposed`.** Read the project back and check the
   status and the label:

   ```json
   save_project {"id": "<project>", "state": "Backlog", "labels": ["<labels read>", "<label_project_proposed>"]}
   ```

3. **Reset every plan of the project that is In Progress to Todo.** Plans that are Done stay Done. For
   each plan write what § *Reset a plan* says, with the reason `the run stopped on <REQ>`.
4. **File one issue for each wrong requirement** with the source label `requirement`, linked to the
   requirement, with the severity, `found_by` the builder and the reason in the body (recipe 4.11
   *Issues by source*). Look for it first, so that a repeat never files it twice. It stays open until the
   owner has answered it:

   ```bash
   orca linear create --team '<team>' --project '<project>' --title '<REQ> is wrong: <short reason>' --body-file - --priority <priority> --label '<label_review_finding>' --label '<label_source_requirement>' --label '<label_severity_major>' --state '<status_todo>' --write-id <uuid> --json <<'BODY'
   requirement: <REQ>
   found_by: <builder name>

   <why, from the builder report>
   BODY
   ```

   ```bash
   orca linear relation add <ISSUE> --related <REQ> --type related --json
   ```

5. **Write the comments on the project:** the `stopped` comment, and the move comment that names the
   requirement and says it stopped (§ *Move comments*). They are the last writes. Read the newest
   `stopped` comment first, and write only the one that is missing:

   ```json
   save_comment {"projectId": "<project>", "body": "guild:stopped orchestrator <time> <REQ> <why>"}
   ```

   ```json
   save_comment {"projectId": "<project>", "body": "guild:move orchestrator <time> in-progress -> proposed stopped: <REQ> is wrong"}
   ```

   Use `approved -> proposed` when no plan had started.

Then go to Step 3.

**Why this order.** The helper reads a project as approved only when the record and the status both say so,
and the claim of recipe 4.9 needs `approved_by`. So:

- **Write 1 comes first because it stops every new claim at once.** After it nothing reads the project
  as approved.
- **Write 2 comes second so that a crash never leaves a project that looks half approved.** If the status
  went first, a crash would leave Backlog, the label `proposed`, and `approved_by` and `approved_at` still
  set. That is exactly the half of an approval that § *Approve (Step 3)* finishes by moving the project to
  Planned without asking the owner again. With the record first, that state cannot happen.
- **Writes 3 to 5 come after.** A stop that dies there can leave plans to reset or a comment to write, but it
  can never let a claim start, and it never leaves a project that looks approved.

**What each crash leaves** (a stop that died halfway is finished by reading the project, every In Progress
plan, the issue and the comments, and writing only what is missing, `linear.md` 3.8):

- **After write 1:** Planned or In Progress with `approved_by` empty. The claim is refused, and the script
  reports `approved-without-who-or-when`. § *Approve (Step 3)* never takes it as a half approval.
- **After write 2:** Backlog, the label `proposed`, `approved_by` empty. § *Approve (Step 3)* does not take
  it as a half approval either, because that needs both stamps set. A plan that is still In Progress is a
  stop to finish before the project is approved again.
- **After write 3, 4 or the first comment of write 5:** the same state, with the plans reset, the issue
  filed or the `stopped` comment written. A repeat finds each of them done and writes only what is missing.
  The issue is what tells the owner of the stop, so it is written before the owner can be asked to approve
  again.

There is no event named `stopped` on Linear. The `stopped` comment and the move comment are the record. A
shift never approves a project that stopped: its rule 1 reads the issues with the label `requirement`
(§ *Propose, approve, send back*).

---

## Link a fix plan

The strategist writes the fix plan (kind `fix`) under a requirement of the issue's project.
**Linear will not refuse this: check it first.** Neither the requirement nor the project may be
Canceled, so read both before the plan is made (recipe 4.12 *Fix plans, closing and reopening an issue*).
A project that waits for human review is frozen (§ *Close the documentation*, waiting for human review):
nothing is written under it. A fix plan is never made under a project in the Project status `In Review`:

```bash
orca linear issue <REQ> --json
```

```json
get_project {"query": "<project>"}
```

Link the issue to the fix plan. Rewrite the description of the issue with the header line
`fix_plan: <FIXPLAN>` added in its place and every other header line kept, and add the relation. Both
keys are Linear identifiers:

```bash
orca linear save-issue <ISSUE> --body-file - --json <<'BODY'
requirement: <REQ>
plan: <PLAN>
fix_plan: <FIXPLAN>
found_by: <found by>

<the text of the issue, unchanged>
BODY
```

```bash
orca linear relation add <ISSUE> --related <FIXPLAN> --type related --json
```

Then read the issue, check that it is Todo, move it to In Progress and write the move comment
`open -> in-progress`:

```bash
orca linear issue <ISSUE> --json
```

```bash
orca linear status set <ISSUE> --to '<status_in_progress>' --json
```

One issue at a time. When the fix plan is Done, read the issue, check that it is In Progress and that the
fix plan is Done, move the issue to Done and write the move comment `in-progress -> done` (a Done issue
needs its fix plan link or a reference in the move comment):

```bash
orca linear status set <ISSUE> --to '<status_done>' --json
```

An issue the user wants to drop is closed with a reason: § *Close or reopen an issue*. Check-in only. The
issues of a fix plan are the rows of `open_issues` whose `fix_plan` is that plan.

---

## Review scope

The requirements of a finished project, each with the files of its Done plans. The project is a row of
`projects_to_review` (the helper script, § *The helper script*, recipe 4.22 *Daily reads*). Read the
requirements, and the plans under each of them, with Orca:

```bash
orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json
```

```bash
orca linear list-issues --parent-id <REQ> --limit 100 --json
```

```bash
orca linear issue <PLAN> --comments --json
```

The first lists the requirements and plans of the project (follow its cursor). The second lists the plans
of one requirement. The third reads one plan with its comments. A plan's files are its `files:` header
line, and its capabilities are its labels with the prefix `label_capability_prefix`. Join the files per
requirement in the caller, and keep the Done plans only.

For the reviewer split of Step 5.1, count the plans and the distinct capability labels of the project.
The choice between one reviewer and six lenses is the skill's and is unchanged.

**Reviewer independence.** **Linear will not refuse this: check it first.** The reviewer must have built
no plan of the project (recipe 4.13 *Record the review*, step 1). Before the review is recorded, read
the claim comments of every plan of the project (the third call above, for each plan) and look for a
`claim` comment whose agent is the reviewer name. A match means a stop: nothing is recorded, and a fresh
reviewer is spawned. With one reviewer for each lens, `reviewed_by` is `reviewer`. The script reports the
same fault as the breach `reviewer-built-a-plan` on the next read (§ *Check the board*).

---

## Filing the merged findings

One issue for each merged finding, with the source label `review`. `found_by` names every lens that
reported it, for example `reviewer:edge-cases+security`. The form is recipe 4.11 *Issues by source*:
the labels `review-finding` and `<label_source_review>`, one severity label, and the Linear priority of the
same severity. File and line go in the header lines of the body.

**Step 5.2 rule 2** (already filed) drops a finding that matches an open issue of the project. Compare the
finding with the rows of the helper's `open_issues` for the project, and with nothing else. Two findings with
one title in different places are both filed.

**The exact-title lookup is for the lost-response case only.** When a create call was cut and its answer was
lost, look for the issue by its exact title, the label `review-finding` and the same `file` and `line`, so the
create is never written twice (`linear.md` 3.5):

```bash
orca linear list-issues --team '<team>' --project '<project>' --label '<label_review_finding>' --limit 100 --json
```

Then create the issue and link it:

```bash
orca linear create --team '<team>' --project '<project>' --title '<title>' --body-file - --priority <priority> --label '<label_review_finding>' --label '<label_source_review>' --label '<label_severity_major>' --state '<status_todo>' --write-id <uuid> --json <<'BODY'
requirement: <REQ>
plan: <PLAN>
found_by: reviewer:edge-cases+security
file: src/lib/server/users.ts
line: 42

<why it is wrong and how to see it>
BODY
```

```bash
orca linear relation add <ISSUE> --related <REQ> --type related --json
```

```bash
orca linear relation add <ISSUE> --related <PLAN> --type related --json
```

**Linear will not refuse a requirement or a plan outside the project, and it is wrong.** Check that the
requirement and the plan the finding names belong to this project. One that does not is left out of the
header and of its link (a plan outside the project gets no second `relation add`), and the finding is
still filed. The key of the issue is the identifier in the result of the create call.

---

## Close a review

The review is recorded once the findings are filed (recipe 4.13 *Record the review*). The reviewer
writes nothing. First check the reviewer (§ *Review scope*). Then read the project:

```json
get_project {"query": "<project>"}
```

**Check** that its status is Completed and that its record has no `reviewed_at`. A project the owner sent
back is taken in first (§ *After a Send back*). `review_rounds` is read from the record, and a missing
value reads as 0. Then, in this order:

1. **One write of the record.** `reviewed_by`, `reviewed_at` and `review_rounds` plus one are set
   together. Every other field and the text above the record stay as they were:

   ```json
   save_project {"id": "<project>", "description": "<description with reviewed_by, reviewed_at and review_rounds set>"}
   ```

   Read the project back and check the three fields.

2. **The `reviewed` comment** on the project. It is the one comment of this step, because a review closed
   moves no status:

   ```json
   save_comment {"projectId": "<project>", "body": "guild:reviewed orchestrator <time> <reviewer> round <n>"}
   ```

3. **Apply the roll-up** (§ *Roll up the status*).

A stop between 1 and 2 is finished by reading the record and writing the comment only. The cap of two
rounds and Step 5.3 are the skill's and are unchanged.

---

## After a Send back

On Kumiai the owner ends a waiting project with two buttons and the board writes a `sent-back` event. On
Linear the owner works in Linear itself, and the guild reads what the owner did. A project waits for the
owner as the Project status `In Review` (§ *Close the documentation*, waiting for human review).
**`In Review` was seen on 2026-12-10.** **Mark done and Send back are the
owner's.** The guild never offers them and never makes them.

**What the owner does.**

- **Mark done:** the owner sets the Linear Project to Completed. The guild reads a Completed project that
  holds its three stamps as done and documented, leaves the stamps as they are, and writes nothing to it.
- **Send back:** the owner sets the Project to In Progress and writes a comment on the Linear Project that
  begins `Send back:` followed by the reason, 1 to 500 characters. `Send back:` is the one fixed word the
  owner must know. It is the owner's line, not a guild comment kind, and the guild never writes it.

**How the guild finds a Send back** (Step 1.3, before any roll-up). The script lists the projects in
`projects_sent_back`, and the check-in does not search by hand. A project is sent back and not yet
settled when all of these hold (the definition is the script's `is_sent_back`, and recipe 4.14, "Sent
back", states it):

1. its status is In Progress (a project in the status `In Review` is in `projects_for_human_review`,
   never here);
2. its record holds `reviewed_by` and `reviewed_at` (the closing write always sets `documented_at` with
   them, so it is there too);
3. its newest `move` comment is the move into human review, so the guild has not moved it since.

A project that never was in human review has no such move comment and never matches. Each row has `id`,
`goal`, `review_rounds`, `reviewed_at`, `moved_at` (when it began to wait), `reason`, `open_issues`,
`fix_plans` and `title`. Known limit (`linear.md` section 5): the script reads project comments only
when they are in its input, so read them for every Project In Progress with `reviewed_at` set (§ *The
helper script*) before the roll-up is applied, or the roll-up would move it to Completed. The roll-up
never moves a project that matches this rule while it waits to be settled.

**The reason.** Read the comments of the project:

```json
list_comments {"projectId": "<project>", "orderBy": "createdAt"}
```

The reason is the newest comment that begins `Send back:` and is newer than `moved_at`, the move into
human review, **and whose author is accepted**. If the owner wrote it twice, the newest wins and one issue
is filed. **The author check:** the helper does not look at the author, so you do. A comment is accepted
only when its author is a member of the team or the signed-in user. Read both:

```bash
orca linear team members --team '<team>' --json
```

```json
get_user {"query": "me"}
```

A `Send back:` comment from any other author is reported to the user as "not from the owner" and is not
used as the reason. The project is still sent back, because the status says so. When no accepted comment is
left, the reason is "no reason written": the check-in tells the user, and a shift files it the same way and
lists it for the owner. A reason longer than 500 characters is cut to 500 for the title line and kept whole
in the body.

**What the guild does once** (the Send back take-in of recipe 4.14, "Sent back"). **Linear will not refuse
this: check it first.** Read the project and check that it still matches the rule above, then write in
this order:

1. **File the reason as an issue** of the project with the source label `user`, titled
   `Sent back by the owner: <first line of the reason>`. Look first, so that nothing is filed twice: do not
   file it when an issue of the project with the source label `user` and the same body was created after
   `moved_at`. Look at every status: a Done one means this Send back was already answered (recipe 4.11
   *Issues by source*):

   ```bash
   orca linear list-issues --team '<team>' --project '<project>' --label '<label_source_user>' --limit 100 --json
   ```

   ```bash
   orca linear create --team '<team>' --project '<project>' --title 'Sent back by the owner: <first line of the reason>' --body-file - --priority <priority> --label '<label_review_finding>' --label '<label_source_user>' --label '<label_severity_major>' --state '<status_todo>' --write-id <uuid> --json <<'BODY'
   found_by: user

   <the whole reason>
   BODY
   ```

2. **Reset the requirement of each fix plan.** The fix plan itself is made in the fix round (Step 5.4,
   recipe 4.12). Read the requirement of each fix plan. When it is Done, set it back to Todo and write its
   move comment `done -> open`. Without this, the roll-up would list the project `in-progress -> done` again
   once the stamps are cleared, because its requirements are done:

   ```bash
   orca linear status set <REQ> --to '<status_todo>' --json
   ```

3. **Write the move comment** on the project, with the reason as its text (§ *Move comments*):

   ```json
   save_comment {"projectId": "<project>", "body": "guild:move orchestrator <time> for-human-review -> in-progress sent back by owner: <reason>"}
   ```

4. **Clear `reviewed_by`, `reviewed_at` and `documented_at`** in the record, last. `review_rounds` and the
   approval stay as they are. Read the project back and check the three fields:

   ```json
   save_project {"id": "<project>", "description": "<description with the three stamps cleared>"}
   ```

**Why this order.** Until write 3, the newest `move` comment is the move into review and the stamps are
held, so the project stays in `projects_sent_back` and the roll-up leaves it alone. Writes 1 and 2 are made
while it is still listed, so a stop in them is found again by the next session, and a repeat finds the
issue and files nothing twice. The requirement is reset before write 3, so that the roll-up never sees a
project with every requirement done and no live plan. The move comment comes before the record, because
the record is the write that takes the project out of the list: if it were cleared first, the project
would leave the list while the move comment was still unwritten, and no later session would find it.

**The fix plan and the cap.** The project stays in `projects_sent_back` until write 4, so no roll-up moves
it in between. Write 1 is made at once. The take-in never makes the fix plan: the strategist makes it
later, in the fix round. Writes 2 to 4 wait for the fix round of Step 5.4: with
`review_rounds` 0 or 1 the strategist makes the fix plan, and then writes 2 to 4 follow. With
`review_rounds` 2 there is no fix round, so writes 2 to 4 are not made: clearing the stamps with no live
fix plan would let the roll-up complete the project and its goal. The project stays listed, and the owner
sees every open issue and the reason (below).

A stop between write 3 and write 4 leaves an In Progress project that still holds its review stamps, with
its newest `move` out of review: the script reports the breach `reviewed-before-done`, which names the
half state. A repeat reads the project and writes only the record. A project that is **not** In Progress,
in particular one still in the status `In Review`, is never taken in. After write 4 the project is an
ordinary In Progress project with no review stamps and a live fix plan, and the script no longer lists it.

**Routing after it is settled** is Step 5.4, unchanged, and is not repeated here:

- `review_rounds` 0 or 1 and an open issue with no fix plan goes to the fix round: the requirement of each
  fix plan is reset by the requirement write above (the first write of § *Reopen for fixes*), because the project is already In Progress.
- Fix plans that already exist and are Todo or In Progress go to Step 4.
- `review_rounds` 2: no fix round and no third review. Put every open issue and the reason in front of
  the owner.

The fix round ends with new Documents, because the librarian always runs again (§ *Close the
documentation*), and the closing write sets the Project status `In Review` again. Never raise
`review_rounds` by hand and never close an issue to get past the cap.

**Edge cases.**

- **The owner moved the project to Canceled in Linear.** It is cancelled work. When it has no reason
  comment, ask the user for the reason in a check-in (a shift lists it for the owner) and write it as the
  `cancelled` comment of recipe 4.24 *Cancel work, with a reason*, without moving the project again.
- **The owner moved the project to Planned or Backlog instead of In Progress.** That is not a Send back:
  the script reports a breach (§ *Check the board*). Tell the user and change nothing.
- **The owner set In Progress by mistake and set `In Review` again before the guild looked.** The project
  matches no rule and its stamps are unchanged.
- **A shift** runs the same detection and the same filing, and never marks a waiting project done, sends
  it back or cancels it (§ *Shift (the calls of `guild:shift`)*).

---

## Reopen for fixes

**Only for a project that is Completed. Never with a project that waits for human review.**
**Linear will not refuse this: check it first.** Read the project and check that its status is Completed
and not `In Review`, which is the freeze of § *Close the documentation*:

```json
get_project {"query": "<project>"}
```

A project in any other state is reported and left alone, except an In Progress project that still holds the
review stamps and has a Todo requirement: that is a reopen that stopped after write 2, and a repeat resumes at write 3. A project the owner sent back is already In
Progress: its requirement reset is write 2 of § *After a Send back*, and nothing else is written here.

After the fix plans exist and are linked, which needs no approval (recipe 4.12 *Fix plans, closing and
reopening an issue*, the part on a project that is already Completed), write in this order, **before any
fix plan is claimed**, because the claim is refused while the project is Completed:

1. **The requirement of each fix plan goes back to Todo first.** It is written before the project, for the
   reason under *Why this order*:

   ```bash
   orca linear status set <REQ> --to '<status_todo>' --json
   ```

2. **The project goes back to In Progress.** Only the status is written, with the labels you read unchanged.
   Read the project first: when a repeat finds it already In Progress, skip this write.

   ```json
   save_project {"id": "<project>", "state": "In Progress", "labels": ["<labels read>"]}
   ```

   Read the project back and check the status.

3. **The record is cleared.** `reviewed_by`, `reviewed_at` and `documented_at` are cleared, and
   `review_rounds` is kept so that the next review knows it is the second. This write changes nothing else:

   ```json
   save_project {"id": "<project>", "description": "<description with the three stamps cleared>"}
   ```

   Read the project back and check the cleared stamps.

4. **The move comments, last:** `done -> open` on each requirement and `done -> in-progress` on the project
   (§ *Move comments*).

**Why this order.** The requirement goes first on purpose. (A stop after write 2 leaves an In Progress project that
still holds its stamps, with a Todo requirement: the roll-up lists no move for it, and the script reports the breach
`reviewed-before-done`. A repeat resumes at write 3.) A stop after write 1 leaves a Completed project that
still holds its review stamps, with a Todo requirement and an open fix plan. The roll-up lists no move for it,
because a project with a requirement that is not done is never finished, and the script reports the half state as
the breach `project-done-requirement-not-done`. A repeat reads the project, the requirements and the record, and
writes only what is missing. The other order is unsafe: a stop after the project moves to In Progress leaves an
In Progress project whose requirements are all Done, and the next roll-up finishes it again. No roll-up is applied
between the writes, and a repeat finishes the reopen first. The move comments come last, because a comment is not
written twice: a repeat reads the newest comment of its kind first (`linear.md` 3.5).

Known limit (`linear.md` section 5): for a project the owner sent back, reset the requirement of each
fix plan before the roll-up runs (write 2 of § *After a Send back*), or the roll-up would move the
project to Completed again.

---

## Close the documentation

A finished project is Completed until this step moves it to the Project status `In Review`, so that flip
is expected. The status mapping of GOAL-006 keeps the project out of Completed while it waits for its
owner. **The run of 2026-12-10 moved a Project to `In Review` and back.**

**Check the librarian's work first.** Only the orchestrator closes the documentation, never the librarian,
a builder or a reviewer. Read the Documents of this Linear Project (recipe 4.16 *Doc write*, and 4.22 for
paging). The title prefix holds the kind and the keywords, and links are in the text:

```json
list_documents {"project": "<project>"}
```

```json
get_document {"id": "<document>"}
```

No Document on this Linear Project (a Document on another Project does not count) means the
documentation did not happen: do not write `documented_at`, do not move the status, and report it.

**Skip the librarian only under the rule of § *Close the documentation* of the Kumiai page, which is not
copied here.** On Linear the clock of a Document is its updated time. Skip only when there is at least
one Document and every Document has an updated time at or after the `reviewed_at` of the project,
compared as times and not as text (an earlier closing was refused). Then close once more in this session.
A project the owner sent back always gets the librarian again. A Document the owner edited after the
librarian counts as current. The updated time of a Document is unconfirmed on Linear (the run of 2026-12-10 read no Document): when a
Document has none, run the librarian.

**The closing write** (recipe 4.14 *Record the documentation*, "Finished as `for-human-review`") is one
project write and then the comments, **in this order**:

1. **The status and the record together, in ONE write:** the Project status `In Review` (the configured
   name `status_project_in_review`) and the record with `documented_at: <now>` and, only when it is known
   and valid, `pull_request_url`. Every other field and the text above the record stay byte for byte. No
   label is sent and none is changed:

   ```json
   save_project {"id": "<project>", "state": "<status_project_in_review>", "description": "<description with documented_at and pull_request_url set>"}
   ```

   Read the project back and check the status and the record.

2. **The comments, last:** the `documented` comment with the titles of the Documents, then the move comment
   `done -> for-human-review` (§ *Move comments*):

   ```json
   save_comment {"projectId": "<project>", "body": "guild:documented orchestrator <time> <titles>"}
   ```

   ```json
   save_comment {"projectId": "<project>", "body": "guild:move orchestrator <time> done -> for-human-review"}
   ```

**Why one write.** A project that is Completed and has `documented_at` makes its goal complete, and the next
roll-up would list the close move of the goal. A project in `In Review` with no `documented_at` is unsound
(the breach `for-human-review-unsound`). One call that sets both leaves neither half state.

**A stop after write 1 leaves nothing half written.** The project reads `In Review` with `documented_at`
set, and the `documented` comment, the move comment or both are missing. A repeat reads the project and its
comments, makes no second project write, and writes only the comment that is missing. If the answer of the
write was lost, read the project first: when it already reads `In Review` with `documented_at` set, go on to
the comments.

**When the write is refused, or the status is unknown, stop.** Write nothing else, and never write another
status or a label in its place. Show the `in_review` message of `linear.md` 0.6, step g, word for word,
with the configured name in place of `In Review`. The words are held in the setup script and in 0.6, and
they are not copied on this page (the check-in skill shows them as message 7 of Step 1.1).

**`pull_request_url` only when it is known.** The owner gave it (in the project text or in a check-in
answer), or the record already holds one. It is sent only when it passes every part of this rule, and
the rule is the same as on Kumiai: an `https` address with a host, no space and no control character
anywhere, no `@` in the host, and at most 500 characters. An address that fails any part is left out,
and the report says "the pull request address was not used" and why (none known, not https, no host, too
long, a space, a control character, or an @ in the host). Never send it empty to clear it. Never invent,
build or guess an address, never fix one to make it pass, never open a pull request and never push.

**Any other refused or failed write** is reported in the error's words. There is no other way of stamping
`documented_at`: do not move the status another way.

**After success the project is "waiting for human review", never "done",** in the same session, and the
roll-up does not move it (§ *Roll up the status*). What waiting means, and what the owner does next, is in
§ *After a Send back*.

**Waiting for human review.** A project waits when its Project status is `In Review` and its record holds
`reviewed_by`, `reviewed_at` and `documented_at`. The check-in sets `In Review` only in the closing write
and never moves the project out of it. It never moves a waiting project to Completed or Canceled, except to
cancel it when the user says so in a check-in. It never touches the three stamps. A waiting project is
frozen: no plan or requirement is created or claimed under it, no plan is finished under it, and no
builder, strategist, reviewer or librarian is started for it. The roll-up never moves it. A goal that holds
it is not complete, and a project or plan that depends on it stays blocked. The report names its status
"waiting for human review". The owner has two ways out, both in Linear (§ *After a Send back*): Mark done
(the owner sets Completed) and Send back (the owner sets In Progress and writes a `Send back:` comment).
Every section that writes under a project says so in a sentence that points here.

**The changelog.** Append one line `- {project title} ({key}): {one sentence}` under `## [Unreleased]` of
`CHANGELOG.md` once for each project, and only when it is not already there. The key is the Linear
identifier of the project.

**A Document that replaces an old one:** the librarian writes both Documents, the new one and the
superseded mark on the old one, and the orchestrator writes nothing for it (recipe 4.18 *Supersede a doc*).
Linear has no supersede call, so it is text in the two Documents.

---

## Cancel work

Work that will not be built is cancelled with a reason, never renamed and never left open (recipe 4.24
*Cancel work, with a reason*). Only the orchestrator, or the user, cancels. A builder, a strategist or a
project-manager reports that work is not needed and cancels nothing. Linear has no cascade, so every row is
a separate write, top down.

**The reason is 1 to 500 characters after trimming. Check it first.** An empty reason, or one longer than
500 characters, is a stop: ask for a valid one and write nothing. The owner's reason is never cut. Only the
text this page builds itself (`<KEY> was cancelled: <reason>`) is cut to 500 characters.

**Cancel the highest row that is dropped, never plan by plan.** For every row, in this order: **the reason
comment first, then the status, then the move comment** (§ *Move comments*). The comment is the record that
the cancel was intended, so a stop after it is finished by reading the row again and writing only what is
missing. A row that is Done is never cancelled. A row that is already Canceled is skipped without failing,
which covers a child someone cancelled by hand before its parent.

A requirement or a plan, with Orca:

```bash
orca linear comment add <REQ> --body-file - --write-id <uuid> --json <<'BODY'
guild:cancelled orchestrator <time> <reason>
BODY
```

```bash
orca linear status set <REQ> --to '<status_canceled>' --json
```

A child cancelled with its parent writes `by <KEY>: <reason>`, where `<KEY>` is the row cancelled
directly (recipe 4.24). For example, a plan cancelled with its requirement `ENG-12`:

```text
guild:cancelled orchestrator <time> by ENG-12: the requirement was dropped
```

A project, with the MCP tools. **Read it first**, because a project that is proposed carries a label that
must go with the cancel (the script reads Canceled with a project label as a status no table knows). A
project that waits for human review has no label to remove: its status is `In Review`, and Canceled
replaces it.

```json
get_project {"query": "<project>"}
```

```json
save_comment {"projectId": "<project>", "body": "guild:cancelled orchestrator <time> <reason>"}
```

```json
save_project {"id": "<project>", "state": "Canceled", "labels": ["<labels read, without proposed>"]}
```

A goal is an Initiative, and an Initiative has no cancelled status. The goal is cancelled by the marker
`goal-cancelled` in the `markers` line of its record, and the Initiative keeps the status it had. Write
the comment, then the record, then the projects below. When the goal was a standing goal, the standing
marker is replaced by the cancelled marker, and a second line of the comment says
`Standing goal: restore goal-standing on reopen`:

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:cancelled orchestrator <time> <reason>"}
```

```json
save_initiative {"id": "<initiative>", "description": "<description with the record markers line set to the cancelled marker>"}
```

Read the Initiative back and check the record. A goal takes its projects that are not Completed or
Canceled first, then what is below them. A project takes its requirements and their plans. A requirement
takes its plans.

**A comment written and the status move failed:** report it and repeat only the status move. A cancel
that stopped halfway is finished from the top down, and the newest `cancelled` comment of a row is read
before it is written again.

**A project that waits for human review** (its status is `In Review`, § *Close the documentation*, waiting
for human review) is cancelled only in a check-in, with the user present, only when the user says to drop
it, with a reason. A shift never cancels it.

**After the cancel:**

1. **Close the issues of the cancelled work.** Linear closes none. Run the script again and close each
   row of `issues_open_on_cancelled_work` as § *Close or reopen an issue* says, with the reason
   `<KEY> was cancelled: <reason>` cut to 500 characters. An issue linked only by a fix plan to a
   cancelled plan, and an issue on a project that is Completed, stay as they are.
2. **Report the counts:** rows cancelled and issues closed.
3. **Say what waits on the cancelled rows.** The rows of `plans_blocked` name what each plan waits on, and
   a project whose `depends_on` names a cancelled project is not in `projects_ready`. Tell the user. The
   user removes the dependency, reopens the row, or cancels the waiting row. A cancel never removes a
   dependency:

   ```bash
   orca linear issue <PLAN> --relations --json
   ```

**After the cancel, apply the roll-up** (point 1 of § *Roll up the status*; a cancel is a recorded result,
and `linear.md` 3.7 and 4.24 say the same). A cancelled child counts as finished for its parent but never
finishes it by itself, so the last live child cancelled can let the script list a move for the parent.

---

## Bring cancelled work back

A cancelled row comes back with the write of its level, and only that one (recipe 4.25 *Reopen*).
Reopen **from the top**: goal, then project, then requirement, then plan.
**Linear will not refuse this: check it first.** A child is never reopened under a parent that is
Canceled, and a requirement or a plan is never reopened under a project that is Completed. Read the
parent and check its status first, and stop and name the parent to reopen first when it fails:

```bash
orca linear issue <REQ> --json
```

```json
get_project {"query": "<project>"}
```

```json
get_initiative {"query": "<initiative>"}
```

A reopen writes the status first and the two comments after it, so a comment never says "reopened"
about a row that is still cancelled. A stop before the comments is finished by writing only them. Every
move has its move comment (§ *Move comments*):

- **A plan:** the `release` comment `reset: the plan was reopened` first, so its old claim cannot count,
  then the status Todo, then the `reopened` comment and the move comment `cancelled -> open`.
- **A requirement:** the status Todo, then the comments. Its plans stay Canceled until each is reopened.
- **A project:** read it, clear `approved_by`, `approved_at`, `reviewed_by`, `reviewed_at` and
  `documented_at` in the record, then set it to Backlog with the labels read and without `proposed`. It
  is a draft again, and goes through propose and approve once more (Steps 2.1 and 3, § *Propose,
  approve, send back*). The move comment is `cancelled -> draft`.

  ```json
  save_project {"id": "<project>", "state": "Backlog", "labels": ["<labels read, without proposed>"]}
  ```

- **A goal:** take the marker `goal-cancelled` off the `markers` line of the record, and put
  `goal-standing` back when the cancel comment says it was a standing goal. The Initiative keeps its
  status. A goal that was closed (Completed) goes to Active when a project of it is In Progress or
  Completed, and to Planned when none is.

  ```json
  save_initiative {"id": "<initiative>", "status": "Active"}
  ```

The comments are `guild:reopened <agent> <time> <word>` with the guild word the row goes back to, and
the move comment. A reopen moves nothing below the row, so reopen each cancelled child you want back. **A
reopen reopens no issue.** An issue that a cancel closed stays Canceled until it is reopened by hand
(§ *Close or reopen an issue*). A project the owner sent back, and a project that waits for human review,
(the status `In Review`) is never reopened by the guild on its own. **A reopen waits:** no roll-up follows it, and it waits for the
next of the six points of § *Roll up the status*.

---

## Close or reopen an issue

Two moves, written once here, in the same words as the other backends' pages so the three read as one
rule. **An issue is always closed with a reason**, and the reason is never written into the issue
body (recipe 4.12 *Fix plans, closing and reopening an issue*, "Drop an issue with a reason, and take
it back").

**Close.** The reason is 1 to 500 characters. **Linear will not refuse this: check it first.** Refuse a
blank or a longer reason, and read the issue and check that it is Todo or In Progress. A Done or Canceled
issue is reported and left alone:

```bash
orca linear issue <ISSUE> --json
```

Then write the reason comment first, then the status Canceled, then the move comment `open -> wontfix`
(`in-progress -> wontfix` for an issue that was In Progress):

```bash
orca linear comment add <ISSUE> --body-file - --write-id <uuid> --json <<'BODY'
guild:closed orchestrator <time> <reason>
BODY
```

```bash
orca linear status set <ISSUE> --to '<status_canceled>' --json
```

An issue keeps its `fix_plan` line and its relations, and an issue on cancelled work can be closed too.
A closed issue never gets a fix plan.

**Reopen.** A Canceled or Done issue goes back to Todo. It is refused, and you check it first, while its
own project, requirement or plan is Canceled: read them and reopen that work first. Reopening the work
alone never reopens an issue. Write the `reopened` comment, then the status, then the move comment
(`wontfix -> open` or `done -> open`):

```bash
orca linear comment add <ISSUE> --body-file - --write-id <uuid> --json <<'BODY'
guild:reopened orchestrator <time> open
BODY
```

```bash
orca linear status set <ISSUE> --to '<status_todo>' --json
```

**An issue filed on cancelled work after the cancel stays open,** and every list the guild reads leaves
it out of the open issues. The script lists it in `issues_open_on_cancelled_work`, and the breach
`issue-open-on-cancelled-work` names it (§ *Check the board*). Close each one with a reason such as
`ENG-14 is cancelled: the issue was filed on cancelled work`. A shift closes them the same way, without
asking.

---

## Standing goal

A goal that must stay open is a standing goal: the roll-up never lists a close move for it. Linear
Initiatives have no switch, so the goal is marked in the record at the end of its description: the
`markers` line holds the name of `label_goal_standing` (`goal-standing`). It is not a Linear label
(recipe 4.1 *Goal*, "A standing goal"). Set it when the goal is made, or later by one write. Read the
whole description, replace the record alone, write it back, and read it back:

```json
get_initiative {"query": "<initiative>"}
```

```json
save_initiative {"id": "<initiative>", "description": "<description with the record markers line set to goal-standing>"}
```

Setting the marker closes nothing and reopens nothing. Write one move comment on the Initiative with the
status it already has, so the change shows in the changes (§ *Move comments*):

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:move orchestrator <time> <status> -> <status> standing goal set"}
```

A goal with no marker reads as a goal the roll-up may close. The goals with the marker are the rows of
`rows.goals` whose `auto_close` is false.

---

## Goals that may be complete (Step 7)

Linear has no trigger, so **the board closes nothing by itself**. The script lists the close move of a
goal that is complete and not standing in `moves`, and **the orchestrator applies it** like any other
roll-up move (§ *Roll up the status*). A goal is complete when it has a Completed project, every project
is Completed or Canceled, and every Completed project is documented. Read the goals the roll-up left
to a person from the script's `goals_complete` (§ *The helper script*, with the daily read of recipe 4.22).
Each row has `id`, `priority`, `success_criteria`, `title` and `auto_close`. A row with `auto_close` false is
a standing goal that looks complete. A row with `auto_close` true is a complete goal whose close move
the roll-up has not applied yet, or a goal that was complete before it was reopened. Offer every row the
same way.

**Check-in only:** for each row show the goal, its success criteria and its projects, then ask with
`AskUserQuestion`: **Close the goal**, **More is needed** (ask what is missing, spawn
`guild:project-manager` with *projects* and the answer, go to Step 2) or **Not now**.

**Close the goal** reads the Initiative first, because the roll-up may have closed it already. If it is
not closed, set it to Completed and write the move comment (`open -> done` or `in-progress -> done`). A
goal that is already closed or cancelled is told to the user and nothing is written:

```json
get_initiative {"query": "<initiative>"}
```

```json
save_initiative {"id": "<initiative>", "status": "Completed"}
```

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:move orchestrator <time> in-progress -> done"}
```

**A shift never closes a goal.** It lists the rows in its report, "close it by hand if you agree".

**A goal that holds a project waiting for human review is not complete.** The script does not list it and
Step 7 never offers to close it. Say that the goal waits on its project and on the owner.

---

## Wrap up (Step 8)

**First apply the roll-up, then read the summary.** The lists of the summary must come from a board that
has the roll-up applied, so the order is:

1. **Apply the roll-up once** (§ *Roll up the status*), then run the script again (§ *The helper script*)
   and check that it prints no move. This run is the one the summary reads.
2. **Read these fields** of that run for the lists of the summary. The session summary and its layout are
   the skill's:

| Put at the top, when it is not empty | Field |
|---|---|
| projects waiting for approval, the stopped ones first | `projects_proposed` |
| complete goals that are still open | `goals_complete` |
| stuck plans, with their issue | `plans_stuck` |
| open issues left after the second review | `open_issues` |
| projects the owner sent back that sit at the cap, with the Send back reason | `projects_sent_back` |
| projects waiting for human review | `projects_for_human_review` |
| blocked plans, with what they wait on | `plans_blocked` |

**Projects waiting for human review.** On Linear a project always finishes into human review. Name each by
its key and title, say since when it waits (`waiting_since`) and give its pull request address when it has
one. Put them under what waits on the user, never in the count of finished projects. The first line of the
summary gains `waiting for human review: {n}` beside `reviewed` and `documented`, and a goal with such a
project adds "{n} for review" to its line. Nothing in this session clears them.

**Then, in this order:**

3. **Check the move comments** (§ *Move comments*): read the newest `move` comment of each row you moved
   in this session, write one that is missing, and report it.
4. **Stamp the last check-in, last,** and write nothing after it (§ *Set up and report*, the last
   check-in). The stamp is a `fact:last-checkin` comment on the Initiative of the goal the session
   worked on.

---

## Shift (the calls of `guild:shift`)

A shift is check-in with nobody watching. On Linear it keeps its records in comments on one Initiative
(recipe 4.21 *Shift records*), reads the board with the helper script, and keeps nothing in a file. It
never opens `.guild/guild.db` and never writes a local state file. It runs check-in Steps 1.1 to 1.3
first (§ *Set up and report*), points at the Linear branch of Step 1.1 for the checks and their exact
messages, and stops with the message when a part is missing. It never sets up a board, never writes
`.guild/config.yaml` and never creates a label. A missing label is a stop that names each one.

**Which Initiative holds the records.** The Initiative of the goal the shift works first, by the rule of
recipe 4.20 *Last check-in*: the live goal with the highest guild priority (the lowest number), then the
first exact title in alphabetical order. The start record names it again in its text (`initiative
"<title>"`), and the end record and the stall counter go on the same Initiative. A goal that is a label
has no Initiative: its records are comments on the first Linear Project of the goal. A record is read
only when its agent is `orchestrator` and its author is the signed-in user
(`get_user {"query": "me"}`, as § *Set up and report* says for the last check-in).

**Preflight: reads only.** Run the script (§ *The helper script*) and read:

- `brief` and its `facts`, with `goals_open`. **No open goal** (no Initiative, or every goal Completed)
  is a stop with the reason `idle`. A shift never creates an Initiative, because a shift never creates a
  goal.
- `issues_open_on_cancelled_work`. Close each row once, without asking, with a reason such as
  `ENG-14 is cancelled: the issue was filed on cancelled work` (§ *Close or reopen an issue*), and keep
  the keys for the morning report. It is the one write of the preflight.
- **Is a shift open?** Read the guild comments of the kinds `fact:shift-start` and `fact:shift-end`:

  ```json
  list_initiatives {}
  ```

  ```json
  list_comments {"initiativeId": "<initiative>", "orderBy": "createdAt", "cursor": "<cursor>"}
  ```

  Page each Initiative to its end. Pair the comments by the id after `shift `. **A shift is open when a
  start record has no end record of the same id.** **Two Initiatives that each hold an open start record
  are a stop:** report both and write nothing. An open shift is resumed with the budget in its start
  record. A resumed shift writes no comment of its own (recipe 4.21 has no kind for it): it continues
  under the open id and carries that id on its end record.

**Open the shift.** **Linear will not refuse this: check it first.** There is no guard against a second
shift, so never write a start record while one is open. Read the Initiative comments first, and after a
timeout read them again before a second write: a comment write is not idempotent. Write the start record
and the stall counter, then read both back:

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:fact:shift-start orchestrator <time> shift SHIFT-20261210T220000Z initiative \"<title>\" max_projects 3 max_minutes 120 branch guild/shift-20261210T220000Z"}
```

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:log orchestrator <time> shift SHIFT-20261210T220000Z stall 0"}
```

The start record is the one line of recipe 4.21 *Shift records*, with the fields `initiative`,
`max_projects`, `max_minutes` and `branch` after the shift id, and recipe 4.21 says what each field means.
The shift id is `SHIFT-` and the compact UTC time, for example `SHIFT-20261210T220000Z`, as on the other
backends, and the branch is `guild/shift-` and the same time, for example `guild/shift-20261210T220000Z`.
The time has no colons, so the one id is valid in the branch name (recipe 4.21). The budget is fixed here:
3 projects and 120 minutes unless the user named others, asked once. The records carry no secret and the
owner can read them in Linear. The stall counter is the one allowed form of recipe 4.21, a `log` comment of
the orchestrator on the Initiative (**unconfirmed**: the run of 2026-12-10 did not use it), and it is read the same way as the
records.

**Approval rule 1** (the project never stopped) reads the issues of the project with the source label
`requirement`, whatever their status. An empty answer passes. The approval itself is the three writes of
§ *Propose, approve, send back* with `approved_by: orchestrator`:

```bash
orca linear list-issues --team '<team>' --project '<project>' --label '<label_source_requirement>' --limit 1 --json
```

**The stop check.** Run the script with the time of the start record as `last_checkin`, so the changes
are the changes since the shift opened. The same seven reasons, in the same order, and the same rules as
`guild:shift`:

- **Projects started this shift:** the distinct projects with a `move` comment whose `to` word is
  in-progress (the `phrase` of `recent_changes` ends in `-> in-progress`), so a move comment that carries a
  reason still counts, and whose time is newer than the start record. Read them from `recent_changes`. When
  `recent_changes_truncated` is true, read the comments of each Project instead. A project the owner sent
  back and the shift takes in counts as started, as on the other backends.
- **Minutes:** `generated_at` of the script minus the time of the start record.
- **The stall count:** the fact `changes_since_checkin` of `brief`, which counts the move comments and the
  updated rows newer than the start record. When no agent is running, compare it with the number in the
  newest stall counter comment. The same number twice in a row means the loop is spinning: stop with
  `infrastructure`. Write the counter back every time, as a new comment, in the form of recipe 4.21, and
  read it back:

  ```json
  save_comment {"initiativeId": "<initiative>", "body": "guild:log orchestrator <time> shift <id> stall <n>"}
  ```

No count is kept in a file. **The Initiative that holds the records was closed or cancelled while the shift
ran:** the read finds it so or the next write is refused. Stop with `infrastructure` and name the
Initiative.

**Close the shift.** The end record, on the same Initiative, with the reason from the table of
`guild:shift` and a note. Read it back:

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:fact:shift-end orchestrator <time> shift <id> stop reason: <reason> note: <note> projects <n> minutes <n>"}
```

**The morning report** reads the script with the start record time as `last_checkin`, in the order of
`guild:shift`:

| Say | Field |
|---|---|
| what changed since the start record, from the move comments | `recent_changes` |
| projects it would not approve, and the stopped ones | `projects_proposed` |
| stuck and blocked plans | `plans_stuck`, `plans_blocked` |
| open issues | `open_issues` |
| complete goals that are still open, each with its switch | `goals_complete` |
| projects waiting for human review, since when | `projects_for_human_review` |
| projects the owner sent back | `projects_sent_back` |
| issues closed on cancelled work, by key | the keys kept in the preflight |

A project that ends waiting for human review is listed under what waits on the user, not under what got
done.

**Waiting projects.** A shift never cancels, marks done, sends back or clears a project that waits for
human review (the status `In Review`). It never moves it out of that status and never touches its
stamps. It lists the project under what waits on the user, with the date it began to wait. A project
the owner sent back is found and filed as § *After a Send back* says, and gets the one fix round when
`review_rounds` is 0 or 1. At 2 the shift writes no fix round and runs no third review, and lists the
project with its open issues and the reason.

---

## Check the board

After a step that should leave the board as it was, or at the end of a run, run the script on the
validate read of recipe 4.22 *Daily reads* and read its `breaches`, `checked`, `not_checked` and `ok`
(recipe 4.23 *Breaches (the invariants)*; the call is § *The helper script*). The breaches are complete
only on the validate read, so report them from no other. This read is read-only, and no fingerprint
exists on Linear, because no tool counts the rows of a board: to compare a board before and after a
step, compare the script's own output. A breach is reported with its rows and never repaired by hand.
`python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/linear_board.py" --list-breaches` prints the
name of every breach and of every check the rows cannot prove (`not_checked`).
