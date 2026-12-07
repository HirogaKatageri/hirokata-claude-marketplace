#!/bin/bash
# Kumiai 4.1 check: what plugin 11.4.0 added for the project status `for-human-review`, checked
# without a model, a server or any paid call. It runs four groups:
#   1. the contract gate script, on a table of contracts (and its messages against kumiai.md 0.6)
#   2. dashboard-kumiai.py, on hand-made rows of a 4.0.0 server and of a 4.1 or later server
#   3. the rules the plugin text must carry (the gate, the one-call finishing rule, the librarian)
#   4. the local board did not change (schema.sql, version 13, board-sql.md, no schema 14), and
#      one version everywhere
# Exit 0 means every check held. Usage: kumiai-41-check.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PLUGIN_DIR="$(cd "$HERE/../.." && pwd)"
REPO="$(cd "$PLUGIN_DIR/../.." && pwd)"
TURSO="${TURSO:-$HOME/.turso/tursodb}"
SCRATCH="$(mktemp -d)"
trap 'rm -rf "$SCRATCH"' EXIT
GATE="$PLUGIN_DIR/skills/warehouse/scripts/contract-gate.py"
DASH="$PLUGIN_DIR/skills/dashboard/scripts/dashboard-kumiai.py"
KUMIAI_MD="$PLUGIN_DIR/skills/warehouse/references/kumiai.md"
BOARD_KUMIAI="$PLUGIN_DIR/skills/check-in/references/board-kumiai.md"
export PYTHONDONTWRITEBYTECODE=1
fail=0

expect() { # name, expected, actual
  if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1"; echo "  want: $2"; echo "  got:  $3"; fail=1; fi
}
contains() { # name, needle, actual
  case "$3" in *"$2"*) echo "PASS $1" ;; *) echo "FAIL $1"; echo "  want to contain: $2"; echo "  got: $3"; fail=1 ;; esac
}
flat() { tr '\n' ' ' | tr -s ' '; } # one line, so a needle does not depend on where a line wraps
absent() { # name, needle, actual
  case "$3" in *"$2"*) echo "FAIL $1"; echo "  must not contain: $2"; fail=1 ;; *) echo "PASS $1" ;; esac
}

# ---------------------------------------------------------------------------------------------
echo "== 1. contract-gate.py"
gate() { python3 -I "$GATE" "$@"; }

for c in 4.1.0 4.2.0 4.10.0 4.1.0-rc.1; do
  out="$(gate "$c")"; code=$?
  expect "gate $c accepts the status" "accept for-human-review|0" "$out|$code"
done
for c in 4.0.0 4.0.9 4 4.x; do
  out="$(gate "$c")"; code=$?
  expect "gate $c accepts and finishes as done" "accept done|0" "$out|$code"
done

# The refusal messages are the rows of the table in kumiai.md section 0.6: read them from there.
python3 -I - "$KUMIAI_MD" "$GATE" > "$SCRATCH/refusals.txt" <<'PY'
import re, subprocess, sys
md, gate = sys.argv[1], sys.argv[2]
text = open(md, encoding="utf-8").read()
section = text[text.index("### 0.6 Version check"):text.index("## 1. Kumiai names against local names")]
rows = {}
for line in section.splitlines():
    m = re.match(r'^\| (3|2 or 1|5 or higher|missing, not a string, or unreadable) \| Stop\.[^|]*\| "(.*)" \|$', line)
    if m:
        rows[m.group(1)] = m.group(2)
cases = [("3.9.0", "3"), ("2.0.0", "2 or 1"), ("1.0.0", "2 or 1"), ("5.0.0", "5 or higher"),
         ("", "missing, not a string, or unreadable"),
         ("abc", "missing, not a string, or unreadable")]
for value, key in cases:
    want = "refuse " + rows.get(key, "<row %s not found>" % key).replace("<contract>", value)
    run = subprocess.run([sys.executable, "-I", gate, value], capture_output=True, text=True)
    got = run.stdout.rstrip("\n")
    print("%s\t%s\t%s\t%s" % ("PASS" if (got == want and run.returncode == 1) else "FAIL",
                              repr(value), run.returncode, "" if got == want else "want: %s | got: %s" % (want, got)))
for payload, shown in (("{}", "null"), ('{"contract":4}', "4")):
    want = "refuse " + rows.get("missing, not a string, or unreadable", "").replace("<contract>", shown)
    run = subprocess.run([sys.executable, "-I", gate, "--json", payload], capture_output=True, text=True)
    got = run.stdout.rstrip("\n")
    print("%s\t--json %s\t%s\t%s" % ("PASS" if (got == want and run.returncode == 1) else "FAIL",
                                      payload, run.returncode, "" if got == want else "want: %s | got: %s" % (want, got)))
PY
while IFS="$(printf '\t')" read -r verdict what code detail; do
  if [ "$verdict" = PASS ]; then echo "PASS gate refuses $what with the 0.6 message, exit $code"
  else echo "FAIL gate refuses $what with the 0.6 message"; echo "  $detail"; fail=1; fi
done < "$SCRATCH/refusals.txt"
[ -s "$SCRATCH/refusals.txt" ] || { echo "FAIL gate refusals could not be read"; fail=1; }
expect "gate takes a whole whoami result" "accept for-human-review" "$(gate --json '{"contract":"4.3.1"}')"
expect "gate with no argument is a usage error (exit 2)" "2" "$(gate >/dev/null 2>&1; echo $?)"
# The stdin form (`--json -`) is the one the pages show: the server's text never reaches the shell.
gate_stdin() { printf '%s' "$1" | python3 -I "$GATE" --json -; }
out="$(gate_stdin '{"contract":"4.1.0"}')"; code=$?
expect "gate stdin form: 4.1.0 accepts the status" "accept for-human-review|0" "$out|$code"
out="$(gate_stdin '{"contract":"4.0.0"}')"; code=$?
expect "gate stdin form: 4.0.0 accepts and finishes as done" "accept done|0" "$out|$code"
unreadable_arg="$(gate --json '{}')"
out="$(gate_stdin '{}')"; code=$?
expect "gate stdin form: {} is refused as unreadable, the same line as the argument form" "$unreadable_arg|1" "$out|$code"
contains "gate stdin form: {} gives the unreadable refusal" "contract version I cannot read" "$out"
out="$(gate_stdin 'not json')"; code=$?
expect "gate stdin form: invalid JSON is refused as unreadable, the same line" "$unreadable_arg|1" "$out|$code"
out="$(gate_stdin '')"; code=$?
expect "gate stdin form: empty input is refused as unreadable" "$unreadable_arg|1" "$out|$code"
mkdir -p "$SCRATCH/hostile"
out="$(cd "$SCRATCH/hostile" && python3 -I "$GATE" --json - <<'WHOAMI'
{"contract":"$(touch PWNED)`touch x`"}
WHOAMI
)"; code=$?
contains "gate stdin form: a hostile contract value is refused" "refuse " "$out"
expect "gate stdin form: a hostile contract value exits 1" "1" "$code"
expect "gate stdin form: a hostile contract value runs nothing (no file was made)" "" "$(ls -A "$SCRATCH/hostile")"
unsafe=""
for f in $(grep -rlF 'contract-gate.py" "<contract>"' "$PLUGIN_DIR/skills" --include='*.md'); do unsafe="$unsafe $f"; done
expect "no Markdown file under skills shows the double-quoted contract argument" "" "$unsafe"
python3 -I -c "import py_compile,sys; py_compile.compile(sys.argv[1], cfile=sys.argv[2], doraise=True)" "$GATE" "$SCRATCH/gate.pyc" \
  && echo "PASS contract-gate.py compiles" || { echo "FAIL contract-gate.py compiles"; fail=1; }

# ---------------------------------------------------------------------------------------------
echo "== 2. dashboard-kumiai.py"
mkdir -p "$SCRATCH/d40" "$SCRATCH/d41"
cat > "$SCRATCH/d40/brief.json" <<'JSON'
[{"fact": "projects_open", "value": "3"}]
JSON
cat > "$SCRATCH/d40/goals.json" <<'JSON'
{"rows": [{"id": "GOAL-001", "status": "in-progress", "priority": 3, "projects_total": 3, "projects_done": 1, "projects_cancelled": 0, "success_criteria": "c <b>", "title": "g & h"},
          {"id": "GOAL-002", "status": "open", "priority": 3, "projects_total": 0, "projects_done": 0, "projects_cancelled": 0, "success_criteria": "c", "title": "g2"}]}
JSON
cat > "$SCRATCH/d40/projects.json" <<'JSON'
[{"id": "PROJ-001", "goal_id": "GOAL-001", "status": "done", "priority": 3, "requirements_total": 1, "requirements_done": 1, "requirements_cancelled": 0, "open_issues": 0, "title": "p1"},
 {"id": "PROJ-002", "goal_id": "GOAL-001", "status": "for-human-review", "priority": 3, "requirements_total": 1, "requirements_done": 1, "requirements_cancelled": 0, "open_issues": 0, "title": "p2 <x>"},
 {"id": "PROJ-003", "goal_id": "GOAL-001", "status": "for-human-review", "priority": 2, "requirements_total": 1, "requirements_done": 1, "requirements_cancelled": 0, "open_issues": 0, "title": "p3"}]
JSON
echo '[]' > "$SCRATCH/d40/project_rows.json"
cp "$SCRATCH"/d40/*.json "$SCRATCH/d41/"
# 4.1 or later: goal rows gain projects_for_review (GOAL-002 keeps no such column: it reads 0), and two files appear
python3 -I - "$SCRATCH/d41/goals.json" <<'PY'
import json, sys
data = json.load(open(sys.argv[1]))
data["rows"][0]["projects_for_review"] = 2
json.dump(data, open(sys.argv[1], "w"))
PY
cat > "$SCRATCH/d41/for_human_review.json" <<'JSON'
{"rows": [{"id": "PROJ-002", "goal_id": "GOAL-001", "priority": 3, "reviewed_at": "2026-12-01T00:00:00Z", "documented_at": "2026-12-01T01:00:00Z", "pull_request_url": "https://github.com/a/b/pull/1", "waiting_since": "2026-12-01T01:00:00Z", "title": "p2 <x>"},
          {"id": "PROJ-003", "goal_id": "GOAL-001", "priority": 2, "reviewed_at": "2026-12-02T00:00:00Z", "documented_at": "2026-12-02T01:00:00Z", "pull_request_url": "javascript:alert(1)", "waiting_since": "2026-12-02T01:00:00Z", "title": "p3"},
          {"id": "PROJ-004", "goal_id": "GOAL-001", "priority": 2, "reviewed_at": "2026-12-02T00:00:00Z", "documented_at": "2026-12-02T01:00:00Z", "pull_request_url": "http://example.com/pull/2", "waiting_since": "2026-12-03T01:00:00Z", "title": "p4"},
          {"id": "PROJ-005", "goal_id": "GOAL-001", "priority": 2, "reviewed_at": "2026-12-02T00:00:00Z", "documented_at": "2026-12-02T01:00:00Z", "pull_request_url": null, "waiting_since": "2026-12-04T01:00:00Z", "title": "p5"}]}
JSON
cat > "$SCRATCH/d41/sent_back_events.json" <<'JSON'
{"rows": [{"id": 9, "ts": "2026-12-03T00:00:00Z", "verb": "sent-back", "subject_type": "project", "subject_id": "PROJ-002", "payload": "{\"reason\": \"newer <b>reason\"}"},
          {"id": 4, "ts": "2026-11-30T00:00:00Z", "verb": "sent-back", "subject_type": "project", "subject_id": "PROJ-002", "payload": {"reason": "older"}}]}
JSON

# the key list of dashboard.sql, in order, from a scratch board built from schema.sql
"$TURSO" -q "$SCRATCH/board.db" < "$PLUGIN_DIR/schema.sql" > /dev/null 2>&1
"$TURSO" -q -m list "$SCRATCH/board.db" < "$PLUGIN_DIR/skills/dashboard/scripts/dashboard.sql" > "$SCRATCH/sql-island.json" 2>/dev/null
sql_keys="$(python3 -I -c "import json,sys; print(' '.join(json.load(open(sys.argv[1])).keys()))" "$SCRATCH/sql-island.json" 2>&1)"

python3 -I "$DASH" "$SCRATCH/d40" > "$SCRATCH/out40.json"; code40=$?
python3 -I "$DASH" "$SCRATCH/d41" > "$SCRATCH/out41.json"; code41=$?
expect "dashboard-kumiai.py runs on 4.0.0 rows and on 4.1 rows" "0|0" "$code40|$code41"
keys40="$(python3 -I -c "import json,sys; print(' '.join(json.load(open(sys.argv[1])).keys()))" "$SCRATCH/out40.json")"
keys41="$(python3 -I -c "import json,sys; print(' '.join(json.load(open(sys.argv[1])).keys()))" "$SCRATCH/out41.json")"
expect "4.0.0 rows: the key list equals the key list of dashboard.sql, in order" "$sql_keys" "$keys40"
expect "4.1 rows: for_review is the one extra key and it is last" "$sql_keys for_review" "$keys41"
expect "4.0.0 rows: no goal row has for_review" "0" "$(grep -c '"for_review"' "$SCRATCH/out40.json")"
expect "4.0.0 rows: the waiting projects are plain rows of projects (status word kept)" "2" "$(python3 -I -c "import json,sys; print(sum(1 for p in json.load(open(sys.argv[1]))['projects'] if p['status']=='for-human-review'))" "$SCRATCH/out40.json")"
if git -C "$REPO" cat-file -e 304039e:plugins/guild/skills/dashboard/scripts/dashboard-kumiai.py 2>/dev/null; then
  git -C "$REPO" show 304039e:plugins/guild/skills/dashboard/scripts/dashboard-kumiai.py > "$SCRATCH/dashboard-kumiai-11.3.0.py"
  python3 -I "$SCRATCH/dashboard-kumiai-11.3.0.py" "$SCRATCH/d40" > "$SCRATCH/out40-old.json"
  expect "4.0.0 rows: the output equals the output of the 11.3.0 script, byte for byte" "" "$(cmp "$SCRATCH/out40-old.json" "$SCRATCH/out40.json" 2>&1)"
else
  echo "SKIP the 11.3.0 byte comparison (commit 304039e is not in this clone)"
fi
python3 -I - "$SCRATCH/out41.json" <<'PY' > "$SCRATCH/out41-checks.txt"
import json, sys
d = json.load(open(sys.argv[1]))
rows = {r["id"]: r for r in d["for_review"]}
checks = {
    "goal rows carry the count from projects_for_review": [g.get("for_review") for g in d["goals"]] == [2, 0],
    "for_review is the last field of every goal row": all(list(g)[-1] == "for_review" for g in d["goals"]),
    "the waiting projects are listed in the order the view gave them": list(rows) == ["PROJ-002", "PROJ-003", "PROJ-004", "PROJ-005"],
    "the newest Send back reason is attached": rows["PROJ-002"]["sent_back_reason"] == "newer <b>reason" and rows["PROJ-002"]["sent_back_at"] == "2026-12-03T00:00:00Z",
    "a project never sent back has an empty reason": rows["PROJ-003"]["sent_back_reason"] == "" and rows["PROJ-003"]["sent_back_at"] == "",
    "an https address is kept": rows["PROJ-002"]["pull_request_url"] == "https://github.com/a/b/pull/1",
    "a javascript: address comes out empty": rows["PROJ-003"]["pull_request_url"] == "",
    "an http:// address comes out empty": rows["PROJ-004"]["pull_request_url"] == "",
    "a missing address comes out empty": rows["PROJ-005"]["pull_request_url"] == "",
    "the field names are the contract's": list(rows["PROJ-002"]) == ["id", "goal", "priority", "waiting_since", "pull_request_url", "reviewed_at", "documented_at", "sent_back_reason", "sent_back_at", "title"],
}
for name, ok in checks.items():
    print("%s\t%s" % ("PASS" if ok else "FAIL", name))
PY
while IFS="$(printf '\t')" read -r verdict name; do
  if [ "$verdict" = PASS ]; then echo "PASS dashboard-kumiai.py 4.1: $name"; else echo "FAIL dashboard-kumiai.py 4.1: $name"; fail=1; fi
done < "$SCRATCH/out41-checks.txt"
[ -s "$SCRATCH/out41-checks.txt" ] || { echo "FAIL dashboard-kumiai.py 4.1 checks could not run"; fail=1; }
expect "4.1 rows: the output has no '<' (the island cannot close the script)" "0" "$(grep -c '<' "$SCRATCH/out41.json")"
expect "4.0.0 rows: the output has no '<'" "0" "$(grep -c '<' "$SCRATCH/out40.json")"
python3 -I -c "import py_compile,sys; py_compile.compile(sys.argv[1], cfile=sys.argv[2], doraise=True)" "$DASH" "$SCRATCH/dash.pyc" \
  && echo "PASS dashboard-kumiai.py compiles" || { echo "FAIL dashboard-kumiai.py compiles"; fail=1; }

# ---------------------------------------------------------------------------------------------
echo "== 3. what the plugin text must carry"
section() { # file, start heading regex, end heading regex (the end heading is not printed)
  awk -v s="$2" -v e="$3" '$0 ~ s { f = 1; print; next } f && $0 ~ e { exit } f { print }' "$1"
}
s06="$(section "$KUMIAI_MD" '^### 0[.]6 Version check' '^## 1[.] ')"
contains "kumiai.md 0.6 names contract-gate.py" "contract-gate.py" "$s06"
contains "kumiai.md 0.6 shows the stdin form" "--json -" "$s06"
contains "kumiai.md 0.6 names for-human-review" "for-human-review" "$s06"
contains "kumiai.md 0.6 says a 4.0.0 server finishes projects as done" "finishes a project as \`done\` there" "$s06"
contains "kumiai.md 0.6 keeps the 3.x refusal row" "install the guild plugin 11.2 line for a 3.x server" "$s06"

close="$(section "$BOARD_KUMIAI" '^## Close the documentation' '^## Cancel work|^---')"
calls="$(printf '%s\n' "$close" | python3 -I -c "
import re, sys
text = sys.stdin.read()
blocks = re.findall(r'\`\`\`text\n(.*?)\`\`\`', text, re.S)
both = [b for b in blocks if '\"status\": \"for-human-review\"' in b and 'documented_at' in b and 'update_project' in b]
print(len(both), sum(1 for b in blocks if 'for-human-review' in b))")"
expect "board-kumiai.md Close the documentation has one call with status for-human-review and documented_at together" "1 1" "$calls"
contains "board-kumiai.md the call guards on done" '"expect_status": "done"' "$close"
absent "board-kumiai.md the call never sends a reason" '"reason"' "$(printf '%s\n' "$close" | grep -F 'update_project' -A3)"
contains "board-kumiai.md keeps the finish-as done call (documented_at alone)" '"key": "PROJ-002", "documented_at": "<now>"' "$close"
contains "board-kumiai.md says never send null for pull_request_url" 'send `null`' "$close"
contains "board-kumiai.md pull_request_url rule names a host" "with a host" "$close"
contains "board-kumiai.md pull_request_url rule names a control character" "control character" "$close"
contains "board-kumiai.md pull_request_url rule names an @ in the host" 'an @ in the host' "$close"
contains "board-kumiai.md retries the finishing call without the librarian" "A project whose finishing call was refused before" "$close"
retry="$(section "$BOARD_KUMIAI" '^[*][*]A project whose finishing call was refused before' '^[*][*]finish-as `done`')"
contains "retry paragraph skips the librarian by the time rule, naming reviewed_at" "\`reviewed_at\`" "$retry"
contains "retry paragraph compares the doc updated_at" "\`updated_at\`" "$retry"
contains "retry paragraph asks that every doc is at or after reviewed_at" "**every doc** of the project has an" "$(printf '%s' "$retry" | flat)"
contains "retry paragraph says at or after the project's reviewed_at (a flipped comparison fails)" "at or after the project's \`reviewed_at\`" "$(printf '%s' "$retry" | flat)"
absent "retry paragraph never says before the project's reviewed_at for a skip" "\`updated_at\` before the project's \`reviewed_at\`" "$(printf '%s' "$retry" | flat)"
contains "retry paragraph says to compare the times as times, not as text" "compare them as times, not as text" "$(printf '%s' "$retry" | flat)"
contains "retry paragraph needs at least one doc" "at least one doc" "$retry"
contains "retry paragraph skips the librarian only under that rule" "**Skip the librarian** only when" "$retry"
contains "retry paragraph spawns the librarian when a doc is older than reviewed_at" "**Spawn the librarian**" "$retry"
contains "retry paragraph says a sent back project always gets the librarian" "A project the owner sent back always gets the librarian" "$retry"
contains "retry paragraph names the sent-back event newer than the docs" "\`sent-back\` event newer than its docs" "$retry"
contains "retry paragraph keeps the refusal rule for the same session" "A refused call in this same session follows the refusal rule" "$retry"
absent "retry paragraph no longer skips on docs that merely exist" "docs of its own that read back" "$retry"
contains "board-kumiai.md After a Send back says the fix round ends with new docs" "ends with a new documentation" "$(section "$BOARD_KUMIAI" '^## After a Send back' '^## Reopen for fixes')"
contains "board-kumiai.md After a Send back points at the same direction (at or after reviewed_at)" "only when every doc is at or after \`reviewed_at\`" "$(section "$BOARD_KUMIAI" '^## After a Send back' '^## Reopen for fixes' | flat)"
contains "kumiai.md 4.14 restates the same direction (at or after reviewed_at)" "\`updated_at\` at or after the project's \`reviewed_at\`" "$(cat "$KUMIAI_MD" | flat)"
contains "check-in Step 6 points to the retry" "retry the call once instead" "$(cat "$PLUGIN_DIR/skills/check-in/SKILL.md")"
contains "check-in Step 6 skips the librarian only when every doc is as new as the review" "every doc of the project is as new as the review" "$(cat "$PLUGIN_DIR/skills/check-in/SKILL.md" | flat)"
absent "check-in Step 6 never says newer than reviewed_at for the skip" "every doc of the project is newer than" "$(cat "$PLUGIN_DIR/skills/check-in/SKILL.md" | flat)"
contains "check-in Step 6 says a sent back project gets its docs refreshed" "owner sent back always gets its docs refreshed" "$(cat "$PLUGIN_DIR/skills/check-in/SKILL.md")"
absent "check-in no longer skips the librarian on docs that merely exist" "docs already exist and read back" "$(cat "$PLUGIN_DIR/skills/check-in/SKILL.md")"
contains "check-in Step 1.3 says the fix round ends with new docs" "The
fix round ends with new docs" "$(section "$PLUGIN_DIR/skills/check-in/SKILL.md" '^### 1[.]3 ' '^### 1[.]4 ')"
contains "shift row 6 points to the retry" "the shift retries the call once" "$(cat "$PLUGIN_DIR/skills/shift/SKILL.md")"
contains "shift row 6 skips the librarian only when every doc is as new as the review" "every doc of the project is as new as the review" "$(cat "$PLUGIN_DIR/skills/shift/SKILL.md" | flat)"
absent "shift row 6 never says newer than reviewed_at for the skip" "every doc of the project is newer than" "$(cat "$PLUGIN_DIR/skills/shift/SKILL.md" | flat)"
contains "shift row 6 says a sent back project gets its docs refreshed" "owner sent back always gets its docs refreshed" "$(cat "$PLUGIN_DIR/skills/shift/SKILL.md")"
absent "shift no longer skips the librarian on docs that merely exist" "docs already exist and read back" "$(cat "$PLUGIN_DIR/skills/shift/SKILL.md")"
for f in check-in/SKILL.md shift/SKILL.md; do
  body="$(cat "$PLUGIN_DIR/skills/$f")"
  contains "$f points to Close the documentation" "Close the documentation" "$body"
  absent "$f holds no second copy of the call" '"status": "for-human-review"' "$body"
done
contains "check-in Step 6 says only the orchestrator makes the call" "Only you, the orchestrator, make it" "$(cat "$PLUGIN_DIR/skills/check-in/SKILL.md")"

librarian="$(cat "$PLUGIN_DIR/agents/librarian.md")"
doc_prompt="$(section "$PLUGIN_DIR/skills/check-in/references/dispatch-prompts.md" '^## Librarian — [*]document[*]' '^## NOTHING-AFTER-THIS$')"
absent "librarian.md never mentions for-human-review" "for-human-review" "$librarian"
contains "librarian.md still says it never moves a status" "never moves a status" "$librarian"
absent "the document prompt never mentions for-human-review" "for-human-review" "$doc_prompt"
header="$(sed -n '1,40p' "$PLUGIN_DIR/skills/check-in/references/dispatch-prompts.md")"
contains "the shared prompt header still says nobody but the orchestrator moves a status" "YOU DO NOT MOVE ANY STATUS" "$header"

stale="$(grep -rnE 'must start with `4\.`|starts? with `4\.`|speaks (Kumiai )?contract 4\.0\.0|the tools of 4\.0\.0|current contract is 4\.0\.0' "$PLUGIN_DIR/skills" "$PLUGIN_DIR/agents" | grep -v 'best-practices' || true)"
expect "no skill or agent still says the contract must start with 4. or calls 4.0.0 the current contract" "" "$stale"
for f in check-in/SKILL.md brief/SKILL.md dashboard/SKILL.md validate/SKILL.md new-goal/SKILL.md release/SKILL.md; do
  contains "$f points to the gate script" "contract-gate.py" "$(cat "$PLUGIN_DIR/skills/$f")"
done
contains "dashboard SKILL allows the one extra key for_review, last" "for_review" "$(cat "$PLUGIN_DIR/skills/dashboard/SKILL.md")"
contains "validate SKILL names the breach for-human-review-unsound" "for-human-review-unsound" "$(cat "$PLUGIN_DIR/skills/validate/SKILL.md")"
contains "brief SKILL never quotes a fixed fact count" "Never quote that number" "$(cat "$PLUGIN_DIR/skills/brief/SKILL.md")"
step54="$(section "$PLUGIN_DIR/skills/check-in/SKILL.md" '^### 5[.]4 Fix round' '^## Step 6')"
contains "check-in 5.4 holds the Send back and round cap statement" "review_rounds\` is 2" "$step54"
contains "check-in 5.4 never sends the three stamps as null with a Send back" "ISSUE-096" "$step54"
step13="$(section "$PLUGIN_DIR/skills/check-in/SKILL.md" '^### 1[.]3 ' '^### 1[.]4 ')"
contains "check-in Step 1.3 names the Send back check" "After a Send back" "$step13"
absent "check-in Step 5.4 does not say to look for a Send back at the start of Step 4" "at the start of Step 4" "$step54"
contains "board-kumiai.md Report reads v_projects_for_human_review" "v_projects_for_human_review" "$(section "$BOARD_KUMIAI" '^[*][*]Report[*][*] [(]Step 1[.]4[)]' '^---')"
sendback="$(section "$BOARD_KUMIAI" '^## After a Send back' '^## Reopen for fixes')"
absent "board-kumiai.md After a Send back reads no payload to key" 'payload `to`' "$sendback"
absent "board-kumiai.md After a Send back reads no to key of the moved payload" '"to"' "$sendback"
contains "board-kumiai.md After a Send back names the sent-back event" "sent-back" "$sendback"
contains "board-kumiai.md After a Send back names the moved event" "moved" "$sendback"
contains "board-kumiai.md After a Send back says the moved payload is not read" "payload of the \`moved\` event is not read" "$sendback"

# ---------------------------------------------------------------------------------------------
echo "== 4. the local board did not change, and one version everywhere"
expect "schema.sql is byte for byte the one of 11.3.0 (sha256)" "6daeb8330790de5b0e83071f5223a58eac6c43c4f2f4f0f4e9b22db8eb5be60e" "$(sha256sum "$PLUGIN_DIR/schema.sql" | cut -d' ' -f1)"
"$TURSO" -q "$SCRATCH/fresh.db" < "$PLUGIN_DIR/schema.sql" > /dev/null 2>&1
expect "a board built from schema.sql reads version 13" "13" "$(printf '%s\n' 'SELECT version FROM schema_version;' | "$TURSO" -q -m list "$SCRATCH/fresh.db" 2>&1)"
absent "board-sql.md (the local statements) has no for-human-review" "for-human-review" "$(cat "$PLUGIN_DIR/skills/check-in/references/board-sql.md")"
for f in schema.sql skills/brief/scripts/brief.sql skills/dashboard/scripts/dashboard.sql skills/warehouse/references/queries.md; do
  absent "$f has no for-human-review" "for-human-review" "$(cat "$PLUGIN_DIR/$f")"
done
for f in "$PLUGIN_DIR"/skills/check-in/scripts/*; do
  absent "local script $(basename "$f") has no for-human-review" "for-human-review" "$(cat "$f")"
done
claims14="$(grep -rnIiE 'schema (version )?14' "$PLUGIN_DIR/skills" "$PLUGIN_DIR/agents" "$PLUGIN_DIR/docs" "$PLUGIN_DIR/README.md" "$PLUGIN_DIR/CHANGELOG.md" "$PLUGIN_DIR/schema.sql" "$REPO/README.md" "$REPO/CHANGELOG.md" \
  | grep -viE '(no|never|without|not|neither|nor)[^.]{0,40}schema (version )?14|schema (version )?14[^.]{0,40}(does not|is not|has no|never|exists? no)' || true)"
expect "no file claims a schema 14 exists (a line that says there is none is allowed)" "" "$claims14"

version="$(python3 -I -c "import json,sys; print(json.load(open(sys.argv[1]))['version'])" "$PLUGIN_DIR/.claude-plugin/plugin.json")"
mkt_top="$(python3 -I -c "import json,sys; print(json.load(open(sys.argv[1]))['version'])" "$REPO/.claude-plugin/marketplace.json")"
mkt_guild="$(python3 -I -c "
import json, sys
d = json.load(open(sys.argv[1]))
print([p['version'] for p in d['plugins'] if p['name'] == 'guild'][0])" "$REPO/.claude-plugin/marketplace.json")"
expect "plugin.json version is 11.4.1" "11.4.1" "$version"
expect "marketplace.json top version equals plugin.json" "$version" "$mkt_top"
expect "marketplace.json guild entry version equals plugin.json" "$version" "$mkt_guild"
contains "root README table row carries the version" "| $version |" "$(grep -F '[**guild**]' "$REPO/README.md")"
contains "root README prose carries the version (the guild line)" "(v$version," "$(cat "$REPO/README.md")"
contains "root README prose carries the version (the schema line)" "**Plugin $version, schema 13" "$(cat "$REPO/README.md")"
contains "plugin README banner carries the version" "Plugin version $version. Local board schema version 13" "$(sed -n '1,20p' "$PLUGIN_DIR/README.md")"
contains "architecture.md status line carries the version" "plugin version $version)" "$(sed -n '3p' "$PLUGIN_DIR/docs/architecture.md")"
contains "architecture.md carries the version in the why-they-differ line" "plugin version ($version) differ on purpose" "$(cat "$PLUGIN_DIR/docs/architecture.md")"
contains "kumiai.md version line carries the version" "**Plugin $version speaks contract 4.x only.**" "$(cat "$KUMIAI_MD")"
absent "no file named 11.3.0 as the current plugin version in the version places" "11.3.0" "$version|$mkt_top|$mkt_guild"

echo
if [ "$fail" = 0 ]; then echo "ALL CHECKS HELD"; else echo "SOME CHECKS FAILED"; exit 1; fi
