# Plugin 11.4.0 (patched in 11.4.1): Kumiai 4.1 and the For Human Review status

Plugin version 11.4.0 teaches the guild one new thing: the project status `for-human-review`, which
Kumiai 4.1.0 adds. This page says who sees a difference, what the difference is, and what you do
about it. **Nothing needs upgrading by hand.** There is no schema step and no data step, and the
local schema stays at version 13.
(Plugin 11.5.0 later moved the local schema to version 14 for a different reason: see
[`migration-v11-5.md`](./migration-v11-5.md). Everything below is as 11.4.x wrote it.)

## Who sees a difference

| Your board | What changes |
|---|---|
| **Kumiai server, contract 4.1 or later** | After review and documentation, a project waits for you. See below. |
| **Kumiai server, contract 4.0.0** | Nothing. The guild finishes a project as `done`, as in 11.3.0. |
| **Local `tursodb` board** | Nothing. The guild finishes a project as `done`, as before. |
| **Kumiai server, contract 3.x** | Still refused, as in 11.3.0. |

The guild decides this once per session. It reads the `contract` the server reports in `whoami` and
passes the whole `whoami` result to `skills/warehouse/scripts/contract-gate.py` on stdin (never inside
a double-quoted shell argument, because the contract string comes from the server). A local board never calls the server, so it
is always `done`.

## What changes on a Kumiai 4.1 or later server

- **A finished project waits for you.** When a project is reviewed and documented, the guild makes one
  `update_project` call that sets the status `for-human-review` and stamps `documented_at` in the same
  call. If you gave a pull request address, the guild sends it with the call, and the Kumiai web app
  shows it. The address must be https, have a host, have no space or control character, have no `@`
  in the host and be at most 500 characters. **An address the server would refuse is left out and
  reported**, never corrected, so that it cannot cost the whole finishing call.
- **A refused finishing call is retried, not redone.** If the server refuses the call, the project
  stays `done` and reviewed, with `documented_at` empty. The next session starts no new librarian
  only when the project has at least one doc and every doc is at least as new as the project's
  `reviewed_at` (and the docs read back). Then it makes the finishing call again, once. In every
  other case the librarian runs. **A project you sent back always gets its docs refreshed** in the
  fix round. A second refusal is reported in the server's words, and the guild never falls back to a
  plain `documented_at` stamp. (This time rule is from 11.4.1; 11.4.0 skipped the librarian whenever
  docs existed, which was wrong after a Send back. Nothing to upgrade by hand.)
- **It is not done.** The brief, the dashboard and the reports say "N for review". The goal that holds
  the project does not close. A project or plan that depends on it stays blocked. The guild adds no
  plan to it, starts no agent for it and does not move it.
- **You clear it, the guild never does.** In the Kumiai web app:
  - **Mark done** moves it to `done`. The review and documentation stamps stay.
  - **Send back** needs a reason. The project goes to `in-progress`, the three stamps (reviewer,
    review time, documentation time) are cleared, and the approval and the review count stay.
  - You can also cancel it, with a reason. The guild cancels a waiting project only when you are
    there in a check-in and say to drop it.
- **After a Send back.** The next check-in or shift finds it at its start (Step 1.3): a project that
  is `in-progress`, not reviewed, whose latest `sent-back` event is newer than its latest `moved`
  event. The guild reads the event ids only, not the `moved` payload. It files your reason once as
  one open issue, runs one round of fix plans with a new reviewer, then documents the project and
  finishes it again. A shift does the same.
- **A Send back can leave a project at the round cap.** A project gets two review rounds. If it comes
  back after the second, the guild writes no fix plans and runs no third review. It gives you every
  open issue and your reason, and stops for that project. It never raises the count by hand and never
  closes an issue to get past the cap. You settle it.
- **A project sent back before it has a fix plan** shows as `reopened-without-fix-plan` in
  `guild:validate`. That is expected, not a fault.
- **New things you may see.** `guild:validate` can report `for-human-review-unsound` (a waiting
  project that is not reviewed and documented, or that has live work under it). The `sent-back` event
  keeps your reason.

## What does not change

- On a **local board** and on a **Kumiai 4.0.0 server** the guild finishes a project as `done` after
  review and documentation, exactly as in 11.3.0. A 4.0.0 server would refuse the new status, so the
  guild never sends it there.
- **There is no schema 14 in this release.** The local schema stays at version 13 because no table changed. (Plugin 11.5.0 adds schema 14.)
  `schema.sql`, the check-in scripts, `board-sql.md`, `brief.sql` and `dashboard.sql` are as in 11.3.0.
  The local board has no such status, no pull request column and no view for it.
- The status is for projects only. A goal, a requirement and a plan never have it.
- `import_guild` of a local board works as before. A local file holds no waiting project, and a pull
  request address is never imported.

## Nothing to upgrade

- **Local board:** do nothing. Check-in does not offer an upgrade for 11.4.0.
- **Kumiai board:** the server holds the board. Use a 4.1.0 or later server if you want the status.
  There is no data step. A workspace that already has projects needs no change.
- Plugin version (11.4.0) and schema version (13) differ on purpose: the schema version moves only
  when a table changes. See [`migration-v11-3.md`](./migration-v11-3.md).

## An older guild plugin on a 4.1 server

Plugin 11.3.0 keeps working on a Kumiai 4.1 server. It never produces the new status: it finishes a
project as `done`, as before. If you mark a project for human review by hand, 11.3.0 sees a status it
does not know. Update to 11.4.0 so the guild reads it, reports it and handles a Send back.

## To go back

Install plugin 11.3.0. Nothing on a local board needs undoing. On a Kumiai board, clear any
project that waits (Mark done or Send back) first, so that no project sits in a status the older
plugin does not know.

## What was checked, and what was not

Run for this release, free and offline: `evals/board/schema-check.sh`, `evals/board/upgrade-check.sh`
and the new `evals/board/kumiai-42-check.sh` (the gate table of `contract-gate.py`, the dashboard on
4.0.0 and 4.1 data, the plugin text, that `schema.sql` and schema version 13 are unchanged, and one
version in every place). Not run, because they need a live model or server: the model-driven evals
(`evals/board/run.sh`, `evals/triggers/`, `evals/behaviour/`) and any `check_invariants` call against a
real Kumiai 4.1 server. They are not claimed as passed.

See also [`architecture.md`](./architecture.md) (where the status sits in the project life cycle),
`skills/warehouse/references/kumiai.md` (sections 0.6 and 3.5) and the
[changelog](../CHANGELOG.md).
