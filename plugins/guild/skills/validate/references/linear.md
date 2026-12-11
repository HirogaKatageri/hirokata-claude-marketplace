# Validate on Linear (`backend: linear`)

Read this only when `.guild/config.yaml` says `backend: linear`. On the local board and on Kumiai
nothing here is read, and no call to Orca or to a Linear tool is made. Never open `.guild/guild.db`.

The specification is `expectations-linear.md`, next to this file. Each breach there has a `Means:`
line (its condition) and a `Closes:` line (what fixes it).

**Read-only, on every path.** Validate writes nothing to Linear: no issue, comment, label, status,
Project, Initiative or Document, and no repair of a breach. A breach is reported and the owner
decides. The report says so.

## Steps

Load `guild:warehouse`, then its `references/linear.md` (0.1 to 0.6, 1.8, 4.22 and 4.23). Then, in order:

1. **Setup, in its read-only form.** Run the setup check of `guild:guild-workflow` (`references/planning.md` Step 1) on
   Linear (steps a to g of the warehouse `linear.md` 0.6). It only reads: do not create a label and do
   not write the config. When Orca or the Linear MCP tools are not connected, or the team is not
   found, print the setup message of that step word for word, stop, and run nothing else.
2. **One tool prefix for the whole run, and the team of `.guild/config.yaml`** (warehouse `linear.md`
   0.1 and 0.2). Use read calls only: `orca linear` list and read commands, and the Linear MCP get and
   list tools.
3. **Fetch the rows with the validate read of recipe 4.22.** Page every read to the end, cursor until
   there is none. Read the rows in guild words (1.8.1) and work out the breaches of 1.8.4, each by its
   `Means:` line (recipe 4.23), with `breaches`, `checked`, `not_checked` and `ok`.
   **A call that fails or a page that is cut short stops the run:** report the error and stop. Never
   report a pass, and never report a breach, from a partial set of rows.

| Invocation | What runs on Linear |
|---|---|
| `validate` | The global invariants (`G1` to `G11`): print the lines of the `G` ids of `breaches`. Say which ones the specification marks as not checked |
| `validate check-in` | The globals, then the ids the coverage table marks `rows check`. An id it does not mark as run on Linear is reported as **not checked on Linear**, never guessed |
| `validate --fixture <name>` | **Not on Linear.** A fixture loads into a scratch local file, never into a Linear team. Say so and stop, or run it on the local board when the user asks |

Work out every group of checks on every run. Print the groups the invocation asks for, and say which
groups you left out. Every id that reads SQL views or the database is **not checked on Linear**.

## Report

Name the target (the team key, and the Initiative or Project scope that was read) and say `READ-ONLY`
first. Print every breach verbatim as `[breach, row key, detail]`, grouped by id, with one line saying
what it means and what closes it, read from the specification (do not retype it). Row keys are Linear
identifiers. Never turn a failure into a count.

A project the owner is reviewing (`for-human-review`, the Project status `In Review`) is a breach only
when a check says it is unsound, and validate never moves it. A board with no goal, no project or only
draft projects returns nothing for the checks that need rows: say so.

**Not checked on Linear.** Print this list at the end of **every** run, passing or failing, so that
green is never read as proof. It names at least:

- who moved a status (a move comment names an actor, and it is not proof);
- every check that needs an event history: events written by triggers, id gaps, a verb written by hand;
- the checks that are local only: the version, and the progress views;
- whether the owner really decided;
- whether the roster covers a plan.

The complete list is the coverage table of `expectations-linear.md` and the `not_checked` list of the
warehouse `linear.md` 1.8.4.

## Rules

The rules of the skill hold, with no new rule: read-only on every path; the specification is the
source, so fix a wrong assertion in `expectations-linear.md`, not here; never write Linear to make an
assertion pass; any printed row is a failure; and the empty output of a healthy board still shows the
"Not checked on Linear" list.
