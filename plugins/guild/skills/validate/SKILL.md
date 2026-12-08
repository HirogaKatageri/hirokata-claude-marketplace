---
name: validate
description: >
  This skill should be used when the user asks to "validate the guild", "check the
  guild", "does this match expectations", "run the expectations", "validate the board",
  "check the invariants", "verify the board", "did that actually land", "check the board
  against expectations", or wants to know whether what a skill just did matches what was
  required. Runs the SQL assertions in docs/expectations.md against the local board (or asks
  the Kumiai server to run them): the global invariants by default, one process on request, or
  a fixture in a scratch board.
  Reports every failure with the offending rows.
version: 2.0.0
user-invocable: true
allowed-tools: Bash(tursodb *), Bash(awk *), Bash(bash *), Bash(git *), mcp__plugin_guild_kumiai__*, mcp__kumiai__*, mcp__claude_ai_kumiai__*
---

# Validating the guild

`docs/expectations.md` is the specification. Every expectation in it is a SQL assertion (or a
short shell check) that prints **nothing when the board is healthy** and prints the offending
rows when it is not. This skill runs them and reports what holds.

If `.guild/config.yaml` says `backend: kumiai`, the assertions run on the server: go to **On
Kumiai** at the end of this page, and never open `.guild/guild.db`. The rest of this page is the
local board.

**Read-only by default. Say so in the report.** Only `--fixture` writes, and only into a
scratch file.

## The surface

| Invocation | What runs |
|---|---|
| `validate` | The global invariants `G1` to `G11`. They hold whatever just ran. |
| `validate <process>` | The globals, then that process's section. |
| `validate --fixture <name>` | Loads a fixture into a scratch board, then runs the globals on it. |

| Process | Ids run after the globals |
|---|---|
| `check-in` | `C1.a` to `C6` (section 4) |
| `shift` | the check-in ids, then `S1` to `S6` (section 5) |
| `brief` | `B1`, `B2` (section 6) |
| `dashboard` | `D1`, `D2` (section 7) |

`<name>` is one of `empty`, `drafting`, `proposed`, `stopped`, `building`, `review-ready`,
`reviewed`, `cancelled`, `messy`, `cancel-faults`, `version-12`, `version-13` (`docs/expectations-fixtures.md`).
The fixture `upgrade-gap` is in that file too, but it is a G11 walk-through, not a board to load
here: `evals/board/upgrade-check.sh` covers it.

**Cancelled work, the goal switch and the issues of cancelled work.** These assertions came with
schema version 13, and the two on issues with schema version 14 (each is in the section of its id, and
returns nothing on a healthy board):

| Breach name | Id | What it means |
|---|---|---|
| `cancelled-no-event` | G9 | A goal, project, requirement or plan is `cancelled` with no `cancelled` event that has a reason: its status was set by hand, or the row was inserted as cancelled. **A cancelled row without a `cancelled` event is a breach.** |
| `cancelled-event-without-move` | G9 | A `cancelled` event with no move to `cancelled` before it: written by hand, or twice. **Local only.** |
| `closed-event-without-move` | G9 | A `closed` event (an issue closed as `wontfix`) with no move to `wontfix` before it: written by hand, or twice. **Local only.** |
| `wontfix-move-without-closed` | G9 | An issue moved from `open` or `in-progress` to `wontfix` and no `closed` event follows it, after the board's first `closed` event (older moves of an upgraded board are not held to it). The trigger writes both, so a missing one means it was bypassed. **Local only.** |
| `issue-open-on-cancelled-work` | G5 | An issue that is `open` or `in-progress` while its own plan, requirement or project is `cancelled`: it was filed after the cancel, because a cancel closes the issues that exist. Close it with a reason (`board-sql.md` or `board-kumiai.md`, *Close or reopen an issue*). **On Kumiai it exists from contract 4.2.0 only** (a 4.0.x or 4.1.x server never returns it); on the local board it exists from schema 14. |
| `cancelled-parent-live-child` | G5 | A cancelled goal, project or requirement has a child that is not done or cancelled. |
| `progress-counts-cancelled` | G5 | A progress view (`v_requirement_progress`, `v_project_progress`, `v_goal_progress`) counts cancelled work in its total, or its cancelled count differs from the tables. **Local only.** |
| `cancelled-work-listed` | G5 | `v_plans_ready` or `v_plans_blocked` lists a cancelled plan, or a plan of a cancelled requirement or project. **Local only.** |
| `requirement-done-no-plans`, `project-done-no-requirements` | G5 | Done needs at least one done child: a requirement whose plans are all cancelled is not done, and neither is a project whose requirements are all cancelled. |
| `schema-version` | G2 | The board is not at version 14. A version 13 board fails here and the detail points to `upgrade-13-to-14.sh`; a version 12 board points to `upgrade-12-to-13.sh` and then `upgrade-13-to-14.sh`. |
| `for-human-review-unsound` | G5 | **Kumiai 4.1 or later only.** A project that waits for human review lacks `reviewed_by`, `reviewed_at` or `documented_at`, or its goal is `done` or `cancelled`, or a requirement or plan of it is still live. The local board has no such status, so this breach exists only on a Kumiai server. |

**Some assertions are local only.** The rows marked "Local only" above, and the done-plan exemption in G6
(a done plan of a project that was approved before is not out of turn), run on the local board and are
not in the Kumiai list. On Kumiai, `check_invariants` does not run them, so `validate` on a Kumiai board reports
them as **not checked on Kumiai** and never as passed. Their detail is in `docs/expectations.md`
(*Two version numbers, kept apart*).

**Cancelled work is legal.** It is not held to the rules of work that runs: a cancelled plan needs no
builder, a cancelled project needs no approval or review, a cancelled requirement needs no plan, and
done work under a cancelled parent is fine. Do not report those as breaches. The progress views skip
cancelled work too.

## Running it

**The doc is the source.** Never retype or paraphrase an assertion. A second copy of a rule is the
failure this skill exists to catch. Extract it:

````bash
export PATH="$HOME/.turso:$PATH"
DOC="${CLAUDE_PLUGIN_ROOT}/docs/expectations.md"
DB=${DB:-.guild/guild.db}
WORK=$(mktemp -d)
# prints the block language on the first line, then the first fenced block under "### <id> "
extract() { awk -v id="$1" '$0 ~ "^### " id " " {f=1; next}
    f && /^```(sql|bash)$/ && !c {c=1; sub(/^```/, ""); print; next}
    c && /^```$/ {exit}
    c {print}' "$DOC"; }
ids() { grep -oE "^### $1[0-9.a-z]* " "$DOC" | cut -c5- | tr -d ' '; }   # ids G, ids C, ids S ...
run_id() {
  extract "$1" > "$WORK/$1.raw"; lang=$(head -1 "$WORK/$1.raw"); tail -n +2 "$WORK/$1.raw" > "$WORK/$1.body"
  if [ "$lang" = sql ]; then out=$(tursodb -q -m list "$DB" < "$WORK/$1.body" 2>&1)
  else out=$(bash "$WORK/$1.body" 2>&1); fi
  if [ -z "$out" ]; then echo "$1 PASS"; else echo "$1 FAIL"; echo "$out"; fi
}
for id in $(ids G); do run_id "$id"; done      # then: for id in $(ids C); do ...  for a process
````

Notes on the blocks:

- `sql` blocks run with `tursodb -q -m list` against the board. Output is the failure.
- `bash` blocks (`B1`, `B2`, `D1`, `D2`, `S6`) run from the project directory and read
  `.guild/guild.db` and `.guild/dashboard.html`. **They cannot run against a fixture.** In
  `--fixture` mode run only the `sql` blocks and say the rest were not run.
- **The exit code is not evidence.** tursodb errors print on standard output and do not stop a
  script. An error line is a failure, so any output at all is one.
- **Never cut a result on `|`.** Board text carries pipes and newlines.
- A version 12 or 13 board fails `G2` (`schema-version`): it needs the upgrade to version 14
  (`upgrade-12-to-13.sh` and then `upgrade-13-to-14.sh`, or the second alone), which `guild:check-in`
  offers (a version 11 board is upgraded to 12 by hand first, see `docs/migration-v11-2.md`). Do not
  report the other results as a clean board. On the live board `validate` never runs an upgrade: to
  try one, copy `.guild` to a scratch folder and run the upgrade script from inside that folder (the
  script works on the `.guild/guild.db` of the folder it is run in, and takes no argument).
- `S5` is meaningful only right after a shift ends. Run it then, and say so otherwise.
- `S1` to `S5` return nothing on a board that never had a shift. Say that, so an empty pass is
  not read as proof.

## The fixture path (this one writes)

`validate --fixture messy` seeds a known board so an assertion means the same thing twice.

1. **Never load into `.guild/guild.db`.** The target is `$(mktemp -d)/fixture.db` with
   `schema.sql` applied. Refuse any other target that already holds a `goal`, `project` or
   `event` row.
2. **Say which file will be written before loading it.** It is the one path here that writes.
3. Apply the schema, then the seed (none for `empty`). The seed is the first `sql` block under
   `## <name>` in `docs/expectations-fixtures.md`:

   ````bash
   DB=$(mktemp -d)/fixture.db
   tursodb "$DB" < "${CLAUDE_PLUGIN_ROOT}/schema.sql" > /dev/null
   if [ "$NAME" != empty ]; then
     awk -v n="$NAME" '$0=="## " n {f=1; next} f && /^```sql$/ && !c {c=1; next} c && /^```$/ {exit} c {print}' \
       "${CLAUDE_PLUGIN_ROOT}/docs/expectations-fixtures.md" > "$DB.seed.sql"
     out=$(tursodb "$DB" < "$DB.seed.sql" 2>&1); [ -z "$out" ] || echo "LOAD FAILED: $out"
   fi
   ````
4. A seed prints nothing when it works. Any output is an error. Run the fixture's sanity query
   from the fixtures file and compare it to the stated result.
5. Run `G1` to `G11` and the `sql` ids of the process under test with `DB` set to the scratch
   file. **Every fixture except `messy`, `cancel-faults`, `version-12`, `version-13` (and `upgrade-gap`, see above) must return zero rows.** Those four must fire exactly
   the assertions their sections name. If it does not, the assertion is broken, not the board.
6. Delete the scratch file when done.

## Reporting

Name the target and the sections, and state the read-only fact first:

```
Validated .guild/guild.db against the globals and check-in. READ-ONLY, nothing was written.

  G1 PASS   G2 PASS   G3 PASS   G4 PASS   G5 FAIL   ...   C3.a FAIL
  G5   requirement-done-plan-not-done | REQ-002 | PLAN-004

2 of 17 assertions failed. REQ-002 is done but PLAN-004 is not. A status was set by hand.
Not checked here: who moved a status, whether the user decided, whether the roster covers a plan.
```

- **Print the offending rows verbatim.** Never turn a failure into a count.
- **Read the breach name and say in one line what it means and what closes it.**
- **End a passing run with what was not checked**: the *Cannot be asserted* list of the sections
  that ran. Green says the rules held, not that the work was good.

## On Kumiai

Load `guild:warehouse` → `references/kumiai.md` (sections 0.1 to 0.6 and 4.23). Call `whoami` once:
`contract` must be a 4.x contract, and the warehouse's `contract-gate.py` decides it: run it after
the `whoami` and keep its first word as **finish-as** for this run (0.6). It ignores the second word (close-as). Use one tool prefix and the workspace of `.guild/config.yaml`. It is
read-only: the calls are `check_invariants` and `fingerprint`.

| Invocation | Call |
|---|---|
| `validate` | `check_invariants {"workspace": "<ws>"}` (the globals `G1` to `G11`) |
| `validate <process>` | `check_invariants {"workspace": "<ws>", "process": "<process>"}`, with `process` one of `check-in`, `shift`, `brief`, `dashboard`. A process the server does not know is `VALIDATION`: report it, never guess another name. There is no `qa` and no `release` process any more (gone with 4.0.0): never ask for them |
| `validate --fixture <name>` | **Not on Kumiai.** A fixture is loaded into a scratch local file, never into a workspace. Say so and stop, or run it on the local board |

Read the answer by its fields: `ok` is false when any failure exists (nothing is advisory);
`failures` is a list of `{id, description, rows}` and every `rows` entry is `[breach, row_id, detail]`,
with an empty string for NULL, printed verbatim; `checked` lists the ids that ran; `skipped` lists
the ids the server cannot run, each with a reason: `G2.version`, `G4.bad-timestamp` and `G11.id-gap`
always, `S.clean-tree` and `S6` for `shift`, `B1` for `brief`, `D1` and `D2` for `dashboard`.
A failure named `for-human-review-unsound` (G5, Kumiai 4.1 or later) is reported like any other, with its
rows and one line on what it means: the project that waits is not sound (a stamp is missing, its goal
is closed, or something under it is live). It is closed by the owner (Mark done, Send back or cancel)
or by repairing the goal or child that changed, never by the guild writing the board. Never work
around it. A local board has no such status, so no local invariant is added or changed.

Run the `skipped` ids that are files or git yourself, from the project directory, and report the
rest as not checked. Also list the local-only breach names (`cancelled-event-without-move`,
`closed-event-without-move`, `wontfix-move-without-closed`, `progress-counts-cancelled`, `cancelled-work-listed`) as "not checked on
Kumiai": the server does not run them, so a passing run says nothing about them. The breach
`issue-open-on-cancelled-work` is run by a server of contract 4.2.0 or later and by the local board;
on a 4.0.x or 4.1.x server it is not in `checked`, so say it was not checked there. The same reporting rules apply: name the target (the workspace), say it was
read-only, print the rows, and end a passing run with what was not checked.

When a skill ran just before (a release, a shift), take `fingerprint` before it and again after,
and compare the whole entries of every table: a table that changed when the process says it must
not is a failure.

## Rules

- Read-only unless `--fixture`, and the report says which it was.
- The doc is the source. To fix a wrong assertion, fix `docs/expectations.md`, not this file.
- Never write the board to make an assertion pass. Report the breach. Repairing it is the user's
  decision.
- Any output is a failure. Check the output, not the exit code.
