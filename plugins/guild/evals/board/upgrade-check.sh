#!/bin/bash
# Upgrade check: builds a seeded schema version 11 board from the frozen schema-v11.sql, runs
# skills/check-in/scripts/upgrade-11-to-12.sh on it and checks what is left. It also runs the
# upgrade a second time, an interrupted upgrade, and every refusal. No model is involved, no
# app is started and nothing is paid for. Exit 0 means every check held. Usage: upgrade-check.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PLUGIN="$(cd "$HERE/../.." && pwd)"
V11="$HERE/schema-v11.sql"
V12="$PLUGIN/schema.sql"
UPGRADE="$PLUGIN/skills/check-in/scripts/upgrade-11-to-12.sh"
UPGRADE_SQL="$PLUGIN/skills/check-in/scripts/upgrade-11-to-12.sql"
TURSO="${TURSO:-$HOME/.turso/tursodb}"
export TURSO
# KEEP_DIR=<empty dir> keeps the boards it builds there, so another check can read them.
if [ -n "${KEEP_DIR:-}" ]; then ROOT="$KEEP_DIR"; mkdir -p "$ROOT"; else ROOT="$(mktemp -d)"; trap 'rm -rf "$ROOT"' EXIT; fi
fail=0

expect() { # name, expected, actual
  if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1"; echo "  want: $2"; echo "  got:  $3"; fail=1; fi
}
contains() { # name, needle, actual
  case "$3" in *"$2"*) echo "PASS $1" ;; *) echo "FAIL $1"; echo "  want to contain: $2"; echo "  got: $3"; fail=1 ;; esac
}
# q DIR SQL: run SQL on DIR/.guild/guild.db
q() { printf '%s\n' "PRAGMA foreign_keys = ON;" "$2" | "$TURSO" -q -m list "$1/.guild/guild.db" 2>&1; }
# qf FILE SQL: run SQL on any board file
qf() { printf '%s\n' "$2" | "$TURSO" -q -m list "$1" 2>&1; }
# up DIR: run the upgrade from DIR, print its output and its exit code on the last line
up() { (cd "$1" && bash "$UPGRADE" 2>&1; echo "exit=$?"); }
code() { printf '%s' "$1" | tail -n 1; }
leftovers() { find "$1/.guild" \( -name '*work*' -o -name '*.tmp*' \) -print; }
sum() { sha256sum "$1" | cut -d' ' -f1; }

NOW="strftime('%Y-%m-%dT%H:%M:%SZ','now')"

# A version 11 board with work in every table the upgrade must keep or remove.
make_board() { # DIR
  mkdir -p "$1/.guild"
  printf 'version: 7\nbackend: local\n' > "$1/.guild/config.yaml"
  printf 'guild.db\nguild.db-*\nguild.db.*\ndashboard.html\n' > "$1/.guild/.gitignore"
  "$TURSO" -q "$1/.guild/guild.db" < "$V11" > /dev/null 2>&1
  q "$1" "
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-001','g','c',$NOW,$NOW);
INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-001','GOAL-001','p',$NOW,$NOW);
INSERT INTO requirement (id,project_id,title,body,created_at,updated_at) VALUES ('REQ-001','PROJ-001','r','body text',$NOW,$NOW);
INSERT INTO plan (id,requirement_id,title,body,files,created_at,updated_at) VALUES ('PLAN-001','REQ-001','a','plan body','[\"a.ts\"]',$NOW,$NOW);
INSERT INTO plan_capability VALUES ('PLAN-001','implement');
INSERT INTO plan (id,requirement_id,kind,title,body,files,created_at,updated_at) VALUES ('PLAN-002','REQ-001','fix','fix','fix body','[]',$NOW,$NOW);
INSERT INTO plan_capability VALUES ('PLAN-002','implement');
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-001',$NOW,'developer','started');
INSERT INTO coverage (id,area,risk,spec_path,notes) VALUES ('checkout-flow','Checkout','high','tests/checkout.spec.ts','notes');
UPDATE coverage SET last_inspected_at = '2026-01-02T03:04:05Z' WHERE id = 'checkout-flow';
INSERT INTO inspection (id,scope) VALUES ('INSP-001','checkout');
UPDATE inspection SET status = 'in-progress', started_at = $NOW WHERE id = 'INSP-001';
INSERT INTO inspection_coverage (inspection_id,coverage_id,verdict) VALUES ('INSP-001','checkout-flow','issues');
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,severity,status,title,body,file,line,found_by,fix_plan_id,fix_ref,created_at,updated_at)
 VALUES ('ISSUE-001','PROJ-001','REQ-001','PLAN-001','qa','minor','done','Layout breaks at 320px','Seen on the checkout page.','src/a.ts',12,'tester',NULL,'PR 12',$NOW,'2026-02-03T04:05:06Z');
INSERT INTO issue (id,project_id,source,severity,title,body,found_by,fix_plan_id,status,created_at,updated_at)
 VALUES ('ISSUE-002','PROJ-001','qa','critical','Empty body qa issue','','tester','PLAN-002','in-progress',$NOW,'2026-02-04T04:05:06Z');
INSERT INTO issue (id,project_id,source,severity,title,body,found_by,created_at,updated_at)
 VALUES ('ISSUE-003','PROJ-001','discovered','major','A discovered issue','discovered body','developer',$NOW,'2026-02-05T04:05:06Z');
INSERT INTO issue (id,project_id,source,severity,title,body,found_by,created_at,updated_at)
 VALUES ('ISSUE-004','PROJ-001','user','nit','A user issue','','user',$NOW,'2026-02-06T04:05:06Z');
INSERT INTO doc (slug,project_id,title,body,kind,author,created_at,updated_at) VALUES ('doc-one',NULL,'One','Body one','technical','librarian',$NOW,$NOW);
INSERT INTO doc (slug,title,body,created_at,updated_at) VALUES ('doc-two','Two','Body two',$NOW,$NOW);
INSERT INTO doc_tag VALUES ('doc-one','checkout');
INSERT INTO doc_tag VALUES ('doc-two','other');
INSERT INTO doc_edge (from_slug,rel,to_slug,note,created_by,created_at) VALUES ('doc-one','relates-to','doc-two','a note','librarian',$NOW);
" > /dev/null
}

# What must not change: every row outside the testing tables, as text.
snapshot() { # DIR
  q "$1" "
SELECT json_object('i',id,'p',project_id,'r',requirement_id,'pl',plan_id,'s',source,'sev',severity,'st',status,'t',title,'b',body,'f',file,'l',line,'by',found_by,'fp',fix_plan_id,'fr',fix_ref,'c',created_at,'u',updated_at) FROM issue WHERE id NOT IN ('ISSUE-001','ISSUE-002') ORDER BY id;
SELECT json_object('i',id,'r',requirement_id,'t',title,'b',body,'k',kind,'f',files,'st',status,'pr',priority,'cb',claimed_by,'c',created_at,'u',updated_at) FROM plan ORDER BY id;
SELECT json_object('i',id,'t',title,'b',body,'c',created_at,'u',updated_at) FROM goal ORDER BY id;
SELECT json_object('i',id,'g',goal_id,'t',title,'st',status,'c',created_at,'u',updated_at) FROM project ORDER BY id;
SELECT json_object('i',id,'p',project_id,'t',title,'b',body,'st',status,'c',created_at,'u',updated_at) FROM requirement ORDER BY id;
SELECT json_object('i',id,'p',plan_id,'ts',ts,'a',agent,'e',entry) FROM plan_log ORDER BY id;
SELECT json_object('s',slug,'p',project_id,'t',title,'b',body,'k',kind,'st',status,'a',author,'c',created_at,'u',updated_at) FROM doc ORDER BY slug;
SELECT json_object('s',slug,'t',tag) FROM doc_tag ORDER BY slug, tag;
SELECT json_object('f',from_slug,'r',rel,'t',to_slug,'n',note,'by',created_by,'c',created_at) FROM doc_edge ORDER BY from_slug, rel, to_slug;
SELECT json_object('i',id,'ts',ts,'a',actor,'v',verb,'t',subject_type,'s',subject_id,'p',payload) FROM event WHERE subject_type NOT IN ('coverage','inspection') ORDER BY id;"
}
# The qa issues, minus the two columns the upgrade changes.
qa_rows() { # DIR, IDS
  q "$1" "SELECT json_object('i',id,'p',project_id,'r',requirement_id,'pl',plan_id,'sev',severity,'st',status,'t',title,'f',file,'l',line,'by',found_by,'fp',fix_plan_id,'fr',fix_ref,'c',created_at,'u',updated_at) FROM issue WHERE id IN ($2) ORDER BY id;"
}
# What the whole board holds, for "nothing changed" checks.
fingerprint() { # DIR
  { snapshot "$1"; qa_rows "$1" "'ISSUE-001','ISSUE-002'"; q "$1" "SELECT version FROM schema_version; SELECT COUNT(*) FROM event;"; } | sha256sum | cut -d' ' -f1
}

# ======================================================================================
# 1. The upgrade of a seeded board
# ======================================================================================
B="$ROOT/main"
make_board "$B"
expect "seed: the board is at version 11" "11" "$(q "$B" "SELECT version FROM schema_version;")"
expect "seed: the testing rows exist" "1|1|1|2" "$(q "$B" "SELECT (SELECT COUNT(*) FROM coverage)||'|'||(SELECT COUNT(*) FROM inspection)||'|'||(SELECT COUNT(*) FROM inspection_coverage)||'|'||(SELECT COUNT(*) FROM issue WHERE source='qa');")"
expect "seed: coverage and inspection wrote events" "2" "$(q "$B" "SELECT COUNT(*) FROM event WHERE subject_type IN ('coverage','inspection');")"
events_before="$(q "$B" "SELECT COUNT(*) FROM event;")"
snap_before="$(snapshot "$B")"
qa_before="$(qa_rows "$B" "'ISSUE-001','ISSUE-002'")"

out="$(up "$B")"
expect "the upgrade exits 0" "exit=0" "$(code "$out")"
contains "it says where the backup is" ".guild/guild.v11.db" "$out"
contains "it says it changed .guild/.gitignore, and to commit it" "Changed .guild/.gitignore: added guild.v* so the backup stays out of git. Commit that file." "$out"
expect "it prints that line once" "1" "$(printf '%s\n' "$out" | grep -c '^Changed .guild/.gitignore')"

# criterion 1: the backup
[ -f "$B/.guild/guild.v11.db" ] && echo "PASS the backup file exists" || { echo "FAIL the backup file exists"; fail=1; }
expect "the backup opens and reports version 11" "11" "$(qf "$B/.guild/guild.v11.db" "SELECT version FROM schema_version;")"
expect "the backup holds the old testing rows" "1|1|1|2" "$(qf "$B/.guild/guild.v11.db" "SELECT (SELECT COUNT(*) FROM coverage)||'|'||(SELECT COUNT(*) FROM inspection)||'|'||(SELECT COUNT(*) FROM inspection_coverage)||'|'||(SELECT COUNT(*) FROM issue WHERE source='qa');")"
backup_sum="$(sum "$B/.guild/guild.v11.db")"

# criterion 5: the new version
expect "the board is at version 12" "12" "$(q "$B" "SELECT version FROM schema_version WHERE id = 1;")"
expect "foreign_key_check is empty" "" "$(q "$B" "PRAGMA foreign_key_check;")"
brief="$(q "$B" "SELECT fact, value FROM v_brief;")"
case "$brief" in *"×"*|*rror*) echo "FAIL v_brief runs"; echo "  got: $brief"; fail=1 ;; *) echo "PASS v_brief runs" ;; esac
expect "v_brief has no coverage_due row" "0" "$(q "$B" "SELECT COUNT(*) FROM v_brief WHERE fact = 'coverage_due';")"
expect "v_brief numbering runs 1 to 26" "26|1|26" "$(q "$B" "SELECT COUNT(*)||'|'||MIN(ord)||'|'||MAX(ord) FROM v_brief;")"

# criterion 3: the testing model is gone
expect "the testing tables, view and triggers are gone" "" "$(q "$B" "SELECT name FROM sqlite_master WHERE name IN ('coverage','inspection','inspection_coverage','v_coverage_due','trg_coverage_inspected','trg_inspection_moved');")"
expect "no object mentions coverage or inspection" "" "$(q "$B" "SELECT name FROM sqlite_master WHERE sql LIKE '%coverage%' OR sql LIKE '%inspection%';")"
expect "no event about coverage or inspection is left" "0" "$(q "$B" "SELECT COUNT(*) FROM event WHERE subject_type IN ('coverage','inspection');")"

# criterion 2: the qa issues
expect "no qa issue is left" "0" "$(q "$B" "SELECT COUNT(*) FROM issue WHERE source = 'qa';")"
expect "the two qa issues are still there as discovered" "ISSUE-001|ISSUE-002|ISSUE-003" "$(q "$B" "SELECT group_concat(id,'|') FROM issue WHERE source = 'discovered';")"
expect "a qa body gets the prefix, once" "Found by a QA pass. Seen on the checkout page." "$(q "$B" "SELECT body FROM issue WHERE id = 'ISSUE-001';")"
expect "an empty qa body gives just the sentence" "Found by a QA pass." "$(q "$B" "SELECT body FROM issue WHERE id = 'ISSUE-002';")"
expect "the other qa fields are untouched (id, found_by, severity, status, project, fix fields, times)" "$qa_before" "$(qa_rows "$B" "'ISSUE-001','ISSUE-002'")"

# criteria 4 and 10: every other row is untouched
expect "every other row, and every other event, is byte for byte the same" "$snap_before" "$(snapshot "$B")"
expect "the event count is the old count minus the two testing events" "$((events_before - 2))" "$(q "$B" "SELECT COUNT(*) FROM event;")"
expect "the upgrade is recorded in guild_state" "11|12|.guild/guild.v11.db|2|2|2" \
  "$(q "$B" "SELECT json_extract(value,'\$.from')||'|'||json_extract(value,'\$.to')||'|'||json_extract(value,'\$.backup')||'|'||json_extract(value,'\$.events_removed')||'|'||json_extract(value,'\$.event_gap')||'|'||json_extract(value,'\$.qa_issues_converted') FROM guild_state WHERE key = 'upgrade-v12';")"
expect "the backup is kept out of git" "1" "$(grep -cxF 'guild.v*' "$B/.guild/.gitignore")"
expect "the work copy and its wal file are gone" "" "$(leftovers "$B")"

# The upgraded board is the board schema.sql describes.
F="$ROOT/fresh"
mkdir -p "$F/.guild"
"$TURSO" -q "$F/.guild/guild.db" < "$V12" > /dev/null 2>&1
objects="SELECT type||':'||name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY 1;"
expect "the upgraded board has the same tables, views, triggers and indexes as a fresh version 12 board" "$(q "$F" "$objects")" "$(q "$B" "$objects")"
cols="SELECT group_concat(name||':'||type||':'||\"notnull\"||':'||COALESCE(dflt_value,'')||':'||pk, ',') FROM pragma_table_info('issue');"
expect "the issue table has the same columns as a fresh version 12 board" "$(q "$F" "$cols")" "$(q "$B" "$cols")"
norm="SELECT replace(replace(replace(sql, 'IF NOT EXISTS ', ''), '\"', ''), 'issue_v12', 'issue') FROM sqlite_master WHERE name = 'issue';"
expect "the issue table definition is the one in schema.sql" "$(q "$F" "$norm")" "$(q "$B" "$norm")"
contains "an issue from a QA pass is refused on the upgraded board" "CHECK" "$(q "$B" "INSERT INTO issue (id,project_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-090','PROJ-001','qa','x','t',$NOW,$NOW);")"
q "$B" "INSERT INTO issue (id,project_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-091','PROJ-001','review','x','t',$NOW,$NOW);" > /dev/null
expect "the rebuilt issue table still writes events (triggers are back)" "1" "$(q "$B" "SELECT COUNT(*) FROM event WHERE verb='reported' AND subject_id='ISSUE-091';")"
q "$B" "DELETE FROM issue WHERE id = 'ISSUE-091'; DELETE FROM event WHERE subject_id = 'ISSUE-091';" > /dev/null

# the upgrade SQL builds the same issue table as schema.sql
a="$(sed -n '/^CREATE TABLE IF NOT EXISTS issue (/,/^) STRICT;/p' "$V12" | sed 's/CREATE TABLE IF NOT EXISTS issue (/CREATE TABLE issue_v12 (/')"
b="$(sed -n '/^CREATE TABLE issue_v12 (/,/^) STRICT;/p' "$UPGRADE_SQL")"
expect "upgrade-11-to-12.sql copies the issue table of schema.sql" "$a" "$b"

# ======================================================================================
# 2. Running it again (criterion 6)
# ======================================================================================
fp_before="$(fingerprint "$B")"
board_sum="$(sum "$B/.guild/guild.db")"
out="$(up "$B")"
expect "a second run exits 0" "exit=0" "$(code "$out")"
contains "a second run says already at version 12" "already at version 12" "$out"
case "$out" in *"Changed .guild/.gitignore"*) echo "FAIL a second run does not print the .gitignore line"; fail=1 ;; *) echo "PASS a second run does not print the .gitignore line" ;; esac
expect "a second run leaves the backup alone" "$backup_sum" "$(sum "$B/.guild/guild.v11.db")"
expect "a second run changes nothing on the board" "$fp_before" "$(fingerprint "$B")"
expect "a second run leaves the board file as it was" "$board_sum" "$(sum "$B/.guild/guild.db")"
expect "no qa prefix is doubled" "0" "$(q "$B" "SELECT COUNT(*) FROM issue WHERE body LIKE 'Found by a QA pass. Found by a QA pass.%';")"

# ======================================================================================
# 3. An interrupted upgrade (criterion 6)
# ======================================================================================
I="$ROOT/interrupted"
make_board "$I"
snap_i="$(snapshot "$I")"
# an earlier run made the backup and part of a work copy, then died before the swap
(cd "$I" && qf ".guild/guild.db" "VACUUM INTO '.guild/guild.v11.db';" > /dev/null 2>&1)
(cd "$I" && qf ".guild/guild.db" "VACUUM INTO '.guild/guild.v12-work.db';" > /dev/null 2>&1)
"$TURSO" -q -m list "$I/.guild/guild.v12-work.db" < "$UPGRADE_SQL" > /dev/null 2>&1   # a stale, half-made copy
expect "interrupted: the live board is still at version 11" "11" "$(q "$I" "SELECT version FROM schema_version;")"
out="$(up "$I")"
expect "interrupted: the next run completes" "exit=0" "$(code "$out")"
contains "interrupted: it keeps the existing backup" "Keeping the existing backup" "$out"
expect "interrupted: the board is at version 12" "12" "$(q "$I" "SELECT version FROM schema_version;")"
expect "interrupted: each qa body has its prefix once" "Found by a QA pass. Seen on the checkout page.|Found by a QA pass." "$(q "$I" "SELECT group_concat(body,'|') FROM (SELECT body FROM issue WHERE id IN ('ISSUE-001','ISSUE-002') ORDER BY id);")"
expect "interrupted: every other row is the same" "$snap_i" "$(snapshot "$I")"
expect "interrupted: the work copy is gone" "" "$(leftovers "$I")"

# ======================================================================================
# 4. A board with no coverage, inspection or qa rows still gets the backup and version 12
# ======================================================================================
E="$ROOT/empty"
mkdir -p "$E/.guild"
printf 'version: 7\nbackend: local\n' > "$E/.guild/config.yaml"
"$TURSO" -q "$E/.guild/guild.db" < "$V11" > /dev/null 2>&1
out="$(up "$E")"
expect "an empty version 11 board upgrades" "exit=0" "$(code "$out")"
expect "an empty board ends at version 12" "12" "$(q "$E" "SELECT version FROM schema_version;")"
[ -f "$E/.guild/guild.v11.db" ] && echo "PASS an empty board still gets the backup" || { echo "FAIL an empty board still gets the backup"; fail=1; }
expect "an empty board records no events removed" "0|0" "$(q "$E" "SELECT json_extract(value,'\$.events_removed')||'|'||json_extract(value,'\$.qa_issues_converted') FROM guild_state WHERE key='upgrade-v12';")"

# the gap G11 accepts: when the newest event is a testing event, only the removed events
# below the newest kept event count
T="$ROOT/tail"
make_board "$T"
q "$T" "UPDATE coverage SET last_inspected_at = '2026-03-01T00:00:00Z' WHERE id = 'checkout-flow';" > /dev/null
expect "tail: the newest event is a testing event" "coverage" "$(q "$T" "SELECT subject_type FROM event ORDER BY id DESC LIMIT 1;")"
out="$(up "$T")"
expect "tail: the upgrade exits 0" "exit=0" "$(code "$out")"
expect "tail: three testing events removed, two of them below the newest kept event" "3|2" "$(q "$T" "SELECT json_extract(value,'\$.events_removed')||'|'||json_extract(value,'\$.event_gap') FROM guild_state WHERE key='upgrade-v12';")"
expect "tail: the id gap equals event_gap" "2" "$(q "$T" "SELECT MAX(id) - COUNT(*) FROM event;")"

# ======================================================================================
# 5. Refusals: the board is not touched and no backup is made
# ======================================================================================
refuse() { # NAME DIR WANTED_EXIT [NEEDLE]
  local dir="$2" before after out
  before="$(sum "$dir/.guild/guild.db")"
  out="$(up "$dir")"
  expect "$1: exit code" "exit=$3" "$(code "$out")"
  [ -z "${4:-}" ] || contains "$1: message" "$4" "$out"
  after="$(sum "$dir/.guild/guild.db")"
  expect "$1: the board file is unchanged" "$before" "$after"
}

K="$ROOT/kumiai"
make_board "$K"
printf 'version: 7\nbackend: kumiai\nkumiai:\n  url: https://example.invalid\n  workspace: ws-1\n' > "$K/.guild/config.yaml"
refuse "a kumiai config" "$K" 2 "local boards only"
[ ! -e "$K/.guild/guild.v11.db" ] && echo "PASS a kumiai config: no backup was made" || { echo "FAIL a kumiai config: no backup was made"; fail=1; }

O="$ROOT/old"
make_board "$O"
q "$O" "UPDATE schema_version SET version = 10 WHERE id = 1;" > /dev/null
refuse "a version 10 board" "$O" 3 "older than 11"
[ ! -e "$O/.guild/guild.v11.db" ] && echo "PASS a version 10 board: no backup was made" || { echo "FAIL a version 10 board: no backup was made"; fail=1; }

N="$ROOT/noconfig"
make_board "$N"
rm "$N/.guild/config.yaml"
refuse "no config" "$N" 2 "No guild here"

W="$ROOT/wrongbackup"
make_board "$W"
mkdir -p "$W/.guild"
cp "$F/.guild/guild.db" "$W/.guild/guild.v11.db"    # a backup that reports version 12
bw="$(sum "$W/.guild/guild.v11.db")"
refuse "a backup that reports version 12" "$W" 5 "never overwritten"
expect "a backup that reports version 12: the backup is not replaced" "$bw" "$(sum "$W/.guild/guild.v11.db")"
expect "a backup that reports version 12: the board is still version 11" "11" "$(q "$W" "SELECT version FROM schema_version;")"

# a board held open by another process
L="$ROOT/locked"
make_board "$L"
mkfifo "$ROOT/hold.fifo"
"$TURSO" -q -m list "$L/.guild/guild.db" < "$ROOT/hold.fifo" > /dev/null 2>&1 &
holder=$!
exec 7> "$ROOT/hold.fifo"
echo "BEGIN IMMEDIATE;" >&7
sleep 1
refuse "a board in use by another process" "$L" 4 "open in another process"
[ ! -e "$L/.guild/guild.v11.db" ] && echo "PASS a board in use: no backup was made" || { echo "FAIL a board in use: no backup was made"; fail=1; }
echo "ROLLBACK;" >&7
exec 7>&-
wait "$holder" 2>/dev/null
expect "a board in use: it upgrades once the other process is gone" "exit=0" "$(code "$(up "$L")")"

# a backup that cannot be written
R="$ROOT/readonly"
make_board "$R"
if [ "$(id -u)" = 0 ]; then
  echo "SKIP backup that cannot be written (running as root, a read-only directory does not stop root)"
else
  chmod a-w "$R/.guild"
  before="$(sum "$R/.guild/guild.db")"
  out="$(up "$R")"
  chmod u+w "$R/.guild"
  case "$(code "$out")" in exit=4|exit=5) echo "PASS a backup that cannot be written: the upgrade stops ($(code "$out"))" ;; *) echo "FAIL a backup that cannot be written: the upgrade stops"; echo "  got: $out"; fail=1 ;; esac
  expect "a backup that cannot be written: the board file is unchanged" "$before" "$(sum "$R/.guild/guild.db")"
  expect "a backup that cannot be written: the board is still version 11" "11" "$(q "$R" "SELECT version FROM schema_version;")"
  [ ! -e "$R/.guild/guild.v11.db" ] && echo "PASS a backup that cannot be written: no backup file" || { echo "FAIL a backup that cannot be written: no backup file"; fail=1; }
fi

# a config that says mode: cloud is refused like a Kumiai one
C="$ROOT/cloud"
make_board "$C"
printf 'version: 7\ndb:\n  mode: cloud\n  url: libsql://example.invalid\n' > "$C/.guild/config.yaml"
refuse "a cloud config" "$C" 2 "mode: cloud"
[ ! -e "$C/.guild/guild.v11.db" ] && echo "PASS a cloud config: no backup was made" || { echo "FAIL a cloud config: no backup was made"; fail=1; }

# the board changes between the copy and the swap: the upgrade stops with exit 4 and changes nothing.
# TURSO is a wrapper that, on its first call on the work copy, writes to the live board.
X="$ROOT/changed"
make_board "$X"
cat > "$ROOT/wrap.sh" <<WRAP
#!/bin/bash
for a in "\$@"; do last="\$a"; done
if [ "\$last" = ".guild/guild.v12-work.db" ] && [ ! -e "$ROOT/wrap.done" ]; then
  : > "$ROOT/wrap.done"
  printf '%s\n' "INSERT INTO guild_state (key, value) VALUES ('late-write', 'x');" | "$TURSO" -q -m list .guild/guild.db > /dev/null 2>&1
fi
exec "$TURSO" "\$@"
WRAP
chmod +x "$ROOT/wrap.sh"
before="$(sum "$X/.guild/guild.db")"
out="$(cd "$X" && TURSO="$ROOT/wrap.sh" bash "$UPGRADE" 2>&1; echo "exit=$?")"
expect "a board changed before the swap: exit code" "exit=4" "$(code "$out")"
contains "a board changed before the swap: message" "changed while the upgrade was running" "$out"
expect "a board changed before the swap: the board is still version 11" "11" "$(q "$X" "SELECT version FROM schema_version;")"
expect "a board changed before the swap: the late write is still there" "x" "$(q "$X" "SELECT value FROM guild_state WHERE key='late-write';")"
expect "a board changed before the swap: the work copy is gone" "" "$(leftovers "$X" | grep -v '\.tmp' || true)"
expect "a board changed before the swap: it upgrades on the next run" "exit=0" "$(code "$(up "$X")")"
expect "a board changed before the swap: the late write survives the upgrade" "x" "$(q "$X" "SELECT value FROM guild_state WHERE key='late-write';")"

# .gitignore with no final newline, and a missing .gitignore
G="$ROOT/ignore-nonl"
make_board "$G"
printf 'dashboard.html' > "$G/.guild/.gitignore"
out="$(up "$G")"
expect "a .gitignore without a final newline: exit 0" "exit=0" "$(code "$out")"
contains "a .gitignore without a final newline: the changed line is printed" "Changed .guild/.gitignore" "$out"
expect "a .gitignore without a final newline: the line is on its own line" "dashboard.html|guild.v*" "$(paste -sd'|' "$G/.guild/.gitignore")"
H="$ROOT/ignore-none"
make_board "$H"
rm "$H/.guild/.gitignore"
out="$(up "$H")"
expect "a missing .gitignore: exit 0" "exit=0" "$(code "$out")"
contains "a missing .gitignore: the changed line is printed" "Changed .guild/.gitignore" "$out"
expect "a missing .gitignore: it is created with the backup line" "guild.v*" "$(cat "$H/.guild/.gitignore")"
out="$(up "$H")"
expect "a second run does not repeat the .gitignore line" "guild.v*" "$(cat "$H/.guild/.gitignore")"
case "$out" in *"Changed .guild/.gitignore"*) echo "FAIL a second run on a created .gitignore prints no changed line"; fail=1 ;; *) echo "PASS a second run on a created .gitignore prints no changed line" ;; esac

# a .gitignore that already has the line: the first run prints nothing about it
J="$ROOT/ignore-has"
make_board "$J"
printf 'guild.db\nguild.v*\n' > "$J/.guild/.gitignore"
out="$(up "$J")"
expect "a .gitignore that already has the line: exit 0" "exit=0" "$(code "$out")"
case "$out" in *"Changed .guild/.gitignore"*) echo "FAIL a .gitignore that already has the line: no changed line is printed"; fail=1 ;; *) echo "PASS a .gitignore that already has the line: no changed line is printed" ;; esac
expect "a .gitignore that already has the line: the file is as it was" "guild.db|guild.v*" "$(paste -sd'|' "$J/.guild/.gitignore")"

# an older backup is kept and the summary says it is older
A="$ROOT/oldbackup"
make_board "$A"
cp "$B/.guild/guild.v11.db" "$A/.guild/guild.v11.db"
ba="$(sum "$A/.guild/guild.v11.db")"
out="$(up "$A")"
expect "an older backup: exit 0" "exit=0" "$(code "$out")"
expect "an older backup: it is not replaced" "$ba" "$(sum "$A/.guild/guild.v11.db")"
contains "an older backup: the summary says it is older" "older backup" "$out"
contains "an older backup: the closing line warns before a restore" "Check what it holds before you restore" "$out"
case "$out" in *"To go back to version 11"*) echo "FAIL an older backup: no plain go-back line"; fail=1 ;; *) echo "PASS an older backup: no plain go-back line" ;; esac

# ======================================================================================
# 6. Applying schema.sql alone over a version 11 board leaves it at 11 (the skills read the
#    version first and send an 11 board to the upgrade)
# ======================================================================================
P="$ROOT/plain"
make_board "$P"
"$TURSO" -q "$P/.guild/guild.db" < "$V12" > /dev/null 2>&1
expect "schema.sql alone leaves a version 11 board at version 11" "11" "$(q "$P" "SELECT version FROM schema_version;")"

# ======================================================================================
# 7. The clean-tree command of a shift: the one in shift/SKILL.md and the one in
#    docs/expectations.md are the same text, and it passes or fails as the rules say
# ======================================================================================
extract() { # FILE: the lines from `f=.guild/.gitignore;` to the line that ends with `echo "working tree is dirty"`
  awk '/^f=\.guild\/\.gitignore; all=/ {on=1} on {print} on && /\|\| echo "working tree is dirty"$/ {exit}' "$1"
}
TREE_CMD="$(extract "$PLUGIN/skills/shift/SKILL.md")"
[ -n "$TREE_CMD" ] && echo "PASS the shift skill has the clean-tree command" || { echo "FAIL the shift skill has the clean-tree command"; fail=1; }
expect "the shift skill and expectations.md give the same clean-tree command" "$TREE_CMD" "$(extract "$PLUGIN/docs/expectations.md")"
printf '%s\n' "$TREE_CMD" > "$ROOT/tree.sh"
# tree DIR: what the command prints in DIR (nothing means clean)
tree() { (cd "$1" && sh "$ROOT/tree.sh" 2>&1); }
clean_is()  { expect "$1" "" "$(tree "$2")"; }
dirty_is()  { expect "$1" "working tree is dirty" "$(tree "$2")"; }

S="$ROOT/shift-tree"
mkdir -p "$S/.guild"
git -C "$S" init -q .
git -C "$S" config user.email guild@example.invalid
git -C "$S" config user.name guild
printf 'guild.db\ndashboard.html\n' > "$S/.guild/.gitignore"
printf 'version: 7\n' > "$S/.guild/config.yaml"
git -C "$S" add -A
git -C "$S" commit -q -m init
reset_tree() { git -C "$S" reset -q --hard HEAD; git -C "$S" clean -q -fdx; }

clean_is "clean tree: the command prints nothing" "$S"
printf 'guild.v*\n' >> "$S/.guild/.gitignore"
clean_is "only the guild.v* line added to .gitignore: clean" "$S"
git -C "$S" add .guild/.gitignore
clean_is "only the guild.v* line added and staged: clean" "$S"
reset_tree
printf 'guild.v*\n' >> "$S/.guild/.gitignore"; printf 'extra\n' >> "$S/.guild/.gitignore"
dirty_is "the guild.v* line and one more edit in .gitignore: dirty" "$S"
reset_tree
printf 'guild.v*\n' >> "$S/.guild/.gitignore"; printf '\n\n' >> "$S/.guild/.gitignore"
dirty_is "the guild.v* line and blank lines at the end: dirty" "$S"
reset_tree
printf 'guild.db\n' > "$S/.guild/.gitignore"
dirty_is "a line removed from .gitignore: dirty" "$S"
reset_tree
rm "$S/.guild/.gitignore"
dirty_is ".gitignore deleted: dirty" "$S"
reset_tree
printf 'guild.v*\n' >> "$S/.guild/.gitignore"; printf 'x\n' >> "$S/.guild/config.yaml"
dirty_is "the guild.v* line and another tracked file changed: dirty" "$S"
reset_tree
printf 'guild.v*\n' >> "$S/.guild/.gitignore"; printf 'x\n' > "$S/notes.txt"
dirty_is "the guild.v* line and a new untracked file: dirty" "$S"
reset_tree
printf 'x\n' >> "$S/.guild/config.yaml"
dirty_is "another tracked file changed alone: dirty" "$S"
reset_tree
printf 'x\n' > "$S/notes.txt"
dirty_is "a new untracked file alone: dirty" "$S"
reset_tree

# HEAD already has the guild.v* line and the working file loses it
printf 'guild.db\ndashboard.html\nguild.v*\n' > "$S/.guild/.gitignore"
git -C "$S" commit -q -am "has guild.v*"
printf 'guild.db\ndashboard.html\n' > "$S/.guild/.gitignore"
dirty_is "HEAD has guild.v* and the working .gitignore loses it: dirty" "$S"
reset_tree

# every git subcommand the clean-tree command runs is on the shift skill's list of allowed ones
list="$(grep -A2 'The git commands a shift may run are' "$PLUGIN/skills/shift/SKILL.md" | tr '\n' ' ')"
used="$(printf '%s\n' "$TREE_CMD" | grep -o 'git [a-z-]*' | awk '{print $2}' | sort -u)"
expect "the clean-tree command uses git status and git show" "show status" "$(printf '%s' "$used" | tr '\n' ' ' | sed 's/ $//')"
for sub in $used; do
  case "$list" in *"\`$sub\`"*) echo "PASS the shift skill lists git $sub as allowed" ;; *) echo "FAIL the shift skill lists git $sub as allowed"; fail=1 ;; esac
done

# a repository where .guild/.gitignore is new: only guild.v* counts
S2="$ROOT/shift-tree-new"
mkdir -p "$S2/.guild"
git -C "$S2" init -q .
git -C "$S2" config user.email guild@example.invalid
git -C "$S2" config user.name guild
printf 'readme\n' > "$S2/README"
git -C "$S2" add -A
git -C "$S2" commit -q -m init
printf 'guild.v*\n' > "$S2/.guild/.gitignore"
clean_is "a new .gitignore that holds only guild.v*: clean" "$S2"
printf 'guild.db\n' >> "$S2/.guild/.gitignore"
dirty_is "a new .gitignore that holds more than guild.v*: dirty" "$S2"

# the project is below the root of the repository
S3="$ROOT/shift-tree-sub"
mkdir -p "$S3/app/.guild"
git -C "$S3" init -q .
git -C "$S3" config user.email guild@example.invalid
git -C "$S3" config user.name guild
printf 'guild.db\n' > "$S3/app/.guild/.gitignore"
git -C "$S3" add -A
git -C "$S3" commit -q -m init
printf 'guild.v*\n' >> "$S3/app/.guild/.gitignore"
clean_is "the project below the repository root, only guild.v* added: clean" "$S3/app"

# the real thing: a board made by the upgrade, committed before, then upgraded
U="$ROOT/shift-tree-upgrade"
make_board "$U"
git -C "$U" init -q .
git -C "$U" config user.email guild@example.invalid
git -C "$U" config user.name guild
git -C "$U" add .guild/.gitignore .guild/config.yaml
git -C "$U" commit -q -m init
clean_is "before the upgrade the tree is clean" "$U"
out="$(up "$U")"
expect "upgrade in a repository: exit 0" "exit=0" "$(code "$out")"
expect "upgrade in a repository: the only change is .guild/.gitignore" " M .guild/.gitignore" "$(git -C "$U" status --porcelain)"
clean_is "after the upgrade the tree counts as clean for the next shift" "$U"

echo
[ "$fail" = 0 ] && echo "ALL CHECKS HELD" || { echo "SOME CHECKS FAILED"; exit 1; }
