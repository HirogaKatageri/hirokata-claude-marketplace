# Guild expectations on Linear (`backend: linear`)

Companion to `expectations.md`, `linear.md` (in `skills/warehouse/references/`) and the helper script `skills/warehouse/scripts/linear_board.py`. This page is the written contract of the Linear board. `expectations.md` and `expectations-fixtures.md` are not changed by it: the local and Kumiai contracts read as before.

## 1. Purpose and how to use it

Linear has no database, so it has no assertions to run. The helper script reads the rows that a session fetched from Linear and prints a breach for each rule that the rows break. This page says, once, what each breach means, what closes it and which rows it reads. The skill `guild:validate`, the tests of the helper script and the consistency test all point here and keep no second copy.

Reading a result:

- **A breach is a line `[breach, row key, detail]`.** Any line is a failure. An empty report is a healthy board, as far as rows can show.
- **The row key is a Linear identifier** (or the exact title of an Initiative, or the id of a Document). A failure is never turned into a count.
- **The exit code is not evidence.** The output is. A run that stops on a failed call or a page that was cut short reports no breach and no pass.
- **Green does not mean good.** It means the rows follow the rules. Linear checks read rows and a prefix of a skill's work: what the board looks like when the skill ended. They do not read who did the work. The last section of each part lists what no read can see.

The checks are read-only. They never write to Linear, not even to repair a breach: a breach is reported and the owner decides.

## 2. No database rules on Linear

On the local board and on Kumiai the database refuses some writes. Linear refuses none of them: any session can write any status, comment or label. So on `backend: linear` these rules are **breaches reported after the fact, not refusals**:

- A plan starts only in an approved or running project (G6: `plan-out-of-turn`, `plan-moved-in-unapproved-project`).
- A reviewer never built a plan of the project they review (G7: `reviewer-built-a-plan`).
- A cancel needs a reason (G9: `cancelled-no-reason`).
- A cancelled parent takes no live child (G5: `cancelled-parent-live-child`).
- One approval, written as a whole: `approved_by` and `approved_at` together (G4: `approval-half-written`).

The roll-up is the work of the triggers on the other backends. On Linear the script only computes the moves (its `moves` section) and the **orchestrator applies them**. A roll-up that was not applied shows up as a breach of G5 (for example `requirement-not-closed` or `project-not-closed`), and applying the moves clears it. The script header, section "Rules the database enforced", says the same. Two rules cannot be shown by rows at all: a cancelled row moves only to reopen, and a done project is not cancelled. Both need the history of moves, so they are in the `move-order` entry of the not-checked list below.

## 3. Cancelled work

**Cancelled work is legal.** A cancelled goal, project, requirement or plan is not held to the rules of work that runs: a cancelled plan needs no builder or start, a cancelled project needs no approval or review, a cancelled requirement needs no plan. The limits are the same as in `expectations.md`:

- It must have a reason: the newest `cancelled` comment, 1 to 500 characters (G9, `cancelled-no-reason`).
- It has no live child (G5, `cancelled-parent-live-child`).
- No guild issue is open or in progress on cancelled work (G5, `issue-open-on-cancelled-work`).

Done work under a cancelled parent is fine and stays done.

## 4. How this page is read by the tests

The consistency test reads this page by these rules, so the page and the test share one definition. A change to the format is a change to the test.

1. An assertion has a heading of exactly the form `### <id> - <title>`, with an ASCII hyphen and one space on each side.
2. Under an assertion, each breach is one line that starts with a dash, a space and the breach name in backticks, exactly as the helper script prints it. The line then has the fixed labels, in this order: `(level: breach)` or `(level: warning)`, an em dash, `Means:`, `Closes:` and `Rows:`. `Rows:` is a list of backticked keys of the helper input document (`linear.md` 1.8): `initiatives`, `projects`, `issues`, `documents`, `team`. The helper script prints only breaches, so every level here is `breach`.
3. A breach that exists only on Linear says "Linear only." at the start of its `Means:` text. It keeps the id the script gives it. The script files such a rule under the group it belongs to (for example a Guild record that cannot be read is G2 `record-unreadable`). A rule that needs a group of its own would get an id with the prefix `L` and a heading here: the script has none today.
4. No other line of the page starts with a dash and a backticked word that is followed by `(level:`. Every breach name appears on one such line, once.
5. The coverage table is the only table under the heading `## Coverage of docs/expectations.md`. Its columns are `id`, `on Linear` and `reason`. The second column is exactly one of `helper script`, `skill (file or git)` or `not checked`.

## 5. Global invariants (G)

They hold at all times. The helper script runs all of them on every run. They read the rows of the validate read of `linear.md` 4.22 and are complete only on that input.

### G1 - Referential health

Every link names a row that is in the input, and no id is given to two rows of one list.

- `doc.project_id` (level: breach) — Means: A Document names a project that is not in the input. Closes: attach the Document to a project that exists, or clear its project. Rows: `documents`, `projects`
- `duplicate-id` (level: breach) — Means: Linear only. Two or more rows of one input list have the same id: each row after the first is hidden from every lookup. Closes: read the list again without the repeated row; if Linear really holds two rows with one id, report it to the owner. Rows: `initiatives`, `projects`, `issues`, `documents`
- `issue.fix_plan_id` (level: breach) — Means: A guild issue names a fix plan that is not in the input. Closes: name a plan that exists as the fix plan, or clear the fix plan line of the issue. Rows: `issues`
- `issue.plan_id` (level: breach) — Means: A guild issue names a plan that is not in the input. Closes: name a plan that exists, or clear the plan line of the issue. Rows: `issues`
- `issue.project_id` (level: breach) — Means: A guild issue has no project, or its project is not in the input. Closes: put the guild issue in the Linear Project of its guild project. Rows: `issues`, `projects`
- `issue.requirement_id` (level: breach) — Means: A guild issue names a requirement that is not in the input. Closes: name a requirement that exists, or clear the requirement line of the issue. Rows: `issues`
- `plan.requirement_id` (level: breach) — Means: A plan has no requirement, or its parent is not a requirement in the input. Closes: make the plan a sub-issue of a requirement that exists. Rows: `issues`
- `plan_dependency.depends_on` (level: breach) — Means: A plan is blocked by, or blocks, a row that is missing or is not a plan. Closes: remove the relation, or relate the plan to a plan that exists. Rows: `issues`
- `project.goal_id` (level: breach) — Means: A project has no Initiative, or its Initiative is not in the input. Closes: attach the project to an Initiative that exists. Rows: `projects`, `initiatives`
- `project_dependency.depends_on` (level: breach) — Means: A project in the `depends_on` of its Guild record is not in the input. Closes: remove the project from `depends_on` of its Guild record, or read the project it names. Rows: `projects`
- `requirement.project_id` (level: breach) — Means: A requirement has no project, or its project is not in the input. Closes: put the requirement in the Linear Project of its guild project. Rows: `issues`, `projects`

### G2 - Vocabulary

Every status, kind, source, severity, priority and record can be read by the tables of `linear.md` section 0.5 and the grammars of sections 1.6 and 1.7. There is no version check here: a Linear board has no schema version.

- `comment-grammar` (level: breach) — Means: Linear only. A comment has a known guild kind but an agent or a time that cannot be read. Closes: write the comment again by the grammar of `linear.md` 1.6, with an agent and a time that can be read. Rows: `initiatives`, `projects`, `issues`
- `doc.kind` (level: breach) — Means: A Document title names a kind that is not one of the six kinds. Closes: rename the Document with one of the six kinds in its title prefix. Rows: `documents`
- `doc.status` (level: breach) — Means: A Document has a status that is not draft, current, superseded or rejected. Closes: set the Document status to draft, current, superseded or rejected. Rows: `documents`
- `goal.status` (level: breach) — Means: A goal has a status, or a status and marker pair, that the tables do not list. Closes: set a status and marker pair of the goal that the tables of `linear.md` 0.5 list. Rows: `initiatives`
- `issue.severity` (level: breach) — Means: A guild issue has several severity labels, or a label that the Linear priority contradicts. Closes: keep one severity label on the issue, the one its priority says. Rows: `issues`
- `issue.source` (level: breach) — Means: A guild issue has no source label, or more than one. Closes: keep exactly one source label on the issue. Rows: `issues`
- `issue.status` (level: breach) — Means: A guild issue has a status that the table does not list. Closes: set a status that the table of `linear.md` 0.5 lists for a guild issue. Rows: `issues`
- `plan.kind` (level: breach) — Means: A plan has no kind label, or both kind labels. Closes: keep exactly one kind label on the plan. Rows: `issues`
- `plan.status` (level: breach) — Means: A plan has a status that the table does not list. Closes: set a status that the table of `linear.md` 0.5 lists for a plan. Rows: `issues`
- `priority` (level: breach) — Means: A priority outside 1 to 5, or a Linear priority of 0 on a guild row. Closes: set a guild priority from 1 to 5, in the record or in the Linear priority. Rows: `initiatives`, `projects`, `issues`
- `project.shape` (level: breach) — Means: The shape in the Guild record is not single, parallel or workflow. Closes: set the shape of the Guild record to single, parallel or workflow. Rows: `projects`
- `project.status` (level: breach) — Means: A project has a status, or a status and label pair, that the tables do not list. Closes: set a status and label pair of the project that the tables of `linear.md` 0.5 list. Rows: `projects`
- `record-unreadable` (level: breach) — Means: Linear only. A Guild record or a goal record is there but cannot be read. Closes: write the record again by the grammar of `linear.md` 1.2 or 1.5: one block, at the end, no changed or unknown line. Rows: `initiatives`, `projects`
- `requirement.status` (level: breach) — Means: A requirement has a status that the table does not list. Closes: set a status that the table of `linear.md` 0.5 lists for a requirement. Rows: `issues`
- `review_rounds` (level: breach) — Means: Linear only. The review_rounds of a Guild record is not a whole number. Closes: write review_rounds as a whole number in the Guild record. Rows: `projects`

### G3 - Id format

The identifier of a requirement, a plan and a guild issue is the team key, a dash and digits.

- `identifier` (level: breach) — Means: Linear only. The Linear identifier of a requirement, a plan or a guild issue is not the team key, a dash and digits. Projects, Initiatives and Documents have no team identifier and are left out. Closes: an identifier is made by Linear: report the row, because it may belong to another team. Rows: `issues`, `team`

### G4 - Project approval and review fields

The approval and review stamps of the Guild record agree with each other and with the status of the project.

- `approval-half-written` (level: breach) — Means: Exactly one of approved_by and approved_at is set. Closes: write both approved_by and approved_at, or clear both. Rows: `projects`
- `approved-without-who-or-when` (level: breach) — Means: A project that is not draft, proposed or cancelled has no approved_by or no approved_at. Closes: write approved_by and approved_at, or move the project back to draft or proposed. Rows: `projects`
- `approver-unknown` (level: breach) — Means: approved_by is not user or orchestrator. Closes: write `user` or `orchestrator` as approved_by. Rows: `projects`
- `bad-timestamp` (level: breach) — Means: A stamp of the Guild record is not YYYY-MM-DDTHH:MM:SSZ, a row or comment time cannot be read, or a guild comment has no created_at. Closes: write the stamp as YYYY-MM-DDTHH:MM:SSZ, or read the row again if its time was lost. Rows: `initiatives`, `projects`, `issues`, `documents`
- `documented-before-reviewed` (level: breach) — Means: documented_at is set but reviewed_at is empty. Closes: clear documented_at, or record the review first. Rows: `projects`
- `more-than-two-rounds` (level: breach) — Means: review_rounds is more than 2. Closes: stop at two rounds: the project goes to the user, and review_rounds is corrected if it was miscounted. Rows: `projects`
- `review-half-written` (level: breach) — Means: reviewed_at is set but reviewed_by is empty. Closes: write reviewed_by with reviewed_at, or clear reviewed_at. Rows: `projects`
- `reviewed-before-done` (level: breach) — Means: reviewed_at is set while the project is not done, not waiting for its owner and not sent back. Closes: clear the review stamps, or finish the project first. Rows: `projects`
- `reviewed-without-a-round` (level: breach) — Means: reviewed_at is set and review_rounds is 0. Closes: count the round in review_rounds, or clear the review stamps. Rows: `projects`

### G5 - Status roll-up agrees

The statuses of parents and children agree, and a roll-up that was not applied shows here. The orchestrator applies the roll-up from the `moves` of the script, so a move that was not applied is a breach until it is.

- `cancelled-parent-live-child` (level: breach) — Means: A cancelled goal, project or requirement has a child that is not done or cancelled. Closes: cancel the live child with its own reason, or reopen the parent (recipes 4.24 and 4.25). Rows: `initiatives`, `projects`, `issues`
- `for-human-review-unsound` (level: breach) — Means: A project in the Project status In Review (unconfirmed until the sandbox run (PROJ-020); it waits for its owner) lacks a review or documentation stamp, has a done or cancelled goal, or has live work under it. Closes: fix what the detail names: record the review and the documentation, or finish or cancel the live work, or send the project back. Rows: `projects`, `initiatives`, `issues`
- `goal-done-project-not-done` (level: breach) — Means: A done goal has a project that is not done or cancelled. Closes: finish or cancel the project, or reopen the goal. Rows: `initiatives`, `projects`
- `goal-open-project-started` (level: breach) — Means: An open goal has a project that is running or done. Closes: apply the roll-up moves of the script so the goal starts. Rows: `initiatives`, `projects`
- `issue-open-on-cancelled-work` (level: breach) — Means: An open or in-progress guild issue whose own plan, requirement or project is cancelled. Closes: close the issue as wontfix with a reason, or reopen the cancelled work. Rows: `issues`, `projects`
- `project-done-no-requirements` (level: breach) — Means: A done project has no done requirement. Closes: add and finish a requirement, or move the project back to in progress. Rows: `projects`, `issues`
- `project-done-requirement-not-done` (level: breach) — Means: A done project has a requirement that is not done or cancelled. Closes: finish or cancel the requirement, or move the project back to in progress. Rows: `projects`, `issues`
- `project-not-closed` (level: breach) — Means: An approved or running project is not closed though its requirements are finished. Closes: apply the roll-up moves of the script so the project closes. Rows: `projects`, `issues`
- `requirement-done-no-plans` (level: breach) — Means: A done requirement has no done plan. Closes: finish a plan, or move the requirement back to open. Rows: `issues`
- `requirement-done-plan-not-done` (level: breach) — Means: A done requirement has a plan that is not done or cancelled. Closes: finish or cancel the plan, or move the requirement back to open. Rows: `issues`
- `requirement-not-closed` (level: breach) — Means: A requirement is still open or in progress though its plans are finished. Closes: apply the roll-up moves of the script so the requirement closes. Rows: `issues`
- `requirement-open-plan-running` (level: breach) — Means: An open requirement has a plan in progress. Closes: apply the roll-up moves of the script so the requirement starts. Rows: `issues`

### G6 - No plan out of turn

No plan runs before its project was approved.

- `plan-moved-in-unapproved-project` (level: breach) — Means: A plan is past open in a project whose record has no approved_at. Closes: approve the project in a check-in, or put the plan back to open. Rows: `issues`, `projects`
- `plan-out-of-turn` (level: breach) — Means: A plan is past open in a draft project, or running in a proposed project. Closes: put the plan back to open, or move the project forward by its own recipe. Rows: `issues`, `projects`

### G7 - Reviewer independence

The reviewer of a project built none of its plans.

- `builder-named-reviewer` (level: breach) — Means: The builder of a plan has the word reviewer in its name. Closes: the agent that built the plan must not be a reviewer: build it again with a builder. Rows: `issues`
- `reviewer-built-a-plan` (level: breach) — Means: The reviewer of a project is the builder of one of its plans. Closes: review the project again with a reviewer that built none of its plans. Rows: `projects`, `issues`
- `reviewer-is-not-a-reviewer` (level: breach) — Means: reviewed_by does not contain the word reviewer. Closes: record the review again with a reviewer agent. Rows: `projects`

### G8 - Issue consistency

A guild issue and its fix plan agree.

- `fix-plan-not-a-fix` (level: breach) — Means: The plan that fixes a guild issue is not of kind fix. Closes: give the plan the kind label `fix`, or name the right plan. Rows: `issues`
- `fix-plan-outside-project` (level: breach) — Means: The fix plan of a guild issue is in another project. Closes: name a fix plan of the same project. Rows: `issues`
- `fix-plan-without-issue` (level: breach) — Means: A plan of kind fix is the fix plan of no guild issue. Closes: name the plan in the fix plan line of the issue it fixes, or cancel the plan. Rows: `issues`
- `issue-done-fix-not-done` (level: breach) — Means: A done guild issue whose fix plan is not done. Closes: finish the fix plan, or reopen the issue. Rows: `issues`
- `issue-open-fix-done` (level: breach) — Means: An open or in-progress guild issue whose fix plan is done. Closes: close the issue with the done fix plan, or reopen the fix. Rows: `issues`
- `issue-outside-project` (level: breach) — Means: The requirement or the plan of a guild issue is not under the project of the issue. Closes: name a requirement and a plan of the project of the issue. Rows: `issues`

### G9 - Cancelled work has a reason

A cancelled row has a reason. This is the part of G9 that rows can show: Linear keeps no event table (see "Cannot be asserted").

- `cancelled-no-reason` (level: breach) — Means: A cancelled goal, project, requirement or plan has no cancel reason comment, or a blank one. Closes: write the `cancelled` comment with a reason of 1 to 500 characters (recipe 4.24). Rows: `initiatives`, `projects`, `issues`

### G10 - Library integrity

The library Documents follow the title grammar and link to each other the way `linear.md` 1.7 says.

- `doc-before-review` (level: breach) — Means: A Document is attached to a project that has no reviewed_at (a cancelled project is exempt). Closes: record the review of the project, or detach the Document. Rows: `documents`, `projects`
- `doc-empty-body` (level: breach) — Means: A Document has no text. Closes: write the text of the Document, or reject it. Rows: `documents`
- `doc-prefix-unreadable` (level: breach) — Means: Linear only. The title of a Document does not follow the title grammar (kind, keywords, title). Closes: rename the Document by the title grammar of `linear.md` 1.7. Rows: `documents`
- `doc-without-tag` (level: breach) — Means: A live Document has no keyword in its title prefix. Closes: add a keyword to the title prefix. Rows: `documents`
- `superseded-doc-still-live` (level: breach) — Means: A current Document supersedes this one, and it is not marked superseded. Two Documents that supersede each other give a line on both. Closes: mark the older Document superseded. Rows: `documents`
- `superseded-without-edge` (level: breach) — Means: A Document is marked superseded and no Document says it supersedes it. Closes: write the supersede mark in the newer Document, or mark the older one current again. Rows: `documents`

**Cannot be asserted (global invariants)**

- Who moved a status. A Linear row holds the latest status, not the agent that wrote it (`who-moved-a-status`).
- Whether a move comment is true. A comment names an actor, but anyone can write one.
- Whether the helper input was complete. A page that was cut short looks like a board with fewer rows, so the skill pages every read to the end and stops on a failure.
- Events written with known words (G9) and nothing deleted (G11): Linear keeps no event table and leaves no gap for a deleted row (`G9`, `G11`).
- The version of the board. There is none on Linear, so the local check `G2.version` has no counterpart.
- A progress view that counts cancelled work, and a ready list that shows cancelled work: there are no SQL views here (`G5.progress-counts-cancelled`, `G5.cancelled-work-listed`).

## 6. Check-in (C)

The check-in checks run after the check-in skill. They are complete only on the validate read, and they use the same rows as section 5.

### C1.a - Define: everything past draft is fully written

A live row of a project that is past draft is fully written. This is stricter than the SQL of `expectations.md`: a cancelled child does not count.

- `plan-without-body` (level: breach) — Means: A live plan of a project past draft has an empty body. Closes: write the plan. Rows: `issues`, `projects`
- `plan-without-capability` (level: breach) — Means: A live plan of a project past draft has no capability label. Closes: give the plan a capability label. Rows: `issues`, `projects`
- `project-without-requirement` (level: breach) — Means: A project that is not draft or cancelled has no live requirement. A cancelled requirement does not count: stricter than the SQL, which counts any requirement. Closes: write a requirement, or cancel the project. Rows: `projects`, `issues`
- `requirement-without-body` (level: breach) — Means: A live requirement of a project past draft has an empty body. Closes: write the requirement. Rows: `issues`, `projects`
- `requirement-without-plan` (level: breach) — Means: A live requirement of a project past draft has no live plan. A cancelled plan does not count: stricter than the SQL, which counts any plan. Closes: write a plan for the requirement, or cancel the requirement. Rows: `issues`, `projects`

### C1.b - Define: dependencies stay inside their level

Dependencies stay inside their level, and live rows do not wait on each other in a loop.

- `plan-dependency-crosses-project` (level: breach) — Means: A plan is blocked by a plan of another project. Closes: remove the relation, or move one of the plans. Rows: `issues`
- `plan-dependency-cycle` (level: breach) — Means: Live plans block each other in a loop of any length. One line for each loop; when loops share plans, the line names all of them. Closes: remove one relation of the loop. Rows: `issues`
- `project-dependency-cycle` (level: breach) — Means: Live projects depend on each other in a loop of any length (the depends_on of the Guild record). One line for each loop. Closes: remove one project from the `depends_on` of the loop. Rows: `projects`

### C3.a - Build: a plan carries its builder

A plan past open has a builder, and a done plan has a log.

- `plan-done-no-log` (level: breach) — Means: A done plan has no log comment at all. Closes: the builder writes its log comments; a plan finished without one is reported to the owner. Rows: `issues`
- `plan-moved-no-builder` (level: breach) — Means: A plan is past open (not cancelled) and has no claim comment. Closes: the builder writes its claim comment; a plan moved by hand is reported to the owner. Rows: `issues`
- `plan-open-with-claim` (level: breach) — Means: An open plan whose newest claim is newer than its newest release or move back to open. Closes: write the release comment, or finish the claim by starting the plan. Rows: `issues`

**Cannot be asserted (check-in)**

- Whether one approval was enough and the fixes needed none (C2.a): that needs the history of approvals and stops.
- Whether the shape matches the staffing, whether one project ran at a time, and whether a failure was filed in order (C3.b, C3.c, C3.d): these need who built what over time.
- Whether a wrong requirement sent the project back (C4), whether a fresh reviewer wrote one issue for each finding (C5.a) and whether one fix round was enough (C5.b): they need the history of the stop, the review and the reopenings.
- Whether the documentation step came before the goals (C6): it needs the events of that step.
- Whether the user really decided in the chat. A Guild record names the approver, but anyone can write the name (`owner-decision`).
- Whether the roster covers a plan. The roster is the agent files, and no row of Linear holds it.

## 7. Shift, brief and dashboard

Nothing here is read from rows. The file and git checks are run by the skill `guild:validate` from the project directory, as on Kumiai:

- S6 (the shift branch) and S.clean-tree (the working tree is clean before a shift) read git.
- D1 (the dashboard page exists and is whole) and D2 (it carries no raw error) read the file `.guild/dashboard.html`.

The checks that need the shift record (S1 to S5) and the checks that read SQL views or the database (B1, B2) are not checked on Linear.

**Cannot be asserted (shift, brief and dashboard)**

- The shift record beyond the comments on the Initiative: the shift events are not rows of Linear (`S`).
- That a brief wrote nothing: that needs a before and after comparison of the board (`B1`). The brief skill promises it and its rules say so.
- That every view still resolves: there are no SQL views, and the lists of the script stand in for them (`B2`).
- What the dashboard page looks like, and whether its numbers match the board.

## Coverage of docs/expectations.md

Every id of sections 3 to 7 of `expectations.md` is listed once. The second column says where the id runs on Linear.

| id | on Linear | reason |
|---|---|---|
| G1 | helper script | the links of every row |
| G2 | helper script | vocabulary and records; the local version check (`G2.version`) has no counterpart |
| G3 | helper script | the identifier of a requirement, a plan and a guild issue |
| G4 | helper script | the approval and review fields of the Guild record, and the stamps |
| G5 | helper script | the roll-up and the cancelled-work limits; the two checks that read SQL views are not checked |
| G6 | helper script | no plan out of turn |
| G7 | helper script | the reviewer built no plan of the project |
| G8 | helper script | issues and fix plans agree |
| G9 | helper script | only the cancel reason can be read: Linear keeps no event table |
| G10 | helper script | the library Documents |
| G11 | not checked | nothing was deleted: a deleted row leaves no gap in Linear that a read can see |
| C1.a | helper script | a project past draft is fully written |
| C1.b | helper script | dependencies stay inside their level |
| C2.a | not checked | needs the history of approvals and stops |
| C3.a | helper script | a plan carries its builder |
| C3.b | not checked | needs who built each plan over time |
| C3.c | not checked | needs a view of what ran at the same moment |
| C3.d | not checked | needs the order of the failure and the move |
| C4 | not checked | needs the history of the stop |
| C5.a | not checked | needs who reviewed and when |
| C5.b | not checked | needs the history of reopenings |
| C6 | not checked | needs the events of the documentation step |
| S1 | not checked | needs the shift events |
| S2 | not checked | needs the shift events |
| S3 | not checked | needs the shift events |
| S4 | not checked | needs the shift events |
| S5 | not checked | needs the shift events |
| S6 | skill (file or git) | file and git, run by the skill from the project directory |
| S.clean-tree | skill (file or git) | file and git, run by the skill from the project directory |
| B1 | not checked | needs a before and after comparison of the board |
| B2 | not checked | database only: there are no SQL views on Linear |
| D1 | skill (file or git) | file check, run by the skill from the project directory |
| D2 | skill (file or git) | file check, run by the skill from the project directory |

## What the helper script cannot prove

The script prints this list on every run as `not_checked`, and `guild:validate` prints it at the end of every report, passing or failing. A passing run is never proof of any of it.

- Who moved a status, and whether the agent that wrote a claim or a move is the one that did the work.
- Whether the owner really decided.
- The order of moves in time: a row holds the latest status, not the history of moves.
- Events, id gaps and deleted rows: Linear keeps no event table.
- Everything that needs a history: C2.a, C3.b, C3.c, C3.d, C4, C5.a, C5.b and C6.
- The shift record, the brief promise and the SQL views (S1 to S5, B1, B2).
