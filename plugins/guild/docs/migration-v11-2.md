# Upgrading a local board from schema 11 to schema 12 (plugin 11.2.0)

Plugin version 11.2.0 removes the QA discipline and all end-to-end test creation. The board has
lost the three testing tables, so the **local board schema goes from version 11 to version 12**.
This page says who needs the upgrade, what it does, and how to undo it.

## Two version numbers, on purpose

- The **plugin version** (11.2.0) moves with the plugin: every release changes it.
- The **schema version** (12) moves only when the tables of the board change.

So the two numbers differ, and that is correct. Plugin 11.2.0 needs a board at schema version 12.

## Who needs it

- **A local board at version 11** (`backend: local`, `.guild/guild.db`) needs the upgrade. Check
  with `tursodb .guild/guild.db "SELECT version FROM schema_version"`.
- **A new board** is created at version 12. Nothing to do.
- **A board below 11** is still a fresh start. Nothing converts it:
  see [`migration-v11.md`](./migration-v11.md).
- **A Kumiai board** needs nothing. The Kumiai server was not changed and keeps its own schema.
  See the Kumiai note below.

## How it is offered or run

**Since guild 11.3.0 the upgrade from 11 to 12 is run by hand only.** Check-in and a shift stop on a
version 11 board and name the script. They no longer offer it or run it. Then run `upgrade-12-to-13.sh`
(check-in offers it, and a shift runs it, see [`migration-v12-1.md`](./migration-v12-1.md)).
New-goal, brief and dashboard also stop with a message. None of them reads a table that no longer
exists.

In plugin 11.2.0 it was different: check-in asked and offered **Upgrade to version 12**, and a shift
ran the upgrade without asking. That is history. The way to do it now is by hand.

- **By hand**, from the project root:

  ```bash
  export PATH="$HOME/.turso:$PATH"
  bash "<plugin folder>/skills/check-in/scripts/upgrade-11-to-12.sh"
  ```

Never apply `schema.sql` to a version 11 board before the upgrade. tursodb does not stop at an
error, and the old `issue` table would keep its old rules.

## What the upgrade does

1. Checks that the board is local, at version 11, and that no other process has it open. If another
   process holds the file, it stops and changes nothing.
2. **Backs the board up** to `.guild/guild.v11.db`. If that file already exists and reports
   version 11, it is kept as it is and never replaced. If it exists and is not a version 11 board,
   the upgrade stops. The script also adds `guild.v*` to `.guild/.gitignore`, so the backup stays
   out of git.
   When the script creates or changes that file it prints one line saying so, and a shift accepts
   that one change (only added `guild.v*` lines) as a clean working tree.
3. Copies the board to `.guild/guild.v12-work.db` and does all the work there:
   - Every `qa` issue is kept. Its `source` becomes `discovered` and its `body` starts with
     `Found by a QA pass. ` followed by the old body. Its `id`, `found_by`, severity, status,
     project, plan, fix fields and times do not change.
   - The tables `coverage`, `inspection` and `inspection_coverage`, the view `v_coverage_due` and
     the two triggers of those tables are removed. The `event` rows about coverage and inspection
     are deleted. Every other event is kept.
   - The `issue` table is rebuilt so it refuses source `qa`. Every view, trigger and index is
     created again from `schema.sql`.
   - A row `upgrade-v12` in `guild_state` records how many events were removed (`events_removed`)
     and how many of them sat below the newest kept event (`event_gap`). Expectation G11 reads
     `event_gap`, so the gap in the event ids is accepted and any other gap is not.
4. Checks the copy: version 12, no broken foreign key, no testing object left, no `qa` issue left,
   no row lost, and `v_brief` runs.
5. Only then replaces `.guild/guild.db` with the copy.

The live board is never edited in place. If the upgrade stops part way, the board is still at
version 11 and you can run it again. If it already finished, a second run says
`already at version 12` and changes nothing, makes no second backup, and exits without an error.

Just before the swap the script checks that the board was not written to since it started. If it
was, it stops with exit 4 and changes nothing, so a late write is never lost. If an older
`.guild/guild.v11.db` was already there, the script keeps it and says so: that backup may lack
recent work, so check it before you restore it. A config with `mode: cloud` is refused like a
Kumiai one.

The exit codes are: 0 done or already at 12, 1 the copy failed a check (board untouched), 2 not a
local guild board (a Kumiai or cloud config also gives 2), 3 not at version 11, 4 the board is in
use or changed while the upgrade ran, 5 the backup cannot be made or kept, 6 tursodb is missing.

## Restoring from the backup

To go back to version 11 and plugin 11.1.0:

```bash
mv .guild/guild.v11.db .guild/guild.db
```

Work done after the upgrade is not in the backup. The backup is a copy of the board at the moment
of the upgrade.

## What else changed in 11.2.0

The `qa-strategist` and `qa-tester` agents, the `guild:qa`, `guild:qa-artifacts` and
`guild:qa-mindset` skills, the `e2e` capability, expectation Q1 and the `qa` process of
`guild:validate`, and the coverage panels of the brief and the dashboard are gone. See the
[changelog](../CHANGELOG.md).

## Kumiai

Version 11.2.0 works with Kumiai 3.x only. Kumiai is now 4.0.0, so Kumiai boards need guild 11.3.0
(coming). The Kumiai server (contract 3.0.0) was not changed, so a 3.x Kumiai board needs no upgrade and the
contract gate stays 3.x. The plugin no longer uses the Kumiai tools `upsert_coverage`,
`create_inspection`, `update_inspection` and `set_inspection_verdict`, nor the view
`v_coverage_due`, and no longer files issues with source `qa`. The server still has them.

`import_guild` into Kumiai needs a schema version 11 file until the Kumiai server follows. A local
version 12 board cannot be imported as it is. The backup `.guild/guild.v11.db` can be imported, but
it does not hold any work done after the upgrade.
