<!-- Part of the guild:check-in skill. SKILL.md links here at the step that needs it. -->

# Check-in: Steps 7 and 8, goals and wrap up

Steps 7 and 8 of the guild:check-in skill: offer to close goals that may be complete, then write the session summary and stamp the check-in.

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

**On `backend: linear`** the script lists the complete goals, and a standing goal is marked as
`board-linear.md` § *Standing goal* says. The orchestrator applies the move of an Initiative, and the
board never closes one by itself (§ *Goals that may be complete (Step 7)*).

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

**On `backend: linear`** apply the roll-up once, then stamp `last-checkin` last as a comment on the
Initiative. The summary gains `waiting for human review: {n}` (`board-linear.md` § *Wrap up (Step 8)*).
