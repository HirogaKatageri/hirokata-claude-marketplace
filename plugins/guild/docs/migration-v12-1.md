# Plugin 11.3.0: schema 12 to 13, and the Kumiai contract 4

Plugin version 11.3.0 adds the `cancelled` status, a goal switch (`auto_close`) and a goal that
closes itself. A local board therefore goes **from schema version 12 to version 13**, and the Kumiai
backend needs a server with contract 4. This page says who needs to act, what the upgrade does, what
changes in behaviour and how to undo it.

## Two version numbers, on purpose

- The **plugin version** (11.3.0) moves with the plugin: every release changes it.
- The **schema version** (13) moves only when the tables of the board change.

So the two numbers differ, and that is correct. Plugin 11.3.0 needs a local board at schema
version 13, and a Kumiai server that reports contract 4.x.

## Who needs to act

- **A local board at version 12** (`backend: local`, `.guild/guild.db`) needs the upgrade. Check with
  `tursodb .guild/guild.db "SELECT version FROM schema_version"`.
- **A local board at version 11** is upgraded to 12 by hand first (`upgrade-11-to-12.sh`, see
  [`migration-v11-2.md`](./migration-v11-2.md)), then by check-in to 13. Check-in and shift stop on
  it and name the script. A shift never runs the 11-to-12 script.
- **A new board** is created at version 13. Nothing to do.
- **A board below 11** is still a fresh start: see [`migration-v11.md`](./migration-v11.md).
- **A Kumiai user on a 3.x server** cannot use plugin 11.3.0. The plugin stops at its first call with
  a message. Use a server with contract 4.x, or stay on plugin 11.2.
- **A Kumiai user on a 4.x server** needs nothing on the board. The server owns its own schema.

## How it is offered or run

- **Check-in** sees a version 12 board and asks. Choose the upgrade to version 13.
- **A shift** runs the upgrade without asking and says so in its report. If the upgrade fails, the
  shift stops and shows the message.
- **New-goal, brief and dashboard** stop with a message that points to check-in. They never run the
  upgrade.
- **By hand**, from the project root:

  ```bash
  export PATH="$HOME/.turso:$PATH"
  bash "<plugin folder>/skills/check-in/scripts/upgrade-12-to-13.sh"
  ```

Never apply `schema.sql` to a version 12 board before the upgrade. tursodb does not stop at an
error, and the old tables would keep their old rules.

## What the upgrade does

1. Checks that the board is local, at version 12, and that no other process has it open. If another
   process holds the file, it stops and changes nothing.
2. **Backs the board up** to `.guild/guild.v12.db`. An existing backup that reports version 12 is
   kept as it is and never replaced. The script also adds `guild.v*` to `.guild/.gitignore`.
3. Copies the board to `.guild/guild.v13-work.db` and does all the work there: it rebuilds `goal`,
   `project`, `requirement` and `plan` so `cancelled` is a valid status (and a cancelled project may
   have no approval), adds `goal.auto_close` with the value **1 on every goal**, and creates the
   views, triggers and indexes of version 13 again from `schema.sql`. No event is written, no
   `updated_at` changes, and no goal is closed or reopened by the upgrade. A row `upgrade-v13` in
   `guild_state` records the upgrade.
4. Checks the copy: version 13, no broken foreign key, every row and every event as before, the
   same tables, views, triggers and indexes as a fresh version 13 board, and `v_brief` runs.
5. Only then replaces `.guild/guild.db` with the copy.

The live board is never edited in place. If the upgrade stops part way, the board is still at
version 12 and you can run it again. If it already finished, a second run says
`already at version 13` and changes nothing. If the board was written to while the upgrade ran, it
stops with exit 4 and changes nothing.

The exit codes are: 0 done or already at 13, 1 the copy failed a check (board untouched), 2 not a
local guild board (a Kumiai or cloud config also gives 2), 3 not at version 12, 4 the board is in
use or changed while the upgrade ran, 5 the backup cannot be made or kept, 6 tursodb is missing.

## After the upgrade: standing goals

Every goal now has `auto_close` 1, so **the board closes it by itself** when all its projects are
done or cancelled and every done project is documented. A goal that must never close (for example
"keep pages fast") is a standing goal: switch it off, once:

```sql
UPDATE goal SET auto_close = 0 WHERE id = 'GOAL-003' RETURNING id, auto_close;
```

Do it before the last project of that goal is documented. A goal that was `done` stays done.

A goal that was already complete before the upgrade stays open: the upgrade closes no goal, and the
board closes a goal only when a project changes. `v_goals_complete` lists it. Close it by hand if you
agree:

```sql
UPDATE goal SET status = 'done' WHERE id = 'GOAL-00N' AND status IN ('open', 'in-progress') RETURNING id, status;
```

The upgrade names such goals when it ends. The same holds for a goal you reopen.

## After the upgrade: work dropped with `[DROPPED]`

Before 11.3.0, work that would not be built was renamed with a `[DROPPED]` prefix and left open. After
the upgrade those rows are live work again: they show up as open, ready or waiting. Cancel them, with
a reason, and take the prefix off. Do these steps in this order.

1. **Standing goals first.** Cancelling the last open project of a goal can close the goal. Switch
   `auto_close` off on a standing goal before you cancel anything under it (the section above).
2. **Find the rows.** Look in all four tables:

   ```sql
   SELECT 'goal' AS level, id, status, title FROM goal WHERE title LIKE '[DROPPED]%'
   UNION ALL SELECT 'project', id, status, title FROM project WHERE title LIKE '[DROPPED]%'
   UNION ALL SELECT 'requirement', id, status, title FROM requirement WHERE title LIKE '[DROPPED]%'
   UNION ALL SELECT 'plan', id, status, title FROM plan WHERE title LIKE '[DROPPED]%';
   ```

3. **Cancel each one with a reason, at the highest level that was dropped.** A project cancels its
   requirements and plans that are not done, and a goal cancels its projects. Use the recipe of
   `skills/check-in/references/board-sql.md` (*Cancel work*): write the `cancel` row with the reason,
   then the move, then delete the `cancel` row. Keep the reason on one line, without a single quote.
   This is one full example for a project:

   ```sql
   PRAGMA foreign_keys = ON;
   UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';
   INSERT OR REPLACE INTO guild_state (key, value)
   VALUES ('cancel', json_object('key', 'PROJ-004', 'reason', 'Dropped before 11.3.0'));
   UPDATE project SET status = 'cancelled'
    WHERE id = 'PROJ-004' AND status NOT IN ('done', 'cancelled')
   RETURNING id, status;
   DELETE FROM guild_state WHERE key = 'cancel';
   ```

   Use the table of the level for a goal, a requirement or a plan. Zero rows back, or an error line,
   means nothing was cancelled.
4. **Take the prefix off.** `[DROPPED]` is 9 characters, so the title starts at the 10th. `ltrim`
   removes the space after it:

   ```sql
   UPDATE project SET title = ltrim(substr(title, 10))
    WHERE id = 'PROJ-004' AND title LIKE '[DROPPED]%'
   RETURNING id, title;
   ```

   Do the same for every row you cancelled, with its own table.

On a Kumiai board these are the same data steps (contract 8.2): `update_project` with `status:
cancelled` and a `reason`, then `update_project` with the new `title`. A requirement or plan has its
own `update_*` call.

## What changes in behaviour

- **Cancel, do not rename.** Work that will not be built is cancelled with a reason of 1 to 500
  characters. The reason is kept in the `cancelled` event. Cancel a whole project at the project: the
  cascade cancels its requirements and plans that are not done. Work you want back is reopened
  (a project returns to `draft` and needs your approval again).
- **Goals close by themselves** unless `auto_close` is off. Check-in offers every complete goal that
  is still open to you, whatever its switch says. A shift never closes a goal.
- **The fix round.** A done project goes back to `in-progress` first, clearing `reviewed_by`,
  `reviewed_at` and `documented_at`, then the fix plans run. A plan cannot start in a done project.
- **The brief and the dashboard** show "N cancelled" beside their counts, and the reasons of the
  latest cancels.
- **New-goal** asks one question: is this a standing goal.

## Restoring from the backup

To go back to version 12 and plugin 11.2:

```bash
mv .guild/guild.v12.db .guild/guild.db
```

Then install plugin 11.2. Work done after the upgrade is not in the backup: it is a copy of the
board at the moment of the upgrade.

## Kumiai

- **The gate.** Plugin 11.3.0 accepts a server whose contract starts with `4.` and refuses 3.x and
  every other major, with a message that says what to do.
- **A `CONFLICT` can be a deadlock.** When its message says nothing was written and to retry, the
  skills repeat the call. `claim_plan` is refused on a done project, which is why a fix round moves
  the project back to `in-progress` first.
- **Importing a local board** (`import_guild`, once, into an empty workspace). This is the note
  from `skills/warehouse/references/kumiai.md` 4.27:
  - The server reads `schema_version` **12** files only. A schema 11 file is refused with the way
    forward.
  - A file that names a `coverage`, `inspection` or `inspection_coverage` table, or an issue of
    source `qa`, is refused. Cancelled rows and their events import as the file has them, and a live
    row under a cancelled parent is refused (run `guild:validate` on the local board first).
  - **The importer does not read `auto_close`** (it is known to the Kumiai guild as ISSUE-075), so
    every imported goal gets `auto_close` true. After an import, set `auto_close` to false on your
    standing goals with `update_goal`, before a project of the goal changes.
  - The contract does not say which `schema_version` the exporter writes for a board at 13. If the
    server refuses a file that says 13, tell the server owner and do not edit the number by hand.
    Export a version 12 file instead (before the upgrade, or from the `.guild/guild.v12.db`
    backup).
  - **For the server owner:** the plugin goal table has `auto_close` now, so the importer can read
    it, and the plugin needs to know which `schema_version` the exporter writes for it.
- **Plugin and server pair up by major.** A later Kumiai version may add tools. The plugin does not
  call a tool its guide does not name.

See the [changelog](../CHANGELOG.md) for the full list.
