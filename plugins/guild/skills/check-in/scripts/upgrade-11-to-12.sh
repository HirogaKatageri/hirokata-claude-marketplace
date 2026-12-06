#!/bin/bash
# Upgrade a LOCAL guild board from schema version 11 to version 12.
#
# THIS SCRIPT IS RUN BY HAND NOW. Check-in no longer runs it: a board at version 11 stops there
# and the report names this script (docs/migration-v11-2.md). After it, check-in upgrades the
# board from 12 to 13 (upgrade-12-to-13.sh). It applies the frozen schema-v12.sql, not
# schema.sql, because schema.sql is version 13.
#
#   bash "${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/upgrade-11-to-12.sh"
#
# Run it from the project root. It works only on `.guild/guild.db` in the current
# directory and takes no argument, so it cannot touch a board it was not asked to.
#
# What it does, in order:
#   1. checks the board is local and at version 11 (12 means nothing to do)
#   2. checks no other process holds the board
#   3. backs the board up to `.guild/guild.v11.db` (never overwrites an existing backup) and
#      adds `guild.v*` to `.guild/.gitignore`. When, and only when, that creates or changes
#      the file, it prints one line saying so (the file is tracked: commit it)
#   4. copies the board to `.guild/guild.v12-work.db`, runs upgrade-11-to-12.sql on the copy
#      and applies schema-v12.sql to it
#   5. verifies the copy
#   6. only then replaces `.guild/guild.db` with the copy
#
# The live board is never edited in place. tursodb does not stop a script at a failing
# statement and a COMMIT still commits, so a transaction would be no safety net. A run that
# stops part way leaves the live board at version 11 (run again) or at version 12 (the run
# says "already at version 12").
#
# Exit codes: 0 done or already at 12 · 1 the copy failed verification (board untouched) ·
# 2 no local guild board here (a Kumiai or cloud config also gives 2) · 3 the board is not at
# version 11 · 4 the board is in use or was changed while the upgrade ran ·
# 5 the backup cannot be made or kept · 6 tursodb is missing.
#
# Nothing from the board is put into a shell command or a SQL string: the only values read
# are the version and counts, and each is checked to be digits.
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
PLUGIN="$(cd "$HERE/../../.." && pwd)"
SCHEMA="$HERE/schema-v12.sql"   # the frozen version 12 schema: schema.sql is version 13 now
UPGRADE_SQL="$HERE/upgrade-11-to-12.sql"

CONFIG=".guild/config.yaml"
DB=".guild/guild.db"
BACKUP=".guild/guild.v11.db"
BACKUP_TMP=".guild/guild.v11.db.tmp"
WORK=".guild/guild.v12-work.db"

if [ -n "${TURSO:-}" ]; then :; elif command -v tursodb > /dev/null 2>&1; then TURSO="$(command -v tursodb)"; else TURSO="$HOME/.turso/tursodb"; fi
[ -x "$TURSO" ] || { echo "tursodb was not found. Install it, or put it on PATH (export PATH=\"\$HOME/.turso:\$PATH\")." >&2; exit 6; }

swapped=0
cleanup() {
  rm -f "$BACKUP_TMP" "$BACKUP_TMP-wal" "$BACKUP_TMP-shm"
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

# ---- 1. is there a local board at version 11? -----------------------------------------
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
if [ "$ver" = "12" ]; then
  echo "The board is already at version 12. Nothing to do."
  exit 0
fi
if [ "$ver" != "11" ]; then
  if [ "$ver" -lt 11 ]; then
    die 3 "The board is at version $ver, older than 11. Version 11 was a fresh start and nothing converts an older board: see docs/migration-v11.md. Nothing was changed."
  fi
  die 3 "The board is at version $ver. This upgrade only takes version 11 to version 12. Nothing was changed."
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
  [ "$bver" = "11" ] \
    || die 5 "The existing backup $BACKUP is not a version 11 board (it reports '$bver'). It is never overwritten. Move it away and run this again. Nothing was changed."
  backup_kept=1
  echo "Keeping the existing backup $BACKUP. It is not replaced, and it is older than this run: it may lack the work done since it was made."
else
  backup_kept=0
  rm -f "$BACKUP_TMP" "$BACKUP_TMP-wal" "$BACKUP_TMP-shm"
  out="$(sql "$DB" "VACUUM INTO '$BACKUP_TMP';")" \
    || { rm -f "$BACKUP_TMP" "$BACKUP_TMP-wal" "$BACKUP_TMP-shm"; die 5 "The backup could not be written ($out). Nothing was changed."; }
  bver="$(sql_ro "$BACKUP_TMP" "SELECT version FROM schema_version WHERE id = 1;")" || bver=""
  [ "$bver" = "11" ] || die 5 "The backup did not open at version 11. Nothing was changed."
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

counts_sql="SELECT (SELECT COUNT(*) FROM goal) || '|' || (SELECT COUNT(*) FROM project) || '|' ||
  (SELECT COUNT(*) FROM requirement) || '|' || (SELECT COUNT(*) FROM plan) || '|' ||
  (SELECT COUNT(*) FROM plan_capability) || '|' || (SELECT COUNT(*) FROM plan_dependency) || '|' ||
  (SELECT COUNT(*) FROM project_dependency) || '|' || (SELECT COUNT(*) FROM plan_log) || '|' ||
  (SELECT COUNT(*) FROM doc) || '|' || (SELECT COUNT(*) FROM doc_tag) || '|' ||
  (SELECT COUNT(*) FROM doc_edge) || '|' || (SELECT COUNT(*) FROM doc_revision) || '|' ||
  (SELECT COUNT(*) FROM issue) || '|' || (SELECT COUNT(*) FROM event);"
before="$(sql "$WORK" "$counts_sql")" || die 1 "The work copy cannot be read ($before). The board was not changed."
events_testing="$(sql "$WORK" "SELECT COUNT(*) FROM event WHERE subject_type IN ('coverage', 'inspection');")" || die 1 "The work copy cannot be read. The board was not changed."
digits "$events_testing" || die 1 "The work copy gave an unreadable count. The board was not changed."

out="$("$TURSO" -q -m list "$WORK" < "$UPGRADE_SQL" 2>&1)"; rc=$?
if [ "$rc" -ne 0 ]; then die 1 "The upgrade SQL failed on the copy ($out). The board was not changed."; fi
case "$out" in *"×"*|*rror*) die 1 "The upgrade SQL failed on the copy ($out). The board was not changed." ;; esac

out="$("$TURSO" -q -m list "$WORK" < "$SCHEMA" 2>&1)"; rc=$?
if [ "$rc" -ne 0 ]; then die 1 "schema-v12.sql failed on the copy ($out). The board was not changed."; fi
case "$out" in *"×"*|*rror*) die 1 "schema-v12.sql failed on the copy ($out). The board was not changed." ;; esac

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

chk "version is 12" "12" "SELECT version FROM schema_version WHERE id = 1;"
chk "foreign keys hold" "" "PRAGMA foreign_key_check;"
chk "no testing table, view or trigger is left" "" \
  "SELECT name FROM sqlite_master WHERE name IN ('coverage', 'inspection', 'inspection_coverage', 'v_coverage_due', 'trg_coverage_inspected', 'trg_inspection_moved');"
chk "no object mentions the testing tables" "" \
  "SELECT name FROM sqlite_master WHERE sql LIKE '%coverage%' OR sql LIKE '%inspection%';"
chk "no event about the testing tables is left" "0" \
  "SELECT COUNT(*) FROM event WHERE subject_type IN ('coverage', 'inspection');"
chk "no qa issue is left" "0" "SELECT COUNT(*) FROM issue WHERE source = 'qa';"
chk "the upgrade record exists" "1" "SELECT COUNT(*) FROM guild_state WHERE key = 'upgrade-v12';"
removed="$(val "SELECT CAST(json_extract(value, '\$.events_removed') AS INTEGER) FROM guild_state WHERE key = 'upgrade-v12';")"
converted="$(val "SELECT CAST(json_extract(value, '\$.qa_issues_converted') AS INTEGER) FROM guild_state WHERE key = 'upgrade-v12';")"
digits "$removed" || die 1 "The upgrade record is unreadable. The board was not changed."
digits "$converted" || die 1 "The upgrade record is unreadable. The board was not changed."
[ "$removed" = "$events_testing" ] || die 1 "Check failed on the copy: events removed match the record (wanted '$events_testing', got '$removed'). The board was not changed."
after="$(val "$counts_sql")"
want="${before%|*}"; want_events="${before##*|}"
[ "${after%|*}" = "$want" ] || die 1 "Check failed on the copy: a row was lost (wanted '$want', got '${after%|*}'). The board was not changed."
[ "${after##*|}" = "$((want_events - removed))" ] || die 1 "Check failed on the copy: the event count is not the old count minus the testing events. The board was not changed."
chk "v_brief has no coverage_due row" "0" "SELECT COUNT(*) FROM v_brief WHERE fact = 'coverage_due';"
brief_rows="$(val "SELECT COUNT(*) FROM v_brief;")"
digits "$brief_rows" || die 1 "v_brief does not run on the copy. The board was not changed."
[ "$brief_rows" -gt 0 ] || die 1 "v_brief does not run on the copy. The board was not changed."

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
[ "$final" = "12" ] || die 1 "The upgraded board reports version '$final'. Restore it with: mv $BACKUP $DB"

echo "The board is at version 12."
if [ "$backup_kept" = 1 ]; then
  echo "  backup:                 $BACKUP (an older backup, kept as it was: it may lack recent work)"
else
  echo "  backup:                 $BACKUP"
fi
echo "  qa issues converted:    $converted (now 'discovered', body starts with 'Found by a QA pass.')"
echo "  testing events removed: $removed"
if [ "$backup_kept" = 1 ]; then
  echo "The backup is older than this run. Check what it holds before you restore it: mv $BACKUP $DB"
else
  echo "To go back to version 11 (and plugin 11.1.0): mv $BACKUP $DB"
fi
exit 0
