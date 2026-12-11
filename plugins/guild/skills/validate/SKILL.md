---
name: validate
description: >
  This skill should be used when the user asks to "validate the guild", "check the guild",
  "validate the board", "verify the board", "check the invariants", "run the expectations",
  "does this match expectations" or "did that actually land", or wants to know whether the
  guild board follows its rules. Runs the guild's written expectations against the board the
  project uses (local, Kumiai or Linear), read-only, and reports every failure with the
  offending rows. Can also load a test fixture into a scratch board.
user-invocable: true
---

# Validating the guild

The specification is `guild/expectations.md` in the guild's GitHub repository, with the schema
(`guild/schema.sql`) and the fixtures (`guild/expectations-fixtures.md`) next to it. None of them ship in
the plugin. Every expectation is a SQL assertion that prints **nothing when the board is healthy**
and prints the offending rows when it is not. This skill runs them and reports what holds.

Read the `backend:` line of `.guild/config.yaml` first:

- `backend: kumiai`: the server runs the assertions. Read
  `${CLAUDE_PLUGIN_ROOT}/skills/validate/references/kumiai.md` and follow it. Never open `.guild/guild.db`.
- `backend: linear`: Claude works out the breaches from Linear rows. Read
  `${CLAUDE_PLUGIN_ROOT}/skills/validate/references/linear.md` and follow it. Never open `.guild/guild.db`.
- Otherwise (local board): the rest of this page. First download the three files into a scratch
  folder, and stop if a download fails:

  ```bash
  WORK=$(mktemp -d)
  BASE=https://raw.githubusercontent.com/HirogaKatageri/hirokata-claude-marketplace/main/guild
  for f in expectations.md expectations-fixtures.md schema.sql; do
    curl -fsSL "$BASE/$f" -o "$WORK/$f" || echo "DOWNLOAD FAILED: $f"
  done
  ```

**Read-only by default. Say so in the report.** Only `--fixture` writes, and only into a scratch file.

## The surface

| Invocation | What runs |
|---|---|
| `validate` | The global invariants `G1` to `G11`. They hold whatever just ran. |
| `validate check-in` | The globals, then `C1.a` to `C6` (section 4 of the expectations). |
| `validate --fixture <name>` | Loads a fixture into a scratch board, then runs the globals on it. |

`check-in` is the only process. The shift, brief, dashboard and release processes were removed in
12.0.0: if the user asks for one, say it was removed and run the globals.

`<name>` is one of `empty`, `drafting`, `proposed`, `stopped`, `building`, `review-ready`,
`reviewed`, `cancelled`, `messy`, `cancel-faults`, `version-12`, `version-13`, from
`expectations-fixtures.md`. The fixture
`upgrade-gap` is in that file too, but it is a G11 walk-through, not a board to load here.

**Cancelled work is legal.** A cancelled plan needs no builder, a cancelled project needs no approval
or review, a cancelled requirement needs no plan, and done work under a cancelled parent is fine. Do
not report those as breaches. What cancelled work must have is a `cancelled` event with a reason
(G9) and no live child (G5).

**A version 11, 12 or 13 board fails `G2`** (`schema-version`). It is upgraded with guild plugin
11.6.1; this plugin no longer ships the upgrade. Do not report the other results as a clean board,
and never run an upgrade from `validate`.

## Running it

**The doc is the source.** Never retype or paraphrase an assertion. A second copy of a rule is the
failure this skill exists to catch. Extract it:

````bash
export PATH="$HOME/.turso:$PATH"
DOC="$WORK/expectations.md"   # downloaded above
DB=${DB:-.guild/guild.db}
# prints the first sql block under "### <id> "
extract() { awk -v id="$1" '$0 ~ "^### " id " " {f=1; next}
    f && /^```sql$/ && !c {c=1; next}
    c && /^```$/ {exit}
    c {print}' "$DOC"; }
ids() { grep -oE "^### $1[0-9.a-z]* " "$DOC" | cut -c5- | tr -d ' '; }   # ids G, ids C
run_id() {
  extract "$1" > "$WORK/$1.sql"
  out=$(tursodb -q -m list "$DB" < "$WORK/$1.sql" 2>&1)
  if [ -z "$out" ]; then echo "$1 PASS"; else echo "$1 FAIL"; echo "$out"; fi
}
for id in $(ids G); do run_id "$id"; done      # for check-in, then: for id in $(ids C); do run_id "$id"; done
````

- **The exit code is not evidence.** tursodb errors print on standard output and do not stop a
  script. An error line is a failure, so any output at all is one.
- **Never cut a result on `|`.** Board text carries pipes and newlines.
- The breach names and what each means are under their id in the expectations. Read the meaning
  there; do not keep a copy here.

## The fixture path (this one writes)

1. **Never load into `.guild/guild.db`.** The target is `$(mktemp -d)/fixture.db` with `schema.sql`
   applied. Refuse any other target that already holds a `goal`, `project` or `event` row.
2. **Say which file will be written before loading it.** It is the one path here that writes.
3. Apply the schema, then the seed (none for `empty`). The seed is the first `sql` block under
   `## <name>` in the fixtures file:

   ````bash
   DB=$(mktemp -d)/fixture.db
   tursodb "$DB" < "$WORK/schema.sql" > /dev/null
   if [ "$NAME" != empty ]; then
     awk -v n="$NAME" '$0=="## " n {f=1; next} f && /^```sql$/ && !c {c=1; next} c && /^```$/ {exit} c {print}' \
       "$WORK/expectations-fixtures.md" > "$DB.seed.sql"
     out=$(tursodb "$DB" < "$DB.seed.sql" 2>&1); [ -z "$out" ] || echo "LOAD FAILED: $out"
   fi
   ````
4. A seed prints nothing when it works. Any output is an error. Run the fixture's sanity query and
   compare it to the stated result.
5. Run `G1` to `G11` and the `C` ids with `DB` set to the scratch file. **Every fixture except
   `messy`, `cancel-faults`, `version-12` and `version-13` must return zero rows.** Those four must
   fire exactly the assertions their sections name. If one does not, the assertion is broken, not
   the board.
6. Delete the scratch file and the downloads when done.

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

## Rules

- Read-only unless `--fixture`, and the report says which it was.
- The doc is the source. To fix a wrong assertion, fix the expectations file, not this page.
- Never write the board to make an assertion pass. Report the breach. Repairing it is the user's
  decision.
- Any output is a failure. Check the output, not the exit code.
