#!/bin/bash
# Upgrade a LOCAL guild board from schema version 13 to version 14.
#
#   bash "${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/upgrade-13-to-14.sh"
#
# Run it from the project root. It works only on `.guild/guild.db` in the current
# directory and takes no argument, so it cannot touch a board it was not asked to.
#
# What it does, in order:
#   1. checks the board is local and at version 13 (14 means nothing to do)
#   2. checks no other process holds the board
#   3. backs the board up to `.guild/guild.v13.db` (never overwrites an existing backup) and
#      adds `guild.v*` to `.guild/.gitignore`
#   4. copies the board to `.guild/guild.v14-work.db`, applies schema.sql to the copy (the
#      version 14 views and triggers) and runs upgrade-13-to-14.sql on it, which closes the issues
#      that are open or in progress on cancelled work, as the board does from now on when work is
#      cancelled, and sets the version to 14
#   5. verifies the copy: every row of every table is still there except the events and the
#      record the upgrade adds, the only issues that changed are the ones it had to close (their
#      status and updated_at), each has one `moved` and one `closed` event by the actor
#      `upgrade`, no goal, project, requirement or plan moved, and the copy has the same tables,
#      views, triggers and indexes as a fresh version 14 board
#   6. only then replaces `.guild/guild.db` with the copy
#
# The live board is never edited in place. tursodb does not stop a script at a failing
# statement and a COMMIT still commits, so a transaction would be no safety net. A run that
# stops part way leaves the live board at version 13 (run again) or at version 14 (the run
# says "already at version 14"). A work file left by a run that was killed is removed by the
# next run.
#
# Exit codes: 0 done or already at 14 · 1 the copy failed verification (board untouched) ·
# 2 no local guild board here (a Kumiai or cloud config also gives 2) · 3 the board is not at
# version 13 · 4 the board is in use or was changed while the upgrade ran ·
# 5 the backup cannot be made or kept · 6 tursodb is missing.
#
# Nothing from the board is put into a shell command or a SQL string: the only values read
# are the version, counts, hex digests and issue keys, and each is checked to be digits, hex or
# an `ISSUE-` key with digits.
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
PLUGIN="$(cd "$HERE/../../.." && pwd)"
SCHEMA="$PLUGIN/schema.sql"
UPGRADE_SQL="$HERE/upgrade-13-to-14.sql"

CONFIG=".guild/config.yaml"
DB=".guild/guild.db"
BACKUP=".guild/guild.v13.db"
BACKUP_TMP=".guild/guild.v13.db.tmp"
WORK=".guild/guild.v14-work.db"
FRESH=".guild/guild.v14-fresh.db"

if [ -n "${TURSO:-}" ]; then :; elif command -v tursodb > /dev/null 2>&1; then TURSO="$(command -v tursodb)"; else TURSO="$HOME/.turso/tursodb"; fi
[ -x "$TURSO" ] || { echo "tursodb was not found. Install it, or put it on PATH (export PATH=\"\$HOME/.turso:\$PATH\")." >&2; exit 6; }

swapped=0
cleanup() {
  rm -f "$BACKUP_TMP" "$BACKUP_TMP-wal" "$BACKUP_TMP-shm"
  rm -f "$FRESH" "$FRESH-wal" "$FRESH-shm"
  if [ "$swapped" = 0 ]; then rm -f "$WORK" "$WORK-wal" "$WORK-shm"; fi
}
trap cleanup EXIT

die() { code="$1"; shift; printf '%s\n' "$*" >&2; exit "$code"; }

# sql DB STATEMENTS: print the output. Returns 1 when tursodb failed or printed an error,
# because tursodb reports SQL errors on stdout and often exits 0.
sql() {
  local out rc
  out="$(printf '%s\n' "$2" | "$TURSO" -q -m list "$1" 2>&1)"; rc=$?
  printf '%s' "$out"
  [ "$rc" -eq 0 ] || return 1
  case "$out" in *"×"*|*rror*|*"locked by another"*) return 1 ;; esac
  return 0
}
sql_ro() { # the same, opening the file read-only
  local out rc
  out="$(printf '%s\n' "$2" | "$TURSO" -q -m list --readonly "$1" 2>&1)"; rc=$?
  printf '%s' "$out"
  [ "$rc" -eq 0 ] || return 1
  case "$out" in *"×"*|*rror*|*"locked by another"*) return 1 ;; esac
  return 0
}
in_use() { case "$1" in *"Locking error"*|*"locked by another"*|*"database is locked"*) return 0 ;; esac; return 1; }
digits() { case "$1" in ''|*[!0-9]*) return 1 ;; esac; return 0; }

busy_message() {
  die 4 "The board is open in another process. Close it and run this again. Nothing was changed."
}


# ---- 1. is there a local board at version 13? -----------------------------------------
[ -f "$CONFIG" ] || die 2 "No guild here: $CONFIG is missing. Run this from the project root."
backend="$(sed -n 's/^backend:[[:space:]]*\([A-Za-z0-9_-]*\).*/\1/p' "$CONFIG" | head -n 1)"
if [ -z "$backend" ]; then
  if grep -q '^kumiai:' "$CONFIG"; then backend="kumiai"; else backend="local"; fi
fi
if [ "$backend" != "local" ]; then
  die 2 "This upgrade is for local boards only. A Kumiai board needs no upgrade; the Kumiai server keeps its own schema."
fi
if grep -Eq '^[[:space:]]*mode[[:space:]]*:[[:space:]]*["'\'']?cloud' "$CONFIG"; then
  die 2 "This upgrade is for local boards only. This config says mode: cloud, and a cloud board is not upgraded here. Nothing was changed."
fi
[ -f "$DB" ] || die 2 "No guild board: $DB is missing."
[ -f "$SCHEMA" ] || die 2 "The plugin files are incomplete: $SCHEMA is missing."
[ -f "$UPGRADE_SQL" ] || die 2 "The plugin files are incomplete: $UPGRADE_SQL is missing."

ver="$(sql "$DB" "SELECT version FROM schema_version WHERE id = 1;")"; rc=$?
if [ "$rc" -ne 0 ]; then
  if in_use "$ver"; then busy_message; fi
  die 3 "The board has no readable schema version, so it is older than version 11. Version 11 was a fresh start and nothing converts an older board: see docs/migration-v11.md. Nothing was changed."
fi
digits "$ver" || die 3 "The board reports an unreadable schema version. Nothing was changed."
if [ "$ver" = "14" ]; then
  echo "The board is already at version 14. Nothing to do."
  exit 0
fi
if [ "$ver" != "13" ]; then
  if [ "$ver" = "12" ]; then
    die 3 "The board is at version 12. Upgrade it to 13 first with skills/check-in/scripts/upgrade-12-to-13.sh (see docs/migration-v11-3.md), then run this again. Nothing was changed."
  fi
  if [ "$ver" = "11" ]; then
    die 3 "The board is at version 11. Upgrade it to 12 by hand first with skills/check-in/scripts/upgrade-11-to-12.sh (see docs/migration-v11-2.md), then upgrade-12-to-13.sh, then run this again. Nothing was changed."
  fi
  if [ "$ver" -lt 11 ]; then
    die 3 "The board is at version $ver, older than 11. Version 11 was a fresh start and nothing converts an older board: see docs/migration-v11.md. Nothing was changed."
  fi
  die 3 "The board is at version $ver. This upgrade only takes version 13 to version 14. Nothing was changed."
fi

# ---- 2. is anyone else using the board? -----------------------------------------------
# tursodb locks the file while a process has it open. A busy board fails the checkpoint.
cp_out="$(sql "$DB" "PRAGMA wal_checkpoint(TRUNCATE);")"; rc=$?
if [ "$rc" -ne 0 ]; then
  if in_use "$cp_out"; then busy_message; fi
  die 4 "The board could not be checkpointed ($cp_out). Nothing was changed."
fi
if [ -s "$DB-wal" ]; then
  die 4 "The board still has unsaved changes in $DB-wal, so another process may be using it. Close it and run this again. Nothing was changed."
fi
# What the live board looks like now: its file and its log. Compared again just before the swap.
live_state() { printf '%s|%s' "$(cksum < "$DB")" "$(wc -c < "$DB-wal" 2> /dev/null || echo 0)"; }
live_before="$(live_state)"

# ---- 3. the backup --------------------------------------------------------------------
if [ -e "$BACKUP" ]; then
  bver="$(sql_ro "$BACKUP" "SELECT version FROM schema_version WHERE id = 1;")" \
    || die 5 "The existing backup $BACKUP cannot be read. Move it away and run this again. Nothing was changed."
  [ "$bver" = "13" ] \
    || die 5 "The existing backup $BACKUP is not a version 13 board (it reports '$bver'). It is never overwritten. Move it away and run this again. Nothing was changed."
  backup_kept=1
  echo "Keeping the existing backup $BACKUP. It is not replaced, and it is older than this run: it may lack the work done since it was made."
else
  backup_kept=0
  rm -f "$BACKUP_TMP" "$BACKUP_TMP-wal" "$BACKUP_TMP-shm"
  out="$(sql "$DB" "VACUUM INTO '$BACKUP_TMP';")" \
    || { rm -f "$BACKUP_TMP" "$BACKUP_TMP-wal" "$BACKUP_TMP-shm"; die 5 "The backup could not be written ($out). Nothing was changed."; }
  bver="$(sql_ro "$BACKUP_TMP" "SELECT version FROM schema_version WHERE id = 1;")" || bver=""
  [ "$bver" = "13" ] || die 5 "The backup did not open at version 13. Nothing was changed."
  rm -f "$BACKUP_TMP-wal" "$BACKUP_TMP-shm"
  mv "$BACKUP_TMP" "$BACKUP" || die 5 "The backup could not be moved into place. Nothing was changed."
  echo "Backed up the board to $BACKUP"
fi

# The backup and the work copy are board files: keep them out of git like guild.db.
if [ ! -f .guild/.gitignore ]; then
  printf 'guild.v*\n' > .guild/.gitignore
  echo "Changed .guild/.gitignore: added guild.v* so the backup stays out of git. Commit that file."
elif ! grep -qxF 'guild.v*' .guild/.gitignore; then
  # A file with no final newline would get the line glued to its last one.
  if [ -s .guild/.gitignore ] && [ -n "$(tail -c 1 .guild/.gitignore)" ]; then printf '\n' >> .guild/.gitignore; fi
  printf 'guild.v*\n' >> .guild/.gitignore
  echo "Changed .guild/.gitignore: added guild.v* so the backup stays out of git. Commit that file."
fi

# ---- 4. the work copy -----------------------------------------------------------------
rm -f "$WORK" "$WORK-wal" "$WORK-shm"
out="$(sql "$DB" "VACUUM INTO '$WORK';")" \
  || die 1 "The work copy could not be made ($out). The board was not changed."

# What is measured before the upgrade, on the copy. Every value is a count, a hex digest or an
# `ISSUE-` key, never free text.
#
# The issues the upgrade must close: open or in progress, with a cancelled project, requirement
# or plan of their own (never through `fix_plan_id`). This is written out here, apart from the
# view the upgrade SQL uses, so the check does not agree with itself by construction.
cancelled_issue_sql="SELECT id FROM issue i WHERE i.status IN ('open', 'in-progress')
  AND (EXISTS (SELECT 1 FROM project p WHERE p.id = i.project_id AND p.status = 'cancelled')
    OR EXISTS (SELECT 1 FROM requirement r WHERE r.id = i.requirement_id AND r.status = 'cancelled')
    OR EXISTS (SELECT 1 FROM plan pl WHERE pl.id = i.plan_id AND pl.status = 'cancelled'))
  ORDER BY id;"
expected_ids="$(sql "$WORK" "$cancelled_issue_sql" | tr '\n' ' ')" \
  || die 1 "The issues on cancelled work cannot be read from the copy. The board was not changed."
expected_n=0
in_list=""
for id in $expected_ids; do
  case "$id" in
    ISSUE-*[!0-9]*|ISSUE-) die 1 "An issue key on cancelled work has an unexpected form. The board was not changed." ;;
    ISSUE-[0-9]*) ;;
    *) die 1 "An issue key on cancelled work has an unexpected form. The board was not changed." ;;
  esac
  expected_n=$((expected_n + 1))
  if [ -z "$in_list" ]; then in_list="'$id'"; else in_list="$in_list,'$id'"; fi
done
[ -n "$in_list" ] || in_list="''"

# a row count for every table, the issue count by status, and the newest event id
counts_sql="SELECT (SELECT COUNT(*) FROM goal) || '|' || (SELECT COUNT(*) FROM project) || '|' ||
  (SELECT COUNT(*) FROM requirement) || '|' || (SELECT COUNT(*) FROM plan) || '|' ||
  (SELECT COUNT(*) FROM plan_capability) || '|' || (SELECT COUNT(*) FROM plan_dependency) || '|' ||
  (SELECT COUNT(*) FROM project_dependency) || '|' || (SELECT COUNT(*) FROM plan_log) || '|' ||
  (SELECT COUNT(*) FROM doc) || '|' || (SELECT COUNT(*) FROM doc_tag) || '|' ||
  (SELECT COUNT(*) FROM doc_edge) || '|' || (SELECT COUNT(*) FROM doc_revision) || '|' ||
  (SELECT COUNT(*) FROM issue);"
status_sql="SELECT (SELECT COUNT(*) FROM issue WHERE status = 'open') || '|' ||
  (SELECT COUNT(*) FROM issue WHERE status = 'in-progress') || '|' ||
  (SELECT COUNT(*) FROM issue WHERE status = 'done') || '|' ||
  (SELECT COUNT(*) FROM issue WHERE status = 'wontfix');"
event_sql="SELECT (SELECT COUNT(*) FROM event) || '|' || COALESCE((SELECT MAX(id) FROM event), 0) || '|' ||
  (SELECT COUNT(*) FROM guild_state);"
# The content of every table the upgrade must not change, as hex (a value that holds the word
# 'error' must not look like a failure to sql()). It is compared before and after, so a changed
# value shows even when the counts do not.
digest_sql="SELECT hex(
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('i',id,'t',title,'b',body,'s',success_criteria,'st',status,'p',priority,'c',created_at,'u',updated_at,'a',auto_close) AS x FROM goal ORDER BY id)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('i',id,'g',goal_id,'t',title,'b',body,'st',status,'p',priority,'ab',approved_by,'aa',approved_at,'sh',shape,'rb',reviewed_by,'ra',reviewed_at,'rr',review_rounds,'d',documented_at,'c',created_at,'u',updated_at) AS x FROM project ORDER BY id)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('i',id,'p',project_id,'t',title,'b',body,'st',status,'pr',priority,'c',created_at,'u',updated_at) AS x FROM requirement ORDER BY id)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('i',id,'r',requirement_id,'k',kind,'t',title,'b',body,'f',files,'st',status,'pr',priority,'cb',claimed_by,'sa',started_at,'fa',finished_at,'c',created_at,'u',updated_at) AS x FROM plan ORDER BY id)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('p',plan_id,'c',capability) AS x FROM plan_capability ORDER BY plan_id, capability)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('p',plan_id,'d',depends_on) AS x FROM plan_dependency ORDER BY plan_id, depends_on)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('p',project_id,'d',depends_on) AS x FROM project_dependency ORDER BY project_id, depends_on)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('i',id,'p',plan_id,'ts',ts,'a',agent,'e',entry) AS x FROM plan_log ORDER BY id)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('s',slug,'p',project_id,'t',title,'b',body,'k',kind,'st',status,'a',author,'c',created_at,'u',updated_at) AS x FROM doc ORDER BY slug)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('s',slug,'t',tag) AS x FROM doc_tag ORDER BY slug, tag)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('f',from_slug,'r',rel,'t',to_slug,'n',note,'b',created_by,'c',created_at) AS x FROM doc_edge ORDER BY from_slug, rel, to_slug)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('i',id,'s',slug,'t',title,'b',body,'st',status,'r',replaced_at) AS x FROM doc_revision ORDER BY id)));"
# the issues that stay as they are (every column), and the closed ones without status and
# updated_at, which are the only two things the upgrade may change on them
issue_sql="SELECT hex(
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('i',id,'p',project_id,'r',requirement_id,'pl',plan_id,'so',source,'sv',severity,'st',status,'t',title,'b',body,'f',file,'l',line,'by',found_by,'fp',fix_plan_id,'fr',fix_ref,'c',created_at,'u',updated_at) AS x FROM issue WHERE id NOT IN ($in_list) ORDER BY id)) || '#' ||
  (SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('i',id,'p',project_id,'r',requirement_id,'pl',plan_id,'so',source,'sv',severity,'t',title,'b',body,'f',file,'l',line,'by',found_by,'fp',fix_plan_id,'fr',fix_ref,'c',created_at) AS x FROM issue WHERE id IN ($in_list) ORDER BY id)));"
# the events that exist now, as hex, and the label of the actor
old_events_sql="SELECT hex((SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('i',id,'ts',ts,'a',actor,'v',verb,'t',subject_type,'s',subject_id,'p',payload) AS x FROM event WHERE id <= MAXID ORDER BY id)));"
actor_sql="SELECT COALESCE((SELECT hex(value) FROM guild_state WHERE key = 'actor'), 'none');"
other_state_sql="SELECT hex((SELECT COALESCE(group_concat(x, '~'), '') FROM (SELECT json_object('k',key,'v',value) AS x FROM guild_state WHERE key NOT IN ('actor', 'upgrade-v14', 'close-on-upgrade', 'actor-before-upgrade') ORDER BY key)));"

before_counts="$(sql "$WORK" "$counts_sql")" || die 1 "The work copy cannot be read ($before_counts). The board was not changed."
before_status="$(sql "$WORK" "$status_sql")" || die 1 "The work copy cannot be read ($before_status). The board was not changed."
before_event="$(sql "$WORK" "$event_sql")" || die 1 "The work copy cannot be read ($before_event). The board was not changed."
events_before="${before_event%%|*}"; rest="${before_event#*|}"; max_event="${rest%%|*}"; state_before="${rest#*|}"
digits "$events_before" && digits "$max_event" && digits "$state_before" || die 1 "The event counts are unreadable on the copy. The board was not changed."
digest_of() { # DB SQL: a checksum of what the SQL prints, or stop
  local d
  d="$(sql "$1" "$2")" || die 1 "A check could not run on the copy ($d). The board was not changed."
  printf '%s' "$d" | cksum
}
digest_before="$(digest_of "$WORK" "$digest_sql")"
issue_before="$(digest_of "$WORK" "$issue_sql")"
old_events_q="${old_events_sql/MAXID/$max_event}"
events_digest_before="$(digest_of "$WORK" "$old_events_q")"
actor_before="$(digest_of "$WORK" "$actor_sql")"
state_digest_before="$(digest_of "$WORK" "$other_state_sql")"

# schema.sql first: it recreates the version 14 views and triggers and leaves the version at 13.
# The upgrade SQL then closes the issues, with those triggers in place, and sets the version.
out="$("$TURSO" -q -m list "$WORK" < "$SCHEMA" 2>&1)"; rc=$?
if [ "$rc" -ne 0 ]; then die 1 "schema.sql failed on the copy ($out). The board was not changed."; fi
case "$out" in *"×"*|*rror*) die 1 "schema.sql failed on the copy ($out). The board was not changed." ;; esac

out="$("$TURSO" -q -m list "$WORK" < "$UPGRADE_SQL" 2>&1)"; rc=$?
if [ "$rc" -ne 0 ]; then die 1 "The upgrade SQL failed on the copy ($out). The board was not changed."; fi
case "$out" in *"×"*|*rror*) die 1 "The upgrade SQL failed on the copy ($out). The board was not changed." ;; esac

# ---- 5. verify the copy ---------------------------------------------------------------
# chk NAME EXPECTED SQL: run SQL on the copy and compare. A query that fails is a failure
# too, so an empty expected result can never pass by accident.
chk() {
  local got
  got="$(sql "$WORK" "$3")" || die 1 "A check could not run on the copy: $1 ($got). The board was not changed."
  [ "$got" = "$2" ] || die 1 "Check failed on the copy: $1 (wanted '$2', got '$got'). The board was not changed."
}
val() { # SQL: the one value it returns, or stop
  local got
  got="$(sql "$WORK" "$1")" || die 1 "A check could not run on the copy ($got). The board was not changed."
  printf '%s' "$got"
}

chk "version is 14" "14" "SELECT version FROM schema_version WHERE id = 1;"
chk "foreign keys hold" "" "PRAGMA foreign_key_check;"
chk "the upgrade record exists" "1" "SELECT COUNT(*) FROM guild_state WHERE key = 'upgrade-v14';"
chk "the record counts the issues it closed" "$expected_n" "SELECT json_extract(value, '\$.issues_closed') FROM guild_state WHERE key = 'upgrade-v14';"
chk "no marker is left behind" "0" "SELECT COUNT(*) FROM guild_state WHERE key IN ('close-on-upgrade', 'actor-before-upgrade', 'cancel', 'close', 'reopen');"
[ "$(digest_of "$WORK" "$actor_sql")" = "$actor_before" ] || die 1 "Check failed on the copy: the actor label was not restored. The board was not changed."
[ "$(digest_of "$WORK" "$other_state_sql")" = "$state_digest_before" ] || die 1 "Check failed on the copy: a guild_state value changed. The board was not changed."
after_counts="$(val "$counts_sql")"
[ "$after_counts" = "$before_counts" ] || die 1 "Check failed on the copy: a row was lost or added (wanted '$before_counts', got '$after_counts'). The board was not changed."
[ "$(digest_of "$WORK" "$digest_sql")" = "$digest_before" ] || die 1 "Check failed on the copy: a value changed in a table the upgrade must not touch. The board was not changed."
[ "$(digest_of "$WORK" "$issue_sql")" = "$issue_before" ] || die 1 "Check failed on the copy: an issue changed that the upgrade should not touch, or a closed issue changed more than its status. The board was not changed."
# the issues: exactly the expected ones moved, and only from open or in progress to wontfix
read -r ob oi od ow <<EOF
$(printf '%s' "$before_status" | tr '|' ' ')
EOF
after_status="$(val "$status_sql")"
want_status="$(( ob + oi - expected_n ))"
open_now="$(val "SELECT (SELECT COUNT(*) FROM issue WHERE status IN ('open', 'in-progress'))")"
[ "$open_now" = "$want_status" ] || die 1 "Check failed on the copy: the number of open issues is not what it should be (wanted $want_status, got '$open_now'). The board was not changed."
chk "every expected issue is wontfix" "$expected_n" "SELECT COUNT(*) FROM issue WHERE status = 'wontfix' AND id IN ($in_list);"
chk "done issues are the same" "$od" "SELECT COUNT(*) FROM issue WHERE status = 'done';"
chk "no issue on cancelled work is still open" "0" "SELECT COUNT(*) FROM v_issue_cancelled_row w JOIN issue i ON i.id = w.issue_id WHERE i.status IN ('open', 'in-progress');"
# the events: the old ones are as they were, and each closed issue has exactly one moved and one
# closed event, by the actor `upgrade`
[ "$(digest_of "$WORK" "$old_events_q")" = "$events_digest_before" ] || die 1 "Check failed on the copy: an old event changed. The board was not changed."
want_events=$(( events_before + 2 * expected_n ))
chk "two events per closed issue and no other event" "$want_events" "SELECT COUNT(*) FROM event;"
chk "the new events are one moved and one closed per issue" "$expected_n|$expected_n" "SELECT (SELECT COUNT(*) FROM event WHERE id > $max_event AND verb = 'moved' AND subject_type = 'issue' AND json_extract(payload, '\$.to') = 'wontfix') || '|' || (SELECT COUNT(*) FROM event WHERE id > $max_event AND verb = 'closed' AND subject_type = 'issue' AND json_extract(payload, '\$.via') = 'cancel');"
chk "the actor of the new events says the upgrade did it" "0" "SELECT COUNT(*) FROM event WHERE id > $max_event AND actor <> 'upgrade';"
chk "the guild_state rows are the old ones and the record" "$((state_before + 1))" "SELECT COUNT(*) FROM guild_state;"
# The copy is the board schema.sql describes: the same tables, views, triggers and indexes.
rm -f "$FRESH" "$FRESH-wal" "$FRESH-shm"
out="$("$TURSO" -q -m list "$FRESH" < "$SCHEMA" 2>&1)"; rc=$?
if [ "$rc" -ne 0 ]; then die 1 "schema.sql failed on a fresh board ($out). The board was not changed."; fi
objects_sql="SELECT type || ':' || name || ':' || COALESCE(sql, '') FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' ORDER BY type, name;"
fresh_objects="$(sql "$FRESH" "$objects_sql" | cksum)"
work_objects="$(sql "$WORK" "$objects_sql" | cksum)"
[ "$fresh_objects" = "$work_objects" ] || die 1 "Check failed on the copy: its tables, views or triggers are not those of a fresh version 14 board. The board was not changed."
brief_rows="$(val "SELECT COUNT(*) FROM v_brief;")"
digits "$brief_rows" || die 1 "v_brief does not run on the copy. The board was not changed."
[ "$brief_rows" -gt 0 ] || die 1 "v_brief does not run on the copy. The board was not changed."
goals="$(val "SELECT COUNT(*) FROM goal;")"
digits "$goals" || die 1 "The goal count is unreadable on the copy. The board was not changed."

# ---- 6. swap --------------------------------------------------------------------------
# A write to the live board since step 2 would be lost by the swap: stop instead.
if [ "$(live_state)" != "$live_before" ]; then
  die 4 "The board changed while the upgrade was running, so another process is using it. Close it and run this again. Nothing was changed."
fi
val "PRAGMA wal_checkpoint(TRUNCATE);" > /dev/null
if [ -s "$WORK-wal" ]; then die 1 "The copy still has unsaved changes. The board was not changed."; fi
rm -f "$WORK-wal" "$WORK-shm"
# The live board's -wal file is empty (checked in step 2), so it can go.
rm -f "$DB-wal" "$DB-shm"
mv "$WORK" "$DB" || die 1 "The copy could not be moved into place. The board was not changed."
swapped=1

final="$(sql "$DB" "SELECT version FROM schema_version WHERE id = 1;")" || die 1 "The upgraded board cannot be read ($final). Restore it with: mv $BACKUP $DB"
[ "$final" = "14" ] || die 1 "The upgraded board reports version '$final'. Restore it with: mv $BACKUP $DB"

echo "The board is at version 14."
if [ "$backup_kept" = 1 ]; then
  echo "  backup:        $BACKUP (an older backup, kept as it was: it may lack recent work)"
else
  echo "  backup:        $BACKUP"
fi
echo "  issues closed: $expected_n (open or in-progress issues on cancelled work, now wontfix, each with a moved and a closed event by the actor upgrade)"
echo "  nothing else was closed, cancelled or moved by the upgrade"
if [ "$expected_n" -gt 0 ]; then
  echo "Read why each one was closed:"
  echo "  SELECT subject_id, json_extract(payload, '\$.reason') FROM event WHERE verb = 'closed' AND actor = 'upgrade' ORDER BY id;"
fi
if [ "$backup_kept" = 1 ]; then
  echo "The backup is older than this run. Check what it holds before you restore it: mv $BACKUP $DB"
else
  echo "To go back to version 13 (and plugin 11.4.1): mv $BACKUP $DB"
fi
exit 0
