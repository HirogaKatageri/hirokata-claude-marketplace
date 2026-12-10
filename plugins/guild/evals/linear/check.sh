#!/bin/bash
# The free runner of the Linear backend checks. It runs without a model, a server, a network or a
# call to Linear, and it writes nothing in the repository. It runs, in this order:
#   1. the helper script tests and the whole unit suite of evals/linear
#   2. the mocked integration tests (evals/linear/tests) and the life walk (evals/linear/life-walk),
#      with the stub `orca` first on PATH, and a check that `orca` on that PATH is the stub
#   3. the agent-file check, the recipe check and the static trigger check
#   4. three guards: no end-to-end test, no network in the tests, no write outside the sandbox
#   5. with --all: the four free local and Kumiai checks of evals/board
# The paid checks (the two Linear trigger cases, evals/board/run.sh, `claude plugin eval`) are never run
# here. A line is PASS, FAIL or SKIP. A SKIP counts as run and not passed, so exit 0 means every check ran
# and held. The last line says how many checks ran and how many passed.
#
# Usage: check.sh [--all] [--guards]
#   --all     also run schema-check.sh, issue-close-check.sh, upgrade-check.sh, kumiai-42-check.sh
#   --guards  run only the three guards (the quick way to see a guard fail on a changed copy)
# Environment: LINEAR_EVALS_DIR  the folder the tests, the sandbox files and the guards read (default:
#                                the folder of this script); point it at a copy to prove a guard fails.
#              TURSO             the tursodb program (default: ~/.turso/tursodb)
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PLUGIN_DIR="$(cd "$HERE/../.." && pwd)"
LINEAR_DIR="$(cd "${LINEAR_EVALS_DIR:-$HERE}" && pwd)"
EVALS_DIR="$(cd "$LINEAR_DIR/.." && pwd)"
TURSO="${TURSO:-$HOME/.turso/tursodb}"
SCRATCH="$(mktemp -d)"
trap 'rm -rf "$SCRATCH"' EXIT
export PYTHONDONTWRITEBYTECODE=1

ALL=0
GUARDS_ONLY=0
for arg in "$@"; do
  case "$arg" in
    --all) ALL=1 ;;
    --guards) GUARDS_ONLY=1 ;;
    *) echo "usage: check.sh [--all] [--guards]" >&2; exit 2 ;;
  esac
done

RUN=0
OK=0
pass() { RUN=$((RUN + 1)); OK=$((OK + 1)); echo "PASS $1"; }
fail() { # name, then detail lines
  RUN=$((RUN + 1)); echo "FAIL $1"; shift
  local line
  for line in "$@"; do echo "  $line"; done
}
skip() { RUN=$((RUN + 1)); echo "SKIP $1: $2"; }

# run_check NAME COMMAND...: PASS when the command exits 0; on a failure the end of its output is shown.
run_check() {
  local name="$1" out code
  shift
  out="$("$@" 2>&1)"; code=$?
  if [ "$code" -eq 0 ]; then pass "$name"; else
    fail "$name (exit $code)" "$(printf '%s\n' "$out" | tail -n 25)"
  fi
}

# The stub `orca` of the tests is first on PATH for every test run.
STUB_PATH="$LINEAR_DIR/fixtures:$PATH"
unittests() { # name, folder, extra unittest args...
  local name="$1" dir="$2" out code ran
  shift 2
  out="$(PATH="$STUB_PATH" python3 -B -I -m unittest discover -s "$dir" -t "$dir" "$@" 2>&1)"; code=$?
  ran="$(printf '%s\n' "$out" | sed -n 's/^Ran \([0-9]*\) tests\{0,1\} .*/\1/p' | tail -n 1)"
  if [ "$code" -eq 0 ] && [ -n "$ran" ] && [ "$ran" -gt 0 ]; then
    pass "$name ($ran tests)"
  elif [ "$code" -eq 0 ]; then
    fail "$name" "the run exited 0 but ran no test"
  else
    fail "$name (exit $code)" "$(printf '%s\n' "$out" | tail -n 25)"
  fi
}

# ---------------------------------------------------------------------------------------------
# The files the guards read: every file of evals/linear and of the two Linear trigger folders.
# ---------------------------------------------------------------------------------------------
new_files() {
  find "$LINEAR_DIR" "$EVALS_DIR"/triggers/linear-* -type f -not -path '*/__pycache__/*' -print0 2>/dev/null
}

guard_no_e2e() {
  local files=() hits dirs
  mapfile -d '' files < <(new_files)
  # guard-pattern: the one line that names the browser drivers; check.sh lines marked so are not searched
  local drivers='playwright|puppeteer|selenium|cypress|chromium' # guard-pattern
  hits="$(grep -I -i -n -H -E "$drivers" "${files[@]}" 2>/dev/null | grep -v -E 'check\.sh:[0-9]+:.*guard-pattern' || true)"
  if [ -z "$hits" ]; then pass "guard no end-to-end: no browser driver in the new files"
  else fail "guard no end-to-end: a browser driver is named" "$hits"; fi
  dirs="$(find "$PLUGIN_DIR" "$EVALS_DIR" -type d -name e2e -not -path '*/node_modules/*' 2>/dev/null | sort -u)"
  if [ -z "$dirs" ]; then pass "guard no end-to-end: no directory named e2e"
  else fail "guard no end-to-end: a directory named e2e exists" "$dirs"; fi
}

# The files that import `socket` only to prove it is blocked (the test guard and the tests of the guard).
SOCKET_ALLOWED='linear_test_guard.py test_agent_files_check.py test_linear_recipe_check_cli.py test_linear_setup_check.py'
# The one earlier test file that holds the word of a network program in a list of words it must not find.
NETPROG_ALLOWED='test_agent_files_check.py'
guard_no_network() {
  local files=() f base hits="" found allowed
  local imports='^[[:space:]]*(import|from)[[:space:]]+(urllib|http\.client|requests|http[[:space:]]+import)' # guard-pattern
  local socket_import='^[[:space:]]*(import|from)[[:space:]]+socket\b' # guard-pattern
  local netprog='\b(curl|wget)\b' # guard-pattern
  mapfile -d '' files < <(new_files)
  for f in "${files[@]}"; do
    base="$(basename "$f")"
    case "$f" in
      *.py)
        found="$(grep -n -E "$imports" "$f" || true)"
        [ -n "$found" ] && hits+="$f: $found"$'\n'
        allowed=0
        case " $SOCKET_ALLOWED " in *" $base "*) allowed=1 ;; esac
        if [ "$allowed" -eq 0 ]; then
          found="$(grep -n -E "$socket_import" "$f" || true)"
          [ -n "$found" ] && hits+="$f: $found"$'\n'
        fi
        allowed=0
        case " $NETPROG_ALLOWED " in *" $base "*) allowed=1 ;; esac
        if [ "$allowed" -eq 0 ]; then
          found="$(grep -n -E "$netprog" "$f" | grep -v 'guard-pattern' || true)"
          [ -n "$found" ] && hits+="$f: $found"$'\n'
        fi
        ;;
      *.sh|*/fixtures/orca)
        found="$(grep -n -E "$netprog" "$f" | grep -v 'guard-pattern' || true)"
        [ -n "$found" ] && hits+="$f: $found"$'\n'
        ;;
    esac
  done
  if [ -z "$hits" ]; then pass "guard no network: no network import or program in the tests and the runner"
  else fail "guard no network: a network import or program was found" "${hits%$'\n'}"; fi
}

# The sandbox guard reads the files of the one real run. The team comes from the sandbox config only: the config
# holds one team key, and the setup page names the team only as `<team>`. The Initiative and the Project are only
# `guild-linear-sandbox`, the closed list is stated once, and no file of the run holds a real id, a real workspace
# name or a home path. All values are found by pattern, so a second team key or a second name fails, whichever it is.
guard_sandbox() {
  local setup="$LINEAR_DIR/sandbox-setup.md" config="$LINEAR_DIR/sandbox-config.yaml"
  local bad="" values v n
  if [ ! -f "$setup" ] || [ ! -f "$config" ]; then
    fail "guard no write outside the sandbox: files" "missing: $([ -f "$setup" ] || echo "$setup") $([ -f "$config" ] || echo "$config")"
    return
  fi
  # 1. the team comes from the config: the config holds exactly one key, and every team value of the setup page
  #    is the placeholder <team>
  local cfg_teams setup_teams
  cfg_teams="$(sed -n -E 's/^[[:space:]]*team:[[:space:]]*([^#]*[^#[:space:]])[[:space:]]*(#.*)?$/\1/p' "$config" | sort -u)"
  values="$(
    {
      sed -n -E 's/^[[:space:]]*team:[[:space:]]*([^#]*[^#[:space:]])[[:space:]]*(#.*)?$/\1/p' "$setup"
      grep -o -E "\-\-team +'[^']*'" "$setup" | sed -E "s/.*'([^']*)'/\1/"
      grep -o -E '"team": *"[^"]*"' "$setup" | sed -E 's/.*: *"([^"]*)"/\1/'
      grep -o -E '[Tt]eam[[:space:]]+`?[A-Z][A-Z0-9]{1,5}`?' "$setup" | sed -E 's/.*[[:space:]`]([A-Z][A-Z0-9]*)`?$/\1/'
    } | sed -E "s/^[\"'\`]//; s/[\"'\`]\$//"
  )"
  n="$(printf '%s\n' "$values" | grep -c . || true)"
  bad="$(printf '%s\n' "$values" | grep -v -x '<team>' | grep . | sort -u | tr '\n' ' ' || true)"
  if [ "$(printf '%s\n' "$cfg_teams" | grep -c . || true)" -ne 1 ]; then bad="${bad}(the config must hold exactly one team key) "; fi
  if [ "$cfg_teams" != "ENG" ]; then bad="${bad}(the shipped sandbox config must hold the example key ENG, not a real team) "; fi
  if [ "$n" -eq 0 ]; then bad="${bad}(no team value found in the setup page) "; fi
  if [ -z "$bad" ]; then pass "guard sandbox: the team comes from the config, and the setup page names it only as <team> ($n found)"
  else fail "guard sandbox: the team is not read from the config" "team values that are not <team>: $bad"; fi
  # 2. object names: the Initiative and the Project are named guild-linear-sandbox and nothing else
  values="$(
    {
      sed -n -E 's/^[[:space:]]*(sandbox_initiative|sandbox_project):[[:space:]]*([^#]*[^#[:space:]])[[:space:]]*(#.*)?$/\2/p' "$config"
      grep -E 'save_initiative|save_project[[:space:]]*\{|list_initiatives|list_projects|"initiative"' "$setup" \
        | grep -o -E '"(name|query|initiative)": *"[^"]*"' | sed -E 's/.*: *"([^"]*)"/\1/'
      grep -o -E '(Initiative|Project)[^.|]{0,40}named `[^`]+`' "$setup" | sed -E 's/.*named `([^`]+)`/\1/'
    } | sed -E "s/^[\"']//; s/[\"']\$//"
  )"
  n="$(printf '%s\n' "$values" | grep -c . || true)"
  bad="$(printf '%s\n' "$values" | grep -v -x 'guild-linear-sandbox' | grep . | sort -u | tr '\n' ' ' || true)"
  if [ "$n" -eq 0 ]; then bad="${bad}(no object name found at all) "; fi
  if [ -z "$bad" ]; then pass "guard sandbox: every Initiative and Project name is guild-linear-sandbox ($n found)"
  else fail "guard sandbox: an Initiative or Project name other than guild-linear-sandbox" "names: $bad"; fi
  # 3. no private data in any text file of the plugin: no real id (a uuid that is not a fixture id, checked for each
  #    match; the first eight characters of an id followed by three dots; a 32 character hex id; the 12 character slug of a sandbox
  #    address), no Linear address with a workspace name (only `example`, `mcp` and `x` are allowed), and no home path
  local private_bad=""
  private_bad="$(python3 -I - "$PLUGIN_DIR" <<'PY'
import os, re, sys
root = sys.argv[1]
UUID = re.compile(r"(?<![0-9a-f])[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?![0-9a-f])", re.I)
RULES = [
    ("a short id prefix", re.compile(r"(?<![0-9a-f])[0-9a-f]{8}-(?:\.\.\.|\u2026)", re.I)),
    ("a 32 character id", re.compile(r"(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])", re.I)),
    ("a sandbox address slug", re.compile(r"guild-linear-sandbox-[0-9a-f]{12}", re.I)),
]
URL = re.compile(r"linear\.app/([^/\s\"'`)>]*)", re.I)
HOME = re.compile(r"(?:/home/|/Users/)([A-Za-z0-9_.-]*)")
ALLOWED_URL = {"example", "mcp", "x"}
ALLOWED_HOME = {"", "a"}
for folder, dirs, files in os.walk(root):
    dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
    for name in files:
        path = os.path.join(folder, name)
        try:
            with open(path, encoding="utf-8") as handle:
                lines = handle.read().splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(lines, 1):
            where = "%s:%d" % (os.path.relpath(path, root), number)
            for match in UUID.finditer(line):
                if "-0000-4000-8000-" not in match.group(0):
                    print(where + ": a real uuid")
            for label, rule in RULES:
                if rule.search(line):
                    print(where + ": " + label)
            for match in URL.finditer(line):
                if match.group(1).lower() not in ALLOWED_URL:
                    print(where + ": a Linear address with a workspace name")
            for match in HOME.finditer(line):
                if match.group(1) not in ALLOWED_HOME:
                    print(where + ": a home path")
PY
)"
  if [ -z "$private_bad" ]; then
    pass "guard sandbox: no real id, workspace name or home path in any text file of the plugin"
  else
    fail "guard sandbox: private data in a file of the plugin" "$private_bad"
  fi
  # 4. the closed list is stated once
  n="$(grep -c -x '## The only objects this run may create' "$setup" || true)"
  if [ "$n" -eq 1 ]; then pass "guard sandbox: the closed list has one heading"
  else fail "guard sandbox: the closed-list heading appears $n times, not once" ; fi
}

# ---------------------------------------------------------------------------------------------
if [ "$GUARDS_ONLY" -eq 0 ]; then
  echo "== 1. unit tests"
  # The tests of the board script (PROJ-015) are the files test_linear_board_*.py of this folder.
  if ls "$LINEAR_DIR"/test_linear_board_*.py >/dev/null 2>&1 && [ -f "$PLUGIN_DIR/skills/warehouse/scripts/linear_board.py" ]; then
    unittests "helper script tests (test_linear_board_*.py)" "$LINEAR_DIR" -p 'test_linear_board_*.py'
  else
    skip "helper tests" "test_linear_board_*.py or skills/warehouse/scripts/linear_board.py not found"
  fi
  unittests "unit suite (test_*.py of evals/linear)" "$LINEAR_DIR" -p 'test_*.py'

  echo "== 2. mocked integration tests, stub orca first on PATH"
  stub="$(PATH="$STUB_PATH" command -v orca || true)"
  if [ "$stub" = "$LINEAR_DIR/fixtures/orca" ]; then pass "the orca on the test PATH is the stub"
  else fail "the orca on the test PATH is the stub" "command -v orca gave: ${stub:-nothing}" "want: $LINEAR_DIR/fixtures/orca"; fi
  if [ -d "$LINEAR_DIR/tests" ]; then unittests "mocked integration tests (tests/)" "$LINEAR_DIR/tests" -p 'test_*.py'
  else skip "mocked integration tests" "$LINEAR_DIR/tests not found"; fi
  if [ -d "$LINEAR_DIR/life-walk" ]; then unittests "life walk (life-walk/)" "$LINEAR_DIR/life-walk" -p 'test_*.py'
  else skip "life walk" "$LINEAR_DIR/life-walk not found"; fi

  echo "== 3. static checks"
  run_check "agent files and the Linear page" python3 -B -I "$HERE/agent_files_check.py"
  # The recipe check reads `orca agent-context --json` (a local read, no network) when orca is installed
  # and skips its orca part by itself when it is not.
  out="$(python3 -B -I "$PLUGIN_DIR/skills/warehouse/scripts/linear-recipe-check.py" 2>&1)"; code=$?
  if [ "$code" -ne 0 ]; then fail "recipe check (exit $code)" "$(printf '%s\n' "$out" | tail -n 25)"
  elif printf '%s\n' "$out" | grep -q 'skipped: orca is not installed'; then pass "recipe check (its orca part was skipped: orca is not installed)"
  else pass "recipe check ($(printf '%s\n' "$out" | tail -n 1))"; fi
  out="$(python3 -B -I "$HERE/trigger-check.py" --triggers "$EVALS_DIR/triggers" --sha "$HERE/fixtures/trigger-cases.sha256" 2>&1)"; code=$?
  if [ "$code" -eq 0 ]; then pass "static trigger check ($(printf '%s\n' "$out" | grep -c '^PASS') cases)"
  else fail "static trigger check (exit $code)" "$(printf '%s\n' "$out" | grep -v '^PASS')"; fi
fi

echo "== 4. guards"
guard_no_e2e
guard_no_network
guard_sandbox

if [ "$ALL" -eq 1 ] && [ "$GUARDS_ONLY" -eq 0 ]; then
  echo "== 5. local and Kumiai checks (evals/board)"
  for name in schema-check issue-close-check upgrade-check kumiai-42-check; do
    if [ ! -x "$TURSO" ] && ! command -v tursodb >/dev/null 2>&1; then
      skip "$name.sh" "tursodb not found"
    else
      run_check "$name.sh" bash "$EVALS_DIR/board/$name.sh"
    fi
  done
fi

echo "$RUN checks run, $OK passed"
[ "$RUN" -eq "$OK" ]
