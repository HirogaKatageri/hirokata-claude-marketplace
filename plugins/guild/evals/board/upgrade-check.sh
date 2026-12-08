#!/bin/bash
# Upgrade check, three parts. No model is involved, no app is started and nothing is paid for.
#   Part A (history, kept): builds a seeded schema version 11 board from the frozen schema-v11.sql,
#     runs skills/check-in/scripts/upgrade-11-to-12.sh on it (by hand now, against the frozen
#     skills/check-in/scripts/schema-v12.sql) and checks what is left.
#   Part B (history, kept): builds a seeded schema version 12 board from schema-v12.sql, runs
#     skills/check-in/scripts/upgrade-12-to-13.sh on it (it applies the frozen schema-v13.sql,
#     because schema.sql is version 14) and checks the backup, every row, the new auto_close
#     column, the rerun, an interrupted run and every refusal. It ends with the chain, a version 11
#     board upgraded by hand to 12 and then to 13.
#   Part C: builds a seeded version 13 board (the seed of Part B, upgraded, then cancelled work with
#     issues open on it), runs skills/check-in/scripts/upgrade-13-to-14.sh and checks the backup, that
#     exactly the issues on cancelled work are closed with a moved and a closed event by the actor
#     `upgrade`, that every other row is the same, the objects of a fresh version 14 board, the
#     record, the rerun, an interrupted and a killed run, every refusal, and that a broken copy of the
#     plugin leaves the live board at 13. It ends with the chains 12 to 14 and 11 to 14.
# All parts run the upgrade a second time, an interrupted upgrade and the refusals. The last section
# checks the clean-tree command of a shift.
# Exit 0 means every check held. Usage: upgrade-check.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PLUGIN="$(cd "$HERE/../.." && pwd)"
V11="$HERE/schema-v11.sql"
V12="$PLUGIN/skills/check-in/scripts/schema-v12.sql"   # the frozen version 12 schema
V13="$PLUGIN/skills/check-in/scripts/schema-v13.sql"   # the frozen version 13 schema
UPGRADE="$PLUGIN/skills/check-in/scripts/upgrade-11-to-12.sh"
UPGRADE_SQL="$PLUGIN/skills/check-in/scripts/upgrade-11-to-12.sql"
UPGRADE13="$PLUGIN/skills/check-in/scripts/upgrade-12-to-13.sh"
UPGRADE13_SQL="$PLUGIN/skills/check-in/scripts/upgrade-12-to-13.sql"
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
expect "upgrade-11-to-12.sql copies the issue table of schema-v12.sql" "$a" "$b"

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
# 6. Applying a schema alone over an older board leaves its version where it was (the skills read
#    the version first and send the board to the upgrade)
# ======================================================================================
P="$ROOT/plain"
make_board "$P"
"$TURSO" -q "$P/.guild/guild.db" < "$V12" > /dev/null 2>&1
expect "schema-v12.sql alone leaves a version 11 board at version 11" "11" "$(q "$P" "SELECT version FROM schema_version;")"


# ======================================================================================
# PART B. Version 12 to version 13
# ======================================================================================
up13() { (cd "$1" && bash "$UPGRADE13" 2>&1; echo "exit=$?"); }

# A version 12 board, made from the frozen schema-v12.sql, with work in every table.
make_board12() { # DIR
  mkdir -p "$1/.guild"
  printf 'version: 7\nbackend: local\n' > "$1/.guild/config.yaml"
  printf 'guild.db\nguild.db-*\nguild.db.*\ndashboard.html\n' > "$1/.guild/.gitignore"
  "$TURSO" -q "$1/.guild/guild.db" < "$V12" > /dev/null 2>&1
  q "$1" "
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';
INSERT INTO goal (id,title,body,success_criteria,priority,created_at,updated_at) VALUES ('GOAL-001','finished goal','with | a pipe and a \"quote\"','c1',2,'2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-002','running goal','c2','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-003','complete but open','c3','2026-01-03T00:00:00Z','2026-01-03T00:00:00Z');
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-004','nothing yet','c4','2026-01-04T00:00:00Z','2026-01-04T00:00:00Z');
INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-001','GOAL-001','p1','approved','user','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-002','GOAL-002','p2','approved','user','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-003','GOAL-003','p3','approved','orchestrator','2026-01-03T00:00:00Z','2026-01-03T00:00:00Z','2026-01-03T00:00:00Z');
INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-004','GOAL-002','p4 draft','2026-01-04T00:00:00Z','2026-01-04T00:00:00Z');
INSERT INTO requirement (id,project_id,title,body,created_at,updated_at) VALUES ('REQ-001','PROJ-001','r1','criteria','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-002','PROJ-002','r2','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-003','PROJ-003','r3','2026-01-03T00:00:00Z','2026-01-03T00:00:00Z');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-004','PROJ-004','r4','2026-01-04T00:00:00Z','2026-01-04T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,body,files,created_at,updated_at) VALUES ('PLAN-001','REQ-001','a','plan; body;','[\"a.ts\"]','2026-01-01T00:00:00Z','2026-01-01T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,files,created_at,updated_at) VALUES ('PLAN-002','REQ-002','b','[]','2026-01-02T00:00:00Z','2026-01-02T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,files,created_at,updated_at) VALUES ('PLAN-003','REQ-003','c','[]','2026-01-03T00:00:00Z','2026-01-03T00:00:00Z');
INSERT INTO plan (id,requirement_id,kind,title,files,created_at,updated_at) VALUES ('PLAN-004','REQ-002','fix','d','[]','2026-01-04T00:00:00Z','2026-01-04T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,files,created_at,updated_at) VALUES ('PLAN-005','REQ-004','e','[]','2026-01-05T00:00:00Z','2026-01-05T00:00:00Z');
INSERT INTO plan_capability VALUES ('PLAN-001','implement');
INSERT INTO plan_capability VALUES ('PLAN-002','rust');
INSERT INTO plan_capability VALUES ('PLAN-003','rust');
INSERT INTO plan_dependency (plan_id,depends_on) VALUES ('PLAN-004','PLAN-002');
INSERT INTO project_dependency (project_id,depends_on) VALUES ('PROJ-002','PROJ-001');
UPDATE plan SET status='in-progress', claimed_by='developer', started_at='2026-02-01T00:00:00Z' WHERE id='PLAN-001';
UPDATE plan SET status='done', finished_at='2026-02-02T00:00:00Z' WHERE id='PLAN-001';
UPDATE project SET reviewed_by='reviewer', reviewed_at='2026-02-03T00:00:00Z', review_rounds=1, documented_at='2026-02-04T00:00:00Z' WHERE id='PROJ-001';
UPDATE plan SET status='in-progress', claimed_by='developer', started_at='2026-02-05T00:00:00Z' WHERE id='PLAN-002';
UPDATE plan SET status='in-progress', claimed_by='developer', started_at='2026-02-05T00:00:00Z' WHERE id='PLAN-003';
UPDATE plan SET status='done', finished_at='2026-02-06T00:00:00Z' WHERE id='PLAN-003';
UPDATE project SET reviewed_by='reviewer', reviewed_at='2026-02-07T00:00:00Z', review_rounds=1, documented_at='2026-02-08T00:00:00Z' WHERE id='PROJ-003';
INSERT INTO plan_log (plan_id,ts,agent,entry) VALUES ('PLAN-002','2026-02-05T00:00:01Z','developer','started; code line;');
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,severity,status,title,body,file,line,found_by,fix_plan_id,fix_ref,created_at,updated_at)
 VALUES ('ISSUE-001','PROJ-002','REQ-002','PLAN-002','review','minor','in-progress','an issue','body','src/a.ts',12,'reviewer','PLAN-004','','2026-02-09T00:00:00Z','2026-02-09T00:00:00Z');
INSERT INTO issue (id,project_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-002','PROJ-002','user','user issue','user','2026-02-10T00:00:00Z','2026-02-10T00:00:00Z');
INSERT INTO doc (slug,project_id,title,body,kind,author,created_at,updated_at) VALUES ('doc-one','PROJ-001','One','Body one','technical','librarian','2026-02-04T00:00:00Z','2026-02-04T00:00:00Z');
INSERT INTO doc (slug,title,body,created_at,updated_at) VALUES ('doc-two','Two','Body two','2026-02-04T00:00:00Z','2026-02-04T00:00:00Z');
UPDATE doc SET body = 'Body one, revised' WHERE slug = 'doc-one';
INSERT INTO doc_tag VALUES ('doc-one','checkout');
INSERT INTO doc_edge (from_slug,rel,to_slug,note,created_by,created_at) VALUES ('doc-one','relates-to','doc-two','a note','librarian','2026-02-04T00:00:00Z');
UPDATE goal SET status='done' WHERE id='GOAL-001';
" > /dev/null
}
snapshot12() { # DIR: every row of every table but the new column, as text
  q "$1" "
SELECT json_object('i',id,'t',title,'b',body,'s',success_criteria,'st',status,'p',priority,'c',created_at,'u',updated_at) FROM goal ORDER BY id;
SELECT json_object('i',id,'g',goal_id,'t',title,'b',body,'st',status,'p',priority,'ab',approved_by,'aa',approved_at,'sh',shape,'rb',reviewed_by,'ra',reviewed_at,'rr',review_rounds,'d',documented_at,'c',created_at,'u',updated_at) FROM project ORDER BY id;
SELECT json_object('i',id,'p',project_id,'t',title,'b',body,'st',status,'pr',priority,'c',created_at,'u',updated_at) FROM requirement ORDER BY id;
SELECT json_object('i',id,'r',requirement_id,'k',kind,'t',title,'b',body,'f',files,'st',status,'pr',priority,'cb',claimed_by,'sa',started_at,'fa',finished_at,'c',created_at,'u',updated_at) FROM plan ORDER BY id;
SELECT json_object('p',plan_id,'c',capability) FROM plan_capability ORDER BY plan_id, capability;
SELECT json_object('p',plan_id,'d',depends_on) FROM plan_dependency ORDER BY plan_id, depends_on;
SELECT json_object('p',project_id,'d',depends_on) FROM project_dependency ORDER BY project_id, depends_on;
SELECT json_object('i',id,'p',plan_id,'ts',ts,'a',agent,'e',entry) FROM plan_log ORDER BY id;
SELECT json_object('i',id,'p',project_id,'r',requirement_id,'pl',plan_id,'so',source,'sv',severity,'st',status,'t',title,'b',body,'f',file,'l',line,'by',found_by,'fp',fix_plan_id,'fr',fix_ref,'c',created_at,'u',updated_at) FROM issue ORDER BY id;
SELECT json_object('s',slug,'p',project_id,'t',title,'b',body,'k',kind,'st',status,'a',author,'c',created_at,'u',updated_at) FROM doc ORDER BY slug;
SELECT json_object('s',slug,'t',tag) FROM doc_tag ORDER BY slug, tag;
SELECT json_object('f',from_slug,'r',rel,'t',to_slug,'n',note,'by',created_by,'c',created_at) FROM doc_edge ORDER BY from_slug, rel, to_slug;
SELECT json_object('s',slug,'t',title,'b',body,'st',status,'r',replaced_at) FROM doc_revision ORDER BY id;
SELECT json_object('i',id,'ts',ts,'a',actor,'v',verb,'t',subject_type,'s',subject_id,'p',payload) FROM event ORDER BY id;
SELECT key||'='||value FROM guild_state WHERE key IN ('last-checkin','actor') ORDER BY key;"
}
fingerprint13() { { snapshot12 "$1"; q "$1" "SELECT version FROM schema_version;"; } | sha256sum | cut -d' ' -f1; }
objects13="SELECT type||':'||name||':'||COALESCE(sql,'') FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name;"

B2="$ROOT/b-main"
make_board12 "$B2"
expect "seed 12: the board is at version 12" "12" "$(q "$B2" "SELECT version FROM schema_version;")"
expect "seed 12: it has no auto_close column" "0" "$(q "$B2" "SELECT COUNT(*) FROM pragma_table_info('goal') WHERE name='auto_close';")"
expect "seed 12: it has several goals, one done" "4|1" "$(q "$B2" "SELECT COUNT(*)||'|'||SUM(status='done') FROM goal;")"
expect "seed 12: GOAL-003 is complete but still open (the old board never closed it)" "GOAL-003" "$(q "$B2" "SELECT id FROM v_goals_complete;")"
expect "seed 12: it has an event history" "yes" "$(q "$B2" "SELECT CASE WHEN COUNT(*) > 30 THEN 'yes' ELSE 'no' END FROM event;")"
events12="$(q "$B2" "SELECT COUNT(*)||'|'||MAX(id) FROM event;")"
snap12="$(snapshot12 "$B2")"
goal_status12="$(q "$B2" "SELECT group_concat(id||':'||status, ',') FROM (SELECT id, status FROM goal ORDER BY id);")"

out="$(up13 "$B2")"
expect "12-13: the upgrade exits 0" "exit=0" "$(code "$out")"
contains "12-13: it says where the backup is" ".guild/guild.v12.db" "$out"
[ -f "$B2/.guild/guild.v12.db" ] && echo "PASS 12-13: the backup file exists" || { echo "FAIL 12-13: the backup file exists"; fail=1; }
expect "12-13: the backup reports version 12" "12" "$(qf "$B2/.guild/guild.v12.db" "SELECT version FROM schema_version;")"
expect "12-13: the backup is the old board (every row the same)" "$snap12" "$(q2() { printf '%s\n' "$2" | "$TURSO" -q -m list "$1" 2>&1; }; mkdir -p "$ROOT/bk"; rm -rf "$ROOT/bk/.guild"; mkdir -p "$ROOT/bk/.guild"; cp "$B2/.guild/guild.v12.db" "$ROOT/bk/.guild/guild.db"; snapshot12 "$ROOT/bk")"
backup12_sum="$(sum "$B2/.guild/guild.v12.db")"
expect "12-13: the board is at version 13" "13" "$(q "$B2" "SELECT version FROM schema_version WHERE id = 1;")"
expect "12-13: foreign_key_check is empty" "" "$(q "$B2" "PRAGMA foreign_key_check;")"
expect "12-13: every row of every table is the same" "$snap12" "$(snapshot12 "$B2")"
expect "12-13: auto_close is 1 on every goal" "4|4" "$(q "$B2" "SELECT COUNT(*)||'|'||SUM(auto_close = 1) FROM goal;")"
expect "12-13: the event count and the newest event id are the same" "$events12" "$(q "$B2" "SELECT COUNT(*)||'|'||MAX(id) FROM event;")"
expect "12-13: no goal moved (a done goal stays done, a complete open goal stays open)" "$goal_status12" "$(q "$B2" "SELECT group_concat(id||':'||status, ',') FROM (SELECT id, status FROM goal ORDER BY id);")"
expect "12-13: the upgrade is recorded in guild_state" "12|13|.guild/guild.v12.db" "$(q "$B2" "SELECT json_extract(value,'\$.from')||'|'||json_extract(value,'\$.to')||'|'||json_extract(value,'\$.backup') FROM guild_state WHERE key='upgrade-v13';")"
expect "12-13: the backup is kept out of git" "1" "$(grep -cxF 'guild.v*' "$B2/.guild/.gitignore")"
expect "12-13: the work and fresh copies are gone" "" "$(find "$B2/.guild" \( -name '*work*' -o -name '*fresh*' -o -name '*.tmp*' \) -print)"
expect "12-13: v_brief has 27 facts" "27|1|27" "$(q "$B2" "SELECT COUNT(*)||'|'||MIN(ord)||'|'||MAX(ord) FROM v_brief;")"
expect "12-13: v_goals_complete still lists the complete goal, with its switch" "GOAL-003|1" "$(q "$B2" "SELECT id||'|'||auto_close FROM v_goals_complete;")"
contains "12-13: the upgrade names the complete goal it left open" "GOAL-003  complete but open" "$out"
contains "12-13: and says to close it by hand" "Close each by hand if you agree" "$out"
# a hand close on a copy, so the board the later checks use stays as the upgrade left it
rm -rf "$ROOT/b-close"; mkdir -p "$ROOT/b-close/.guild"; cp "$B2/.guild/guild.db" "$ROOT/b-close/.guild/guild.db"
expect "12-13: the owner closes that goal by hand, with the guarded statement" "GOAL-003|done" "$(q "$ROOT/b-close" "UPDATE goal SET status='done' WHERE id='GOAL-003' AND status IN ('open','in-progress') RETURNING id||'|'||status;")"
expect "12-13: the hand close wrote a moved event" "moved|in-progress|done" "$(q "$ROOT/b-close" "SELECT verb||'|'||json_extract(payload,'\$.from')||'|'||json_extract(payload,'\$.to') FROM event WHERE subject_id='GOAL-003' ORDER BY id DESC LIMIT 1;")"

# a fresh 13 board and the upgraded board are the same board
F2="$ROOT/b-fresh"
mkdir -p "$F2/.guild"
"$TURSO" -q "$F2/.guild/guild.db" < "$V13" > /dev/null 2>&1
expect "12-13: a fresh version 13 board is at 13" "13" "$(q "$F2" "SELECT version FROM schema_version;")"
expect "12-13: the upgraded board has the same tables, views, triggers, indexes and checks as a fresh 13 board" "$(q "$F2" "$objects13")" "$(q "$B2" "$objects13")"
expect "12-13: the goal table has the same columns" "$(q "$F2" "SELECT group_concat(name||':'||type||':'||\"notnull\"||':'||COALESCE(dflt_value,'')||':'||pk, ',') FROM pragma_table_info('goal');")" "$(q "$B2" "SELECT group_concat(name||':'||type||':'||\"notnull\"||':'||COALESCE(dflt_value,'')||':'||pk, ',') FROM pragma_table_info('goal');")"
for t in goal project requirement plan; do
  a="$(sed -n "/^CREATE TABLE IF NOT EXISTS $t (/,/^) STRICT;/p" "$V13" | sed "s/CREATE TABLE IF NOT EXISTS $t (/CREATE TABLE ${t}_v13 (/")"
  b="$(sed -n "/^CREATE TABLE ${t}_v13 (/,/^) STRICT;/p" "$UPGRADE13_SQL")"
  expect "12-13: upgrade-12-to-13.sql copies the $t table of schema-v13.sql" "$a" "$b"
done
expect "12-13: the upgraded board refuses a bad cancelled word (CHECK of the new status list)" "CHECK" "$(q "$B2" "UPDATE goal SET status='bogus' WHERE id='GOAL-004';" | grep -o CHECK | head -1)"
expect "12-13: a goal created without auto_close has it true" "1" "$(q "$B2" "INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-009','n','c',$NOW,$NOW); SELECT auto_close FROM goal WHERE id='GOAL-009';")"
q "$B2" "INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','PLAN-005','reason','dropped after the upgrade')); UPDATE plan SET status='cancelled' WHERE id='PLAN-005';" > /dev/null
expect "12-13: a cancel works on the upgraded board" "cancelled|dropped after the upgrade" "$(q "$B2" "SELECT status FROM plan WHERE id='PLAN-005';")|$(q "$B2" "SELECT json_extract(payload,'\$.reason') FROM event WHERE verb='cancelled' AND subject_id='PLAN-005';")"
q "$B2" "UPDATE project SET documented_at='2026-03-01T00:00:00Z' WHERE id='PROJ-002' AND 0;" > /dev/null

# running it again
B3="$ROOT/b-again"
make_board12 "$B3"; up13 "$B3" > /dev/null
fp_before="$(fingerprint13 "$B3")"
board_sum="$(sum "$B3/.guild/guild.db")"
b3_backup="$(sum "$B3/.guild/guild.v12.db")"
out="$(up13 "$B3")"
expect "12-13: a second run exits 0" "exit=0" "$(code "$out")"
contains "12-13: a second run says already at version 13" "already at version 13" "$out"
expect "12-13: a second run leaves the backup alone" "$b3_backup" "$(sum "$B3/.guild/guild.v12.db")"
expect "12-13: a second run changes nothing" "$fp_before" "$(fingerprint13 "$B3")"
expect "12-13: a second run leaves the board file as it was" "$board_sum" "$(sum "$B3/.guild/guild.db")"

# an interrupted upgrade: a backup and a half-made work copy are left behind
I2="$ROOT/b-interrupted"
make_board12 "$I2"
snap_i2="$(snapshot12 "$I2")"
(cd "$I2" && qf ".guild/guild.db" "VACUUM INTO '.guild/guild.v12.db';" > /dev/null 2>&1)
(cd "$I2" && qf ".guild/guild.db" "VACUUM INTO '.guild/guild.v13-work.db';" > /dev/null 2>&1)
"$TURSO" -q -m list "$I2/.guild/guild.v13-work.db" < "$UPGRADE13_SQL" > /dev/null 2>&1   # a stale, half-made copy
(cd "$I2" && qf ".guild/guild.db" "VACUUM INTO '.guild/guild.v13-fresh.db';" > /dev/null 2>&1)
expect "12-13 interrupted: the live board is still at version 12" "12" "$(q "$I2" "SELECT version FROM schema_version;")"
i2_backup="$(sum "$I2/.guild/guild.v12.db")"
out="$(up13 "$I2")"
expect "12-13 interrupted: the next run completes" "exit=0" "$(code "$out")"
contains "12-13 interrupted: it keeps the existing backup" "Keeping the existing backup" "$out"
expect "12-13 interrupted: the existing backup was not overwritten" "$i2_backup" "$(sum "$I2/.guild/guild.v12.db")"
expect "12-13 interrupted: the board is at version 13" "13" "$(q "$I2" "SELECT version FROM schema_version;")"
expect "12-13 interrupted: every row is the same, nothing doubled or lost" "$snap_i2" "$(snapshot12 "$I2")"
expect "12-13 interrupted: no work copy is left" "" "$(find "$I2/.guild" \( -name '*work*' -o -name '*fresh*' -o -name '*.tmp*' \) -print)"

# a run that is killed (SIGKILL) after the SQL ran on the copy and before the swap: the live board is
# untouched and the next run finishes. TURSO is a wrapper that kills the runner when it is asked to
# build the fresh board it compares with.
K2="$ROOT/b-killed"
make_board12 "$K2"
cat > "$ROOT/kill.sh" <<WRAP
#!/bin/bash
for a in "\$@"; do last="\$a"; done
if [ "\$last" = ".guild/guild.v13-fresh.db" ]; then pkill -9 -f "upgrade-12-to-13.sh"; sleep 5; fi
exec "$TURSO" "\$@"
WRAP
chmod +x "$ROOT/kill.sh"
before="$(sum "$K2/.guild/guild.db")"
out="$(cd "$K2" && TURSO="$ROOT/kill.sh" bash "$UPGRADE13" 2>&1; echo "exit=$?")"
expect "12-13 killed: the run did not finish" "137" "${out##*exit=}"
expect "12-13 killed: the live board is still at version 12" "12" "$(q "$K2" "SELECT version FROM schema_version;")"
expect "12-13 killed: the live board file is unchanged" "$before" "$(sum "$K2/.guild/guild.db")"
[ -f "$K2/.guild/guild.v13-work.db" ] && echo "PASS 12-13 killed: a work copy was left behind" || { echo "FAIL 12-13 killed: a work copy was left behind"; fail=1; }
out="$(up13 "$K2")"
expect "12-13 killed: the next run completes" "exit=0" "$(code "$out")"
expect "12-13 killed: the board is at version 13" "13" "$(q "$K2" "SELECT version FROM schema_version;")"
expect "12-13 killed: nothing is left over" "" "$(find "$K2/.guild" \( -name '*work*' -o -name '*fresh*' -o -name '*.tmp*' \) -print)"

# a board with no goals
E2="$ROOT/b-empty"
mkdir -p "$E2/.guild"
printf 'version: 7\nbackend: local\n' > "$E2/.guild/config.yaml"
"$TURSO" -q "$E2/.guild/guild.db" < "$V12" > /dev/null 2>&1
out="$(up13 "$E2")"
expect "12-13: an empty version 12 board upgrades" "exit=0" "$(code "$out")"
expect "12-13: an empty board ends at version 13" "13" "$(q "$E2" "SELECT version FROM schema_version;")"
[ -f "$E2/.guild/guild.v12.db" ] && echo "PASS 12-13: an empty board still gets the backup" || { echo "FAIL 12-13: an empty board still gets the backup"; fail=1; }

# refusals: the board is not touched and no backup is made
refuse13() { # NAME DIR WANTED_EXIT [NEEDLE]
  local dir="$2" before out
  before="$(sum "$dir/.guild/guild.db")"
  out="$(up13 "$dir")"
  expect "$1: exit code" "exit=$3" "$(code "$out")"
  [ -z "${4:-}" ] || contains "$1: message" "$4" "$out"
  expect "$1: the board file is unchanged" "$before" "$(sum "$dir/.guild/guild.db")"
}
K3="$ROOT/b-kumiai"
make_board12 "$K3"
printf 'version: 7\nbackend: kumiai\nkumiai:\n  url: https://example.invalid\n  workspace: ws-1\n' > "$K3/.guild/config.yaml"
refuse13 "12-13 a kumiai config" "$K3" 2 "local boards only"
[ ! -e "$K3/.guild/guild.v12.db" ] && echo "PASS 12-13 a kumiai config: no backup was made" || { echo "FAIL 12-13 a kumiai config: no backup was made"; fail=1; }
V11B="$ROOT/b-v11"
make_board "$V11B"
refuse13 "12-13 a version 11 board" "$V11B" 3 "upgrade-11-to-12.sh"
[ ! -e "$V11B/.guild/guild.v12.db" ] && echo "PASS 12-13 a version 11 board: no backup was made" || { echo "FAIL 12-13 a version 11 board: no backup was made"; fail=1; }
V10B="$ROOT/b-v10"
make_board12 "$V10B"
q "$V10B" "UPDATE schema_version SET version = 10 WHERE id = 1;" > /dev/null
refuse13 "12-13 a version 10 board" "$V10B" 3 "older than 11"
V14B="$ROOT/b-v14"
make_board12 "$V14B"
q "$V14B" "UPDATE schema_version SET version = 14 WHERE id = 1;" > /dev/null
refuse13 "12-13 a version 14 board" "$V14B" 3 "only takes version 12 to version 13"
NC="$ROOT/b-noconfig"
make_board12 "$NC"
rm "$NC/.guild/config.yaml"
refuse13 "12-13 no config" "$NC" 2 "No guild here"
WB="$ROOT/b-wrongbackup"
make_board12 "$WB"
cp "$F2/.guild/guild.db" "$WB/.guild/guild.v12.db"   # a backup that reports version 13
wb="$(sum "$WB/.guild/guild.v12.db")"
refuse13 "12-13 a backup that reports version 13" "$WB" 5 "never overwritten"
expect "12-13 a backup that reports version 13: the backup is not replaced" "$wb" "$(sum "$WB/.guild/guild.v12.db")"
expect "12-13 a backup that reports version 13: the board is still version 12" "12" "$(q "$WB" "SELECT version FROM schema_version;")"
CL="$ROOT/b-cloud"
make_board12 "$CL"
printf 'version: 7\ndb:\n  mode: cloud\n  url: libsql://example.invalid\n' > "$CL/.guild/config.yaml"
refuse13 "12-13 a cloud config" "$CL" 2 "mode: cloud"

# the board changes between the copy and the swap: exit 4, nothing changed
X2="$ROOT/b-changed"
make_board12 "$X2"
cat > "$ROOT/wrap13.sh" <<WRAP
#!/bin/bash
for a in "\$@"; do last="\$a"; done
if [ "\$last" = ".guild/guild.v13-work.db" ] && [ ! -e "$ROOT/wrap13.done" ]; then
  : > "$ROOT/wrap13.done"
  printf '%s\n' "INSERT INTO guild_state (key, value) VALUES ('late-write', 'x');" | "$TURSO" -q -m list .guild/guild.db > /dev/null 2>&1
fi
exec "$TURSO" "\$@"
WRAP
chmod +x "$ROOT/wrap13.sh"
out="$(cd "$X2" && TURSO="$ROOT/wrap13.sh" bash "$UPGRADE13" 2>&1; echo "exit=$?")"
expect "12-13 a board changed before the swap: exit code" "exit=4" "$(code "$out")"
contains "12-13 a board changed before the swap: message" "changed while the upgrade was running" "$out"
expect "12-13 a board changed before the swap: still version 12" "12" "$(q "$X2" "SELECT version FROM schema_version;")"
expect "12-13 a board changed before the swap: it upgrades on the next run and keeps the late write" "exit=0|x" "$(code "$(up13 "$X2")")|$(q "$X2" "SELECT value FROM guild_state WHERE key='late-write';")"

# .gitignore with no final newline
G2="$ROOT/b-ignore"
make_board12 "$G2"
printf 'dashboard.html' > "$G2/.guild/.gitignore"
out="$(up13 "$G2")"
expect "12-13 a .gitignore without a final newline: exit 0 and its own line" "exit=0|dashboard.html|guild.v*" "$(code "$out")|$(paste -sd'|' "$G2/.guild/.gitignore")"

# schema-v13.sql applied to a version 12 board without the upgrade leaves it at 12 (the skills read the
# version first and send it to the upgrade)
P2="$ROOT/b-plain"
make_board12 "$P2"
"$TURSO" -q "$P2/.guild/guild.db" < "$V13" > /dev/null 2>&1
expect "schema-v13.sql alone leaves a version 12 board at version 12" "12" "$(q "$P2" "SELECT version FROM schema_version;")"

# the whole chain: a version 11 board, upgraded by hand to 12 and then to 13
C2="$ROOT/b-chain"
make_board "$C2"
out="$(up "$C2")"
expect "chain: 11 to 12 by hand exits 0" "exit=0" "$(code "$out")"
out="$(up13 "$C2")"
expect "chain: 12 to 13 exits 0" "exit=0" "$(code "$out")"
expect "chain: the board is at version 13" "13" "$(q "$C2" "SELECT version FROM schema_version;")"
expect "chain: both backups exist" "yes" "$([ -f "$C2/.guild/guild.v11.db" ] && [ -f "$C2/.guild/guild.v12.db" ] && echo yes || echo no)"
expect "chain: the board is a fresh 13 board" "$(q "$F2" "$objects13")" "$(q "$C2" "$objects13")"
expect "chain: foreign_key_check is empty" "" "$(q "$C2" "PRAGMA foreign_key_check;")"

# ======================================================================================
# PART C. Version 13 to version 14
# ======================================================================================
UPGRADE14="$PLUGIN/skills/check-in/scripts/upgrade-13-to-14.sh"
UPGRADE14_SQL="$PLUGIN/skills/check-in/scripts/upgrade-13-to-14.sql"
up14() { (cd "$1" && bash "$UPGRADE14" 2>&1; echo "exit=$?"); }
objects14="$objects13"
F14="$ROOT/c-fresh"
mkdir -p "$F14/.guild"
"$TURSO" -q "$F14/.guild/guild.db" < "$PLUGIN/schema.sql" > /dev/null 2>&1
expect "13-14: a fresh version 14 board is at 14" "14" "$(q "$F14" "SELECT version FROM schema_version;")"

# A version 13 board: the seed of Part B, upgraded to 13, then with cancelled work and issues on it.
# The version 13 triggers close nothing, so the issues stay open on the cancelled work.
#   closed by the upgrade: ISSUE-001 (plan PLAN-002, cancelled with REQ-002), ISSUE-003 (project PROJ-004),
#     ISSUE-004 (plan PLAN-005, cancelled with PROJ-004), ISSUE-005 (REQ-005, inserted as cancelled, no event)
#   kept: ISSUE-002 (live project), ISSUE-006 (done), ISSUE-007 (wontfix), ISSUE-008 (linked by fix_plan_id
#     only to the cancelled PLAN-004), ISSUE-009 (a done project under a cancelled goal), ISSUE-010 (done)
CLOSED14="'ISSUE-001','ISSUE-003','ISSUE-004','ISSUE-005'"
make_board13() { # DIR
  make_board12 "$1"
  up13 "$1" > /dev/null
  q "$1" "
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','REQ-002','reason','req two dropped'));
UPDATE requirement SET status = 'cancelled' WHERE id = 'REQ-002';
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','PROJ-004','reason','draft dropped'));
UPDATE project SET status = 'cancelled' WHERE id = 'PROJ-004';
INSERT INTO requirement (id,project_id,title,status,created_at,updated_at) VALUES ('REQ-005','PROJ-002','r5 cancelled with no event','cancelled','2026-03-01T00:00:00Z','2026-03-01T00:00:00Z');
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-005','goal with a done project','c5','2026-03-01T00:00:00Z','2026-03-01T00:00:00Z');
INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-005','GOAL-005','p5','2026-03-01T00:00:00Z','2026-03-01T00:00:00Z');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-006','PROJ-005','r6','2026-03-01T00:00:00Z','2026-03-01T00:00:00Z');
INSERT INTO plan (id,requirement_id,title,files,created_at,updated_at) VALUES ('PLAN-006','REQ-006','f','[]','2026-03-01T00:00:00Z','2026-03-01T00:00:00Z');
UPDATE project SET status = 'proposed' WHERE id = 'PROJ-005';
UPDATE project SET status = 'approved', approved_by = 'user', approved_at = '2026-03-02T00:00:00Z', shape = 'single' WHERE id = 'PROJ-005';
UPDATE plan SET status = 'in-progress', claimed_by = 'developer', started_at = '2026-03-03T00:00:00Z' WHERE id = 'PLAN-006';
UPDATE plan SET status = 'done', finished_at = '2026-03-04T00:00:00Z' WHERE id = 'PLAN-006';
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','GOAL-005','reason','goal dropped'));
UPDATE goal SET status = 'cancelled' WHERE id = 'GOAL-005';
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,status,title,found_by,fix_plan_id,fix_ref,created_at,updated_at) VALUES
 ('ISSUE-003','PROJ-004',NULL,NULL,'user','open','on the cancelled project','u',NULL,'','2026-03-05T00:00:00Z','2026-03-05T00:00:00Z'),
 ('ISSUE-004','PROJ-004','REQ-004','PLAN-005','discovered','in-progress','on the cancelled plan','dev',NULL,'','2026-03-05T00:00:00Z','2026-03-05T00:00:00Z'),
 ('ISSUE-005','PROJ-002','REQ-005',NULL,'user','open','on a requirement cancelled with no event','u',NULL,'','2026-03-05T00:00:00Z','2026-03-05T00:00:00Z'),
 ('ISSUE-006','PROJ-004',NULL,NULL,'user','done','done','u',NULL,'sha1','2026-03-05T00:00:00Z','2026-03-05T00:00:00Z'),
 ('ISSUE-007','PROJ-004',NULL,NULL,'user','wontfix','dropped by hand','u',NULL,'','2026-03-05T00:00:00Z','2026-03-05T00:00:00Z'),
 ('ISSUE-008','PROJ-002',NULL,NULL,'user','open','linked only to a cancelled fix plan','u','PLAN-004','','2026-03-05T00:00:00Z','2026-03-05T00:00:00Z'),
 ('ISSUE-009','PROJ-005',NULL,NULL,'user','open','on a done project under a cancelled goal','u',NULL,'','2026-03-05T00:00:00Z','2026-03-05T00:00:00Z'),
 ('ISSUE-010','PROJ-002','REQ-002',NULL,'user','done','done on cancelled work','u',NULL,'sha2','2026-03-05T00:00:00Z','2026-03-05T00:00:00Z');
" > /dev/null
}
# every row of every table, with the closed issues' status and updated_at masked and the events up to $2
snapshot13() { # DIR MAX_EVENT_ID
  q "$1" "
SELECT json_object('i',id,'t',title,'b',body,'s',success_criteria,'st',status,'p',priority,'a',auto_close,'c',created_at,'u',updated_at) FROM goal ORDER BY id;
SELECT json_object('i',id,'g',goal_id,'t',title,'b',body,'st',status,'p',priority,'ab',approved_by,'aa',approved_at,'sh',shape,'rb',reviewed_by,'ra',reviewed_at,'rr',review_rounds,'d',documented_at,'c',created_at,'u',updated_at) FROM project ORDER BY id;
SELECT json_object('i',id,'p',project_id,'t',title,'b',body,'st',status,'pr',priority,'c',created_at,'u',updated_at) FROM requirement ORDER BY id;
SELECT json_object('i',id,'r',requirement_id,'k',kind,'t',title,'b',body,'f',files,'st',status,'pr',priority,'cb',claimed_by,'sa',started_at,'fa',finished_at,'c',created_at,'u',updated_at) FROM plan ORDER BY id;
SELECT json_object('p',plan_id,'c',capability) FROM plan_capability ORDER BY plan_id, capability;
SELECT json_object('p',plan_id,'d',depends_on) FROM plan_dependency ORDER BY plan_id, depends_on;
SELECT json_object('p',project_id,'d',depends_on) FROM project_dependency ORDER BY project_id, depends_on;
SELECT json_object('i',id,'p',plan_id,'ts',ts,'a',agent,'e',entry) FROM plan_log ORDER BY id;
SELECT json_object('i',id,'p',project_id,'r',requirement_id,'pl',plan_id,'so',source,'sv',severity,'st',CASE WHEN id IN ($CLOSED14) THEN 'closed' ELSE status END,'t',title,'b',body,'f',file,'l',line,'by',found_by,'fp',fix_plan_id,'fr',fix_ref,'c',created_at,'u',CASE WHEN id IN ($CLOSED14) THEN 'closed' ELSE updated_at END) FROM issue ORDER BY id;
SELECT json_object('s',slug,'p',project_id,'t',title,'b',body,'k',kind,'st',status,'a',author,'c',created_at,'u',updated_at) FROM doc ORDER BY slug;
SELECT json_object('s',slug,'t',tag) FROM doc_tag ORDER BY slug, tag;
SELECT json_object('f',from_slug,'r',rel,'t',to_slug,'n',note,'by',created_by,'c',created_at) FROM doc_edge ORDER BY from_slug, rel, to_slug;
SELECT json_object('s',slug,'t',title,'b',body,'st',status,'r',replaced_at) FROM doc_revision ORDER BY id;
SELECT json_object('i',id,'ts',ts,'a',actor,'v',verb,'t',subject_type,'s',subject_id,'p',payload) FROM event WHERE id <= $2 ORDER BY id;
SELECT key||'='||value FROM guild_state WHERE key NOT IN ('upgrade-v14') ORDER BY key;"
}
fingerprint14() { { snapshot13 "$1" 999999; q "$1" "SELECT version FROM schema_version;"; } | sha256sum | cut -d' ' -f1; }

C3="$ROOT/c-main"
make_board13 "$C3"
expect "seed 13: the board is at version 13" "13" "$(q "$C3" "SELECT version FROM schema_version;")"
expect "seed 13: the version 13 cancels closed no issue (every issue is as it was filed)" "ISSUE-001=in-progress,ISSUE-002=open,ISSUE-003=open,ISSUE-004=in-progress,ISSUE-005=open,ISSUE-006=done,ISSUE-007=wontfix,ISSUE-008=open,ISSUE-009=open,ISSUE-010=done" "$(q "$C3" "SELECT group_concat(id||'='||status, ',') FROM (SELECT id, status FROM issue ORDER BY id);")"
expect "seed 13: cancelled work at every level, REQ-005 with no event" "PLAN-002,PLAN-004,PLAN-005|REQ-002,REQ-004,REQ-005|PROJ-004|GOAL-005|0" "$(q "$C3" "SELECT (SELECT group_concat(id, ',') FROM (SELECT id FROM plan WHERE status='cancelled' ORDER BY id))||'|'||(SELECT group_concat(id, ',') FROM (SELECT id FROM requirement WHERE status='cancelled' ORDER BY id))||'|'||(SELECT group_concat(id, ',') FROM project WHERE status='cancelled')||'|'||(SELECT group_concat(id, ',') FROM goal WHERE status='cancelled')||'|'||(SELECT COUNT(*) FROM event WHERE subject_id='REQ-005' AND verb='cancelled');")"
expect "seed 13: the done project under the cancelled goal is still done" "done" "$(q "$C3" "SELECT status FROM project WHERE id='PROJ-005';")"
events13="$(q "$C3" "SELECT MAX(id) FROM event;")"
count13="$(q "$C3" "SELECT COUNT(*) FROM event;")"
state13="$(q "$C3" "SELECT COUNT(*) FROM guild_state;")"
snap13="$(snapshot13 "$C3" "$events13")"
open13="$(q "$C3" "SELECT COUNT(*) FROM issue WHERE status IN ('open','in-progress');")"

out="$(up14 "$C3")"
expect "13-14: the upgrade exits 0" "exit=0" "$(code "$out")"
contains "13-14: it says where the backup is" ".guild/guild.v13.db" "$out"
contains "13-14: it says how many issues it closed" "issues closed: 4 (" "$out"
[ -f "$C3/.guild/guild.v13.db" ] && echo "PASS 13-14: the backup file exists" || { echo "FAIL 13-14: the backup file exists"; fail=1; }
expect "13-14: the backup reports version 13" "13" "$(qf "$C3/.guild/guild.v13.db" "SELECT version FROM schema_version;")"
rm -rf "$ROOT/bk14"; mkdir -p "$ROOT/bk14/.guild"; cp "$C3/.guild/guild.v13.db" "$ROOT/bk14/.guild/guild.db"
expect "13-14: the backup is the old board (every row the same)" "$snap13" "$(snapshot13 "$ROOT/bk14" "$events13")"
expect "13-14: the backup still has the issues open" "$open13" "$(q "$ROOT/bk14" "SELECT COUNT(*) FROM issue WHERE status IN ('open','in-progress');")"
expect "13-14: the board is at version 14" "14" "$(q "$C3" "SELECT version FROM schema_version WHERE id = 1;")"
expect "13-14: foreign_key_check is empty" "" "$(q "$C3" "PRAGMA foreign_key_check;")"
expect "13-14: exactly the four issues on cancelled work were closed" "ISSUE-001=wontfix,ISSUE-002=open,ISSUE-003=wontfix,ISSUE-004=wontfix,ISSUE-005=wontfix,ISSUE-006=done,ISSUE-007=wontfix,ISSUE-008=open,ISSUE-009=open,ISSUE-010=done" "$(q "$C3" "SELECT group_concat(id||'='||status, ',') FROM (SELECT id, status FROM issue ORDER BY id);")"
expect "13-14: every other row is the same, closed issues changed in status and updated_at only" "$snap13" "$(snapshot13 "$C3" "$events13")"
expect "13-14: the open and in-progress count dropped by four" "$((open13 - 4))" "$(q "$C3" "SELECT COUNT(*) FROM issue WHERE status IN ('open','in-progress');")"
expect "13-14: no issue is open on cancelled work" "" "$(q "$C3" "SELECT id FROM issue WHERE status IN ('open','in-progress') AND (id IN (SELECT i.id FROM issue i JOIN plan p ON p.id=i.plan_id WHERE p.status='cancelled') OR id IN (SELECT i.id FROM issue i JOIN requirement r ON r.id=i.requirement_id WHERE r.status='cancelled') OR id IN (SELECT i.id FROM issue i JOIN project pr ON pr.id=i.project_id WHERE pr.status='cancelled'));")"
expect "13-14: eight events were added, a moved and a closed for each issue, all by the actor upgrade" "8|8|upgrade" "$(q "$C3" "SELECT COUNT(*)||'|'||SUM(subject_type='issue' AND verb IN ('moved','closed'))||'|'||group_concat(DISTINCT actor) FROM event WHERE id > $events13;")"
expect "13-14: the old events are all still there" "$count13" "$(q "$C3" "SELECT COUNT(*) FROM event WHERE id <= $events13;")"
for pair in "ISSUE-001|REQ-002 was cancelled: req two dropped|in-progress|REQ-002" "ISSUE-003|PROJ-004 was cancelled: draft dropped|open|PROJ-004" "ISSUE-004|PROJ-004 was cancelled: draft dropped|in-progress|PROJ-004" "ISSUE-005|REQ-005 is cancelled|open|REQ-005"; do
  id="${pair%%|*}"; rest="${pair#*|}"
  want_reason="${rest%%|*}"; rest="${rest#*|}"; want_from="${rest%%|*}"; want_by="${rest#*|}"
  expect "13-14: $id gets a moved then a closed event" "moved,closed" "$(q "$C3" "SELECT group_concat(verb, ',') FROM (SELECT verb FROM event WHERE id > $events13 AND subject_id='$id' ORDER BY id);")"
  expect "13-14: $id closed payload: reason, from, via cancel, by" "$want_reason|$want_from|cancel|$want_by" "$(q "$C3" "SELECT json_extract(payload,'\$.reason')||'|'||json_extract(payload,'\$.from')||'|'||json_extract(payload,'\$.via')||'|'||json_extract(payload,'\$.by') FROM event WHERE id > $events13 AND subject_id='$id' AND verb='closed';")"
done
expect "13-14: ISSUE-001 keeps its fix plan, and ISSUE-010 its fix reference" "PLAN-004|sha2" "$(q "$C3" "SELECT (SELECT fix_plan_id FROM issue WHERE id='ISSUE-001')||'|'||(SELECT fix_ref FROM issue WHERE id='ISSUE-010');")"
expect "13-14: no issue that was left alone has an event after the upgrade" "0" "$(q "$C3" "SELECT COUNT(*) FROM event WHERE id > $events13 AND subject_id IN ('ISSUE-002','ISSUE-006','ISSUE-007','ISSUE-008','ISSUE-009','ISSUE-010');")"
expect "13-14: no goal, project, requirement or plan moved" "0" "$(q "$C3" "SELECT COUNT(*) FROM event WHERE id > $events13 AND subject_type IN ('goal','project','requirement','plan');")"
expect "13-14: the upgrade is recorded in guild_state" "13|14|.guild/guild.v13.db|4" "$(q "$C3" "SELECT json_extract(value,'\$.from')||'|'||json_extract(value,'\$.to')||'|'||json_extract(value,'\$.backup')||'|'||json_extract(value,'\$.issues_closed') FROM guild_state WHERE key='upgrade-v14';")"
expect "13-14: one guild_state key was added and no request or marker is left" "$((state13 + 1))|0" "$(q "$C3" "SELECT COUNT(*) FROM guild_state;")|$(q "$C3" "SELECT COUNT(*) FROM guild_state WHERE key IN ('close-on-upgrade','actor-before-upgrade','cancel','close','reopen');")"
expect "13-14: the actor label is what it was" "orchestrator" "$(q "$C3" "SELECT value FROM guild_state WHERE key='actor';")"
expect "13-14: the backup is kept out of git" "1" "$(grep -cxF 'guild.v*' "$C3/.guild/.gitignore")"
expect "13-14: the work and fresh copies are gone" "" "$(find "$C3/.guild" \( -name '*work*' -o -name '*fresh*' -o -name '*.tmp*' \) -print)"
expect "13-14: the upgraded board has the same tables, views, triggers, indexes and checks as a fresh 14 board" "$(q "$F14" "$objects14")" "$(q "$C3" "$objects14")"
expect "13-14: v_brief still has 27 facts" "27|1|27" "$(q "$C3" "SELECT COUNT(*)||'|'||MIN(ord)||'|'||MAX(ord) FROM v_brief;")"
expect "13-14: the reasons can be read from the events, as the script says" "4" "$(q "$C3" "SELECT COUNT(*) FROM event WHERE verb = 'closed' AND actor = 'upgrade';")"
expect "13-14: the assertions of the board see nothing wrong in G5 and G9 after the upgrade" "" "$(q "$C3" "SELECT COALESCE(group_concat(breach||':'||row_id, ','), '') FROM ($(awk -v id=G5 '$0 ~ "^### " id " " {f=1; next} f && /^```sql$/ && !c {c=1; next} c && /^```$/ {exit} c {print}' "$PLUGIN/docs/expectations.md" | sed '$ s/;[[:space:]]*$//')) WHERE breach IN ('issue-open-on-cancelled-work');")"
# the closed issues are not open any more, and a new cancel still closes issues (the version 14 triggers are in)
q "$C3" "INSERT INTO issue (id,project_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-011','PROJ-002','user','after','u',$NOW,$NOW);
INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','PROJ-002','reason','late cancel'));
UPDATE project SET status='cancelled' WHERE id='PROJ-002';" > /dev/null
expect "13-14: a cancel on the upgraded board closes the issues of the cancelled work" "wontfix|PROJ-002 was cancelled: late cancel" "$(q "$C3" "SELECT status FROM issue WHERE id='ISSUE-011';")|$(q "$C3" "SELECT json_extract(payload,'\$.reason') FROM event WHERE subject_id='ISSUE-011' AND verb='closed';")"
expect "13-14: and so does the ISSUE-002 and ISSUE-008 it had left" "wontfix,wontfix" "$(q "$C3" "SELECT group_concat(status, ',') FROM (SELECT status FROM issue WHERE id IN ('ISSUE-002','ISSUE-008') ORDER BY id);")"

# running it again
C4="$ROOT/c-again"
make_board13 "$C4"; up14 "$C4" > /dev/null
fp14="$(fingerprint14 "$C4")"
board14_sum="$(sum "$C4/.guild/guild.db")"
backup14_sum="$(sum "$C4/.guild/guild.v13.db")"
out="$(up14 "$C4")"
expect "13-14: a second run exits 0" "exit=0" "$(code "$out")"
contains "13-14: a second run says already at version 14" "already at version 14" "$out"
expect "13-14: a second run leaves the backup alone" "$backup14_sum" "$(sum "$C4/.guild/guild.v13.db")"
expect "13-14: a second run changes nothing" "$fp14" "$(fingerprint14 "$C4")"
expect "13-14: a second run leaves the board file as it was" "$board14_sum" "$(sum "$C4/.guild/guild.db")"

# a board with nothing to close: no event, no issue moves
N4="$ROOT/c-nothing"
make_board12 "$N4"; up13 "$N4" > /dev/null
nev="$(q "$N4" "SELECT COUNT(*) FROM event;")"
nsnap="$(q "$N4" "SELECT group_concat(id||status, ',') FROM (SELECT id, status FROM issue ORDER BY id);")"
out="$(up14 "$N4")"
expect "13-14: a board with nothing to close exits 0" "exit=0" "$(code "$out")"
expect "13-14: and is at version 14" "14" "$(q "$N4" "SELECT version FROM schema_version;")"
expect "13-14: no event was written" "$nev" "$(q "$N4" "SELECT COUNT(*) FROM event;")"
expect "13-14: no issue moved" "$nsnap" "$(q "$N4" "SELECT group_concat(id||status, ',') FROM (SELECT id, status FROM issue ORDER BY id);")"
expect "13-14: the record says zero issues closed" "0" "$(q "$N4" "SELECT json_extract(value,'\$.issues_closed') FROM guild_state WHERE key='upgrade-v14';")"
expect "13-14: an empty version 13 board upgrades" "exit=0|14" "$(E4="$ROOT/c-empty"; mkdir -p "$E4/.guild"; printf 'version: 7\nbackend: local\n' > "$E4/.guild/config.yaml"; "$TURSO" -q "$E4/.guild/guild.db" < "$V13" > /dev/null 2>&1; code "$(up14 "$E4")")|$(q "$ROOT/c-empty" "SELECT version FROM schema_version;")"

# an interrupted upgrade: a backup and a half-made work copy are left behind
I4="$ROOT/c-interrupted"
make_board13 "$I4"
ie="$(q "$I4" "SELECT MAX(id) FROM event;")"
snap_i4="$(snapshot13 "$I4" "$ie")"
(cd "$I4" && qf ".guild/guild.db" "VACUUM INTO '.guild/guild.v13.db';" > /dev/null 2>&1)
(cd "$I4" && qf ".guild/guild.db" "VACUUM INTO '.guild/guild.v14-work.db';" > /dev/null 2>&1)
"$TURSO" -q -m list "$I4/.guild/guild.v14-work.db" < "$UPGRADE14_SQL" > /dev/null 2>&1   # a stale, half-made copy
(cd "$I4" && qf ".guild/guild.db" "VACUUM INTO '.guild/guild.v14-fresh.db';" > /dev/null 2>&1)
expect "13-14 interrupted: the live board is still at version 13" "13" "$(q "$I4" "SELECT version FROM schema_version;")"
i4_backup="$(sum "$I4/.guild/guild.v13.db")"
out="$(up14 "$I4")"
expect "13-14 interrupted: the next run completes" "exit=0" "$(code "$out")"
contains "13-14 interrupted: it keeps the existing backup" "Keeping the existing backup" "$out"
expect "13-14 interrupted: the existing backup was not overwritten" "$i4_backup" "$(sum "$I4/.guild/guild.v13.db")"
expect "13-14 interrupted: the board is at version 14 with the four issues closed" "14|4" "$(q "$I4" "SELECT version FROM schema_version;")|$(q "$I4" "SELECT COUNT(*) FROM event WHERE verb='closed' AND actor='upgrade';")"
expect "13-14 interrupted: every other row is the same, nothing doubled or lost" "$snap_i4" "$(snapshot13 "$I4" "$ie")"
expect "13-14 interrupted: no work copy is left" "" "$(find "$I4/.guild" \( -name '*work*' -o -name '*fresh*' -o -name '*.tmp*' \) -print)"

# a run that is killed (SIGKILL) after the SQL ran on the copy and before the swap
K4="$ROOT/c-killed"
make_board13 "$K4"
cat > "$ROOT/kill14.sh" <<WRAP
#!/bin/bash
for a in "\$@"; do last="\$a"; done
if [ "\$last" = ".guild/guild.v14-fresh.db" ]; then pkill -9 -f "upgrade-13-to-14.sh"; sleep 5; fi
exec "$TURSO" "\$@"
WRAP
chmod +x "$ROOT/kill14.sh"
before="$(sum "$K4/.guild/guild.db")"
out="$(cd "$K4" && TURSO="$ROOT/kill14.sh" bash "$UPGRADE14" 2>&1; echo "exit=$?")"
expect "13-14 killed: the run did not finish" "137" "${out##*exit=}"
expect "13-14 killed: the live board is still at version 13" "13" "$(q "$K4" "SELECT version FROM schema_version;")"
expect "13-14 killed: the live board file is unchanged" "$before" "$(sum "$K4/.guild/guild.db")"
[ -f "$K4/.guild/guild.v14-work.db" ] && echo "PASS 13-14 killed: a work copy was left behind" || { echo "FAIL 13-14 killed: a work copy was left behind"; fail=1; }
out="$(up14 "$K4")"
expect "13-14 killed: the next run completes" "exit=0" "$(code "$out")"
expect "13-14 killed: the board is at version 14" "14" "$(q "$K4" "SELECT version FROM schema_version;")"
expect "13-14 killed: nothing is left over" "" "$(find "$K4/.guild" \( -name '*work*' -o -name '*fresh*' -o -name '*.tmp*' \) -print)"

# refusals: the board is not touched and no backup is made
refuse14() { # NAME DIR WANTED_EXIT [NEEDLE]
  local dir="$2" before out
  before="$(sum "$dir/.guild/guild.db")"
  out="$(up14 "$dir")"
  expect "$1: exit code" "exit=$3" "$(code "$out")"
  [ -z "${4:-}" ] || contains "$1: message" "$4" "$out"
  expect "$1: the board file is unchanged" "$before" "$(sum "$dir/.guild/guild.db")"
}
R12="$ROOT/c-v12"; make_board12 "$R12"
refuse14 "13-14 a version 12 board" "$R12" 3 "upgrade-12-to-13.sh"
[ ! -e "$R12/.guild/guild.v13.db" ] && echo "PASS 13-14 a version 12 board: no backup was made" || { echo "FAIL 13-14 a version 12 board: no backup was made"; fail=1; }
R11="$ROOT/c-v11"; make_board "$R11"
refuse14 "13-14 a version 11 board" "$R11" 3 "upgrade-11-to-12.sh"
[ ! -e "$R11/.guild/guild.v13.db" ] && echo "PASS 13-14 a version 11 board: no backup was made" || { echo "FAIL 13-14 a version 11 board: no backup was made"; fail=1; }
R10="$ROOT/c-v10"; make_board13 "$R10"
q "$R10" "UPDATE schema_version SET version = 10 WHERE id = 1;" > /dev/null
refuse14 "13-14 a version 10 board" "$R10" 3 "older than 11"
R15="$ROOT/c-v15"; make_board13 "$R15"
q "$R15" "UPDATE schema_version SET version = 15 WHERE id = 1;" > /dev/null
refuse14 "13-14 a version 15 board" "$R15" 3 "only takes version 13 to version 14"
RK="$ROOT/c-kumiai"; make_board13 "$RK"
printf 'version: 7\nbackend: kumiai\nkumiai:\n  url: https://example.invalid\n  workspace: ws-1\n' > "$RK/.guild/config.yaml"
refuse14 "13-14 a kumiai config" "$RK" 2 "local boards only"
[ ! -e "$RK/.guild/guild.v13.db" ] && echo "PASS 13-14 a kumiai config: no backup was made" || { echo "FAIL 13-14 a kumiai config: no backup was made"; fail=1; }
RC="$ROOT/c-cloud"; make_board13 "$RC"
printf 'version: 7\ndb:\n  mode: cloud\n  url: libsql://example.invalid\n' > "$RC/.guild/config.yaml"
refuse14 "13-14 a cloud config" "$RC" 2 "mode: cloud"
RN="$ROOT/c-noconfig"; make_board13 "$RN"; rm "$RN/.guild/config.yaml"
refuse14 "13-14 no config" "$RN" 2 "No guild here"
RB="$ROOT/c-wrongbackup"; make_board13 "$RB"
cp "$F14/.guild/guild.db" "$RB/.guild/guild.v13.db"   # a backup that reports version 14
rb="$(sum "$RB/.guild/guild.v13.db")"
refuse14 "13-14 a backup that reports version 14" "$RB" 5 "never overwritten"
expect "13-14 a backup that reports version 14: the backup is not replaced" "$rb" "$(sum "$RB/.guild/guild.v13.db")"
expect "13-14 a backup that reports version 14: the board is still version 13" "13" "$(q "$RB" "SELECT version FROM schema_version;")"
RU="$ROOT/c-unreadable"; make_board13 "$RU"
printf 'not a database' > "$RU/.guild/guild.v13.db"
refuse14 "13-14 a backup that cannot be read" "$RU" 5 "Move it away"
expect "13-14 a backup that cannot be read: the backup is not replaced" "not a database" "$(cat "$RU/.guild/guild.v13.db")"
RG="$ROOT/c-ignore"; make_board13 "$RG"
printf 'dashboard.html' > "$RG/.guild/.gitignore"
out="$(up14 "$RG")"
expect "13-14 a .gitignore without a final newline: exit 0 and its own line" "exit=0|dashboard.html|guild.v*" "$(code "$out")|$(paste -sd'|' "$RG/.guild/.gitignore")"

# the board changes between the copy and the swap: exit 4, nothing changed
X4="$ROOT/c-changed"
make_board13 "$X4"
cat > "$ROOT/wrap14.sh" <<WRAP
#!/bin/bash
for a in "\$@"; do last="\$a"; done
if [ "\$last" = ".guild/guild.v14-work.db" ] && [ ! -e "$ROOT/wrap14.done" ]; then
  : > "$ROOT/wrap14.done"
  printf '%s\n' "INSERT INTO guild_state (key, value) VALUES ('late-write', 'x');" | "$TURSO" -q -m list .guild/guild.db > /dev/null 2>&1
fi
exec "$TURSO" "\$@"
WRAP
chmod +x "$ROOT/wrap14.sh"
out="$(cd "$X4" && TURSO="$ROOT/wrap14.sh" bash "$UPGRADE14" 2>&1; echo "exit=$?")"
expect "13-14 a board changed before the swap: exit code" "exit=4" "$(code "$out")"
expect "13-14 a board changed before the swap: still version 13" "13" "$(q "$X4" "SELECT version FROM schema_version;")"
expect "13-14 a board changed before the swap: it upgrades on the next run and keeps the late write" "exit=0|x" "$(code "$(up14 "$X4")")|$(q "$X4" "SELECT value FROM guild_state WHERE key='late-write';")"

# the verification really guards the board: a copy of the plugin whose schema.sql fails, and one whose
# upgrade closes an issue it must not touch. Both exit 1 and the live board stays at 13.
BP="$ROOT/plugin-broken"
mkdir -p "$BP"
cp -r "$PLUGIN/skills" "$BP/skills"; cp "$PLUGIN/schema.sql" "$BP/schema.sql"
printf '\nSELECT * FROM a_table_that_does_not_exist;\n' >> "$BP/schema.sql"
V1="$ROOT/c-broken-schema"; make_board13 "$V1"
v1="$(sum "$V1/.guild/guild.db")"
out="$(cd "$V1" && bash "$BP/skills/check-in/scripts/upgrade-13-to-14.sh" 2>&1; echo "exit=$?")"
expect "13-14 a schema.sql that fails on the copy: exit 1" "exit=1" "$(code "$out")"
contains "13-14 a schema.sql that fails on the copy: message" "board was not changed" "$out"
expect "13-14 a schema.sql that fails on the copy: the live board is untouched" "$v1" "$(sum "$V1/.guild/guild.db")"
expect "13-14 a schema.sql that fails on the copy: it is still at version 13" "13" "$(q "$V1" "SELECT version FROM schema_version;")"
expect "13-14 a schema.sql that fails on the copy: no work copy is left" "" "$(find "$V1/.guild" \( -name '*work*' -o -name '*fresh*' -o -name '*.tmp*' \) -print)"
BQ="$ROOT/plugin-greedy"
mkdir -p "$BQ"
cp -r "$PLUGIN/skills" "$BQ/skills"; cp "$PLUGIN/schema.sql" "$BQ/schema.sql"
python3 -I - "$BQ/skills/check-in/scripts/upgrade-13-to-14.sql" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
old = "   AND id IN (SELECT issue_id FROM v_issue_cancelled_row);"
assert s.count(old) == 1
open(p, "w").write(s.replace(old, "   AND (id IN (SELECT issue_id FROM v_issue_cancelled_row) OR id = 'ISSUE-008');"))
PY
V2="$ROOT/c-greedy"; make_board13 "$V2"
v2="$(sum "$V2/.guild/guild.db")"
out="$(cd "$V2" && bash "$BQ/skills/check-in/scripts/upgrade-13-to-14.sh" 2>&1; echo "exit=$?")"
expect "13-14 an upgrade that closes one issue too many: exit 1" "exit=1" "$(code "$out")"
contains "13-14 an upgrade that closes one issue too many: it names the check" "Check failed on the copy" "$out"
expect "13-14 an upgrade that closes one issue too many: the live board is untouched" "$v2" "$(sum "$V2/.guild/guild.db")"
expect "13-14 an upgrade that closes one issue too many: ISSUE-008 is still open on the live board" "open" "$(q "$V2" "SELECT status FROM issue WHERE id='ISSUE-008';")"

# the chains: every route ends at version 14 with the objects of a fresh board
H12="$ROOT/c-chain12"
make_board12 "$H12"
up13 "$H12" > /dev/null
expect "chain 12-14: after 12 to 13 the board is at 13 (the frozen schema)" "13" "$(q "$H12" "SELECT version FROM schema_version;")"
out="$(up14 "$H12")"
expect "chain 12-14: 13 to 14 exits 0" "exit=0" "$(code "$out")"
expect "chain 12-14: the board is at version 14" "14" "$(q "$H12" "SELECT version FROM schema_version;")"
expect "chain 12-14: the board is a fresh 14 board" "$(q "$F14" "$objects14")" "$(q "$H12" "$objects14")"
expect "chain 12-14: foreign_key_check is empty" "" "$(q "$H12" "PRAGMA foreign_key_check;")"
expect "chain 12-14: the backups of both steps exist" "yes" "$([ -f "$H12/.guild/guild.v12.db" ] && [ -f "$H12/.guild/guild.v13.db" ] && echo yes || echo no)"
H11="$ROOT/c-chain11"
make_board "$H11"
up "$H11" > /dev/null; up13 "$H11" > /dev/null
out="$(up14 "$H11")"
expect "chain 11-14: 13 to 14 exits 0" "exit=0" "$(code "$out")"
expect "chain 11-14: the board is at version 14" "14" "$(q "$H11" "SELECT version FROM schema_version;")"
expect "chain 11-14: the board is a fresh 14 board" "$(q "$F14" "$objects14")" "$(q "$H11" "$objects14")"
expect "chain 11-14: all three backups exist" "yes" "$([ -f "$H11/.guild/guild.v11.db" ] && [ -f "$H11/.guild/guild.v12.db" ] && [ -f "$H11/.guild/guild.v13.db" ] && echo yes || echo no)"
expect "chain 11-14: foreign_key_check is empty" "" "$(q "$H11" "PRAGMA foreign_key_check;")"
expect "chain 11-14: no issue was open on cancelled work, so none was closed" "0" "$(q "$H11" "SELECT COUNT(*) FROM event WHERE verb='closed';")"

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
