# Plugin 11.5.0: Kumiai 4.2 and local schema 14

Plugin version 11.5.0 teaches the guild one rule: **cancelled work closes its issues.** When you
cancel a project, requirement or plan, the board itself moves its open and in-progress issues to
`wontfix`, with a reason, and no count of open issues includes them any more. Kumiai contract 4.2.0
has this rule on the server. A local board gets it through **schema version 14**. This page says who
needs to act, what the upgrade does, what changes in behaviour and how to undo it.

## Two version numbers, on purpose

- The **plugin version** (11.5.0) moves with the plugin: every release changes it.
- The **schema version** (14) moves when the rules of the local board change. Version 14 adds no
  table and no column, so it changes only views and triggers, and closes some issues.

Plugin 11.5.0 needs a local board at schema version 14, or a Kumiai server that reports contract 4.x.
It uses the new tools only when the server reports 4.2.0 or later.

## Who needs to act

| Your board | What you do |
|---|---|
| **Local board at version 13** (`backend: local`, `.guild/guild.db`) | Accept the upgrade that check-in offers. Check first with `tursodb .guild/guild.db "SELECT version FROM schema_version"`. |
| **Local board at version 12 or 11** | The earlier upgrades come first: 11 to 12 by hand ([`migration-v11-2.md`](./migration-v11-2.md)), then 12 to 13 ([`migration-v12-1.md`](./migration-v12-1.md)), then this one. Check-in and shift stop on 11 and name the script. |
| **A new local board** | Created at version 14. Nothing to do. |
| **Kumiai server, contract 4.2.0 or later** | Nothing. The server did its own migration (0013), which closed the issues of work that was already cancelled. The guild uses `close_issue` and `reopen_issue` from now on. |
| **Kumiai server, contract 4.0.x or 4.1.x** | Nothing. The guild keeps the old way to drop an issue (`update_issue` to `wontfix`, with the reason in the body) and never calls the new tools. A cancel on such a server closes no issue. |
| **Kumiai server, contract 3.x** | Still refused, as in 11.3.0. |
| **A board below version 11** | Still a fresh start: see [`migration-v11.md`](./migration-v11.md). |

A plugin at 11.4.x keeps working against a 4.2.0 server. It just does not know the new rule: it does
not use the new tools, and it may count an issue that a cancel closed as work to look at, until you
update the plugin.

**The `for-human-review` project status is still Kumiai only.** The local board at version 14 has
no such status, as at 13.

## How it is offered or run

- **Check-in** sees a version 13 board and asks. Choose the upgrade to version 14.
- **A shift** runs the upgrade without asking and says so in its report. If the upgrade fails, the
  shift stops and shows the message.
- **New-goal, brief and dashboard** run on a version 13 board and print one line that says check-in
  upgrades it to 14. On version 12 and below they stop with a message that points to check-in. They
  never run the upgrade.
- **By hand**, from the project root:

  ```bash
  export PATH="$HOME/.turso:$PATH"
  bash "<plugin folder>/skills/check-in/scripts/upgrade-13-to-14.sh"
  ```

Never apply `schema.sql` to a version 13 board before the upgrade. The new triggers would be in place,
but the issues that are already open on cancelled work would stay open, and the version would stay at
13.

## What the upgrade does

1. Checks that the board is local, at version 13, and that no other process has it open. If another
   process holds the file, it stops and changes nothing. A board at 12 or 11 is refused, with a
   pointer to the earlier upgrade.
2. **Backs the board up** to `.guild/guild.v13.db`. An existing backup that reports version 13 is
   kept as it is and never replaced. The script also adds `guild.v*` to `.guild/.gitignore`.
3. Copies the board to `.guild/guild.v14-work.db` and does all the work there. It creates the views
   and triggers of version 14 from `schema.sql`, then **closes every issue that is `open` or
   `in-progress` and whose own project, requirement or plan is already `cancelled`**, and sets the
   version to 14. A row `upgrade-v14` in `guild_state` records the upgrade, with the number of
   issues it closed.
4. Checks the copy: version 14, no broken foreign key, every row as before (except the new events
   and the record), no goal, project, requirement or plan moved, only the expected issues changed
   (status and `updated_at`), each with one `moved` and one `closed` event, the same tables, views,
   triggers and indexes as a fresh version 14 board, and `v_brief` runs.
5. Only then replaces `.guild/guild.db` with the copy.

The live board is never edited in place. If the upgrade stops part way, the board is still at
version 13 and you can run it again. If it already finished, a second run says
`already at version 14` and changes nothing. If the board was written to while the upgrade ran, it
stops with exit 4 and changes nothing.

The exit codes are: 0 done or already at 14, 1 the copy failed a check (board untouched), 2 not a
local guild board (a Kumiai or cloud config also gives 2), 3 not at version 13, 4 the board is in
use or changed while the upgrade ran, 5 the backup cannot be made or kept, 6 tursodb is missing.

## What the upgrade closes

Only issues that are `open` or `in-progress` and sit on cancelled work. For each one it writes the
ordinary `moved` event and then a `closed` event, with the actor `upgrade` (so you can tell it from a
person), `via` `cancel`, `from` (the status it had) and a reason that names the cancelled row, for
example `PROJ-004 was cancelled: dropped in favour of PROJ-007`. When the cancelled row has no
reason on record, the reason reads `PROJ-004 is cancelled`.

It leaves alone:

- an issue that is `done` or `wontfix`;
- an issue that is linked only by a fix plan (`fix_plan_id`) to a cancelled plan, and has no
  cancelled project, requirement or plan of its own;
- an issue on a `done` project under a cancelled goal.

Every closed issue keeps its `fix_plan_id` and `fix_ref`. No goal, project, requirement or plan
moves. A board with nothing to close gets no event.

Read what it closed:

```sql
SELECT subject_id, json_extract(payload, '$.reason') AS reason
  FROM event WHERE verb = 'closed' AND actor = 'upgrade' ORDER BY id;
```

## What changes after the upgrade

- **A cancel closes the issues of the cancelled work.** The `cancelled` event of the row you cancelled
  counts them as `issues` in `cascaded` (a zero is left out). A reopen of cancelled work reopens no
  issue.
- **An issue is dropped with a reason.** See `skills/check-in/references/board-sql.md`, *Close or
  reopen an issue*: the local equivalent of `close_issue` and `reopen_issue`.
- **An issue filed after a cancel is not closed.** `guild:validate` reports it as
  `issue-open-on-cancelled-work`, and check-in closes it with a reason.
- **Counts of open issues drop** by the issues a cancel closed. A fix round or a review step never
  plans a fix for such an issue.

## Going back

The backup is the board as it was. To go back to version 13 (and plugin 11.4.1):

```bash
mv .guild/guild.v13.db .guild/guild.db
```

Work done after the upgrade is not in the backup.

## Importing a version 14 board into Kumiai

Kumiai 4.2.0 reads guild schema versions 12 and 13 only. Version 14 changes no table and no column,
so a version 14 board has exactly the rows of a version 13 board. **Send it to `import_guild`
marked as `schema_version` 13.** The server closes the issues that are still open on cancelled
work as it imports, whatever the file says (actor `import`, counted in `issues_closed`), so a board
that was never upgraded gives the same result.

## A Kumiai board needs nothing

The Kumiai server owns its schema. Its migration 0013 added the rule and closed the issues of work
that was already cancelled. There is no data step, no switch and no call for you.
