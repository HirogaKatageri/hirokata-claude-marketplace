<!-- Part of the guild:check-in skill. SKILL.md links here at the step that needs it. -->

# Check-in: dropped work

How the orchestrator cancels work that will not be built, and brings it back. Rule 9 of the check-in skill points here.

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
- **On `backend: linear`** there is no cascade and no automatic issue closing: you cancel the children
  and close the issues yourself (`board-linear.md` § *Cancel work*, *Bring cancelled work back*, *Close
  or reopen an issue*).
