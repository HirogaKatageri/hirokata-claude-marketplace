#!/bin/bash
# Issue close check: what a cancel does to the issues of the cancelled work, and how an issue is
# closed and reopened by hand, on the local board (schema version 14). Every case runs on its own
# scratch board built from schema.sql. The statements for a cancel, a close and a reopen are taken
# out of skills/check-in/references/board-sql.md, and the assertions out of docs/expectations.md,
# so a page that drifts from the board fails here. No model is involved, no server is used and
# nothing is paid for. It never opens the repo's own .guild/guild.db.
# Exit 0 means every check held. Usage: issue-close-check.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PLUGIN="$(cd "$HERE/../.." && pwd)"
SCHEMA="$PLUGIN/schema.sql"
BOARD_SQL="$PLUGIN/skills/check-in/references/board-sql.md"
DOC="$PLUGIN/docs/expectations.md"
TURSO="${TURSO:-$HOME/.turso/tursodb}"
SCRATCH="$(mktemp -d)"
trap 'rm -rf "$SCRATCH"' EXIT
TEMPLATE="$SCRATCH/template.db"
fail=0
T0="2026-01-01T00:00:00Z"

expect() { # name, expected, actual
  if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1"; echo "  want: $2"; echo "  got:  $3"; fail=1; fi
}
contains() { # name, needle, actual
  case "$3" in *"$2"*) echo "PASS $1" ;; *) echo "FAIL $1"; echo "  want to contain: $2"; echo "  got: $3"; fail=1 ;; esac
}
absent() { # name, needle, actual
  case "$3" in *"$2"*) echo "FAIL $1"; echo "  must not contain: $2"; echo "  got: $3"; fail=1 ;; *) echo "PASS $1" ;; esac
}

"$TURSO" -q "$TEMPLATE" < "$SCHEMA" > /dev/null 2>&1
expect "the board is built from schema.sql at version 14" "14" "$("$TURSO" -q -m list "$TEMPLATE" "SELECT version FROM schema_version;" 2>&1)"

# ---- helpers ------------------------------------------------------------------------------
crun() { printf '%s\n' "PRAGMA foreign_keys = ON;" "$1" | "$TURSO" -q -m list "$CDB" 2>&1; }
hex() { printf '%s' "$1" | xxd -p | tr -d '\n'; }
# docsql SECTION N: the Nth sql block of a "## SECTION" of board-sql.md, as written there
docsql() { awk -v h="## $1" -v n="$2" '
  $0 == h {f=1; next}
  f && /^## / {exit}
  f && /^```sql$/ {k++; if (k == n) {c=1}; next}
  c && /^```$/ {exit}
  c {print}' "$BOARD_SQL"; }
# subst TEXT KEY=VALUE ...: replace each KEY with VALUE (plain text, no regex)
subst() { python3 -I -c '
import sys
t = sys.stdin.read()
for a in sys.argv[1:]:
    k, v = a.split("=", 1)
    t = t.replace(k, v)
sys.stdout.write(t)' "$@"; }
# the statements of the doc, with the key, the table and the reason put in
cancelhex() { # table id hex-of-reason
  docsql "Cancel work" 1 | subst "UPDATE project SET=UPDATE $1 SET" "PROJ-003=$2" "x'<hex>'=x'$3'" | crun "$(cat)"
}
cancel() { cancelhex "$1" "$2" "$(hex "$3")"; }
closehex() { # issue-id hex-of-reason  (the close statements of Close or reopen an issue)
  docsql "Close or reopen an issue" 1 | subst "ISSUE-007=$1" "x'<hex>'=x'$2'" | crun "$(cat)"
}
closeby() { closehex "$1" "$(hex "$2")"; }
reopen() { # issue-id
  docsql "Close or reopen an issue" 2 | subst "ISSUE-007=$1" | crun "$(cat)"
}
ev() { crun "SELECT $2 FROM event WHERE subject_type='$1' AND $3 ORDER BY id;"; }
st() { crun "SELECT status FROM $1 WHERE id='$2';"; }
statuses() { crun "SELECT group_concat(id||'='||status, ',') FROM (SELECT id, status FROM issue ORDER BY id);"; }
nevents() { crun "SELECT COUNT(*) FROM event;"; }
longreason() { python3 -I -c "print('x' * $1, end='')"; }
# assertion ID: the first SQL block of that section of expectations.md, without the last `;`
assertion() { awk -v id="$1" '$0 ~ "^### " id " " {f=1; next} f && /^```sql$/ && !c {c=1; next} c && /^```$/ {exit} c {print}' "$DOC" | sed '$ s/;[[:space:]]*$//'; }
breaches() { crun "SELECT COALESCE(group_concat(x, ','), '') FROM (SELECT breach||':'||row_id AS x FROM ($(assertion "$1")) ORDER BY x);"; }

# One board, one shape. PROJ-001 runs, PROJ-002 is a draft, PROJ-003 is done, PROJ-004 is under
# another goal. ISSUE-001 to ISSUE-004 and ISSUE-011 sit on the work PROJ-001 owns, in each of the
# ways an issue names its work. ISSUE-008 is linked to a fix plan and names no work of its own.
SEED="
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-001','g1','c','$T0','$T0');
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-002','g2','c','$T0','$T0');
INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-001','GOAL-001','p1 running','$T0','$T0');
INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-002','GOAL-001','p2 draft','$T0','$T0');
INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-003','GOAL-001','p3 done','$T0','$T0');
INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-004','GOAL-002','p4 other goal','$T0','$T0');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-001','PROJ-001','r1','$T0','$T0');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-002','PROJ-001','r2','$T0','$T0');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-003','PROJ-002','r3','$T0','$T0');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-004','PROJ-003','r4','$T0','$T0');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-005','PROJ-004','r5','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-001','REQ-001','running','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-002','REQ-001','finished','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-003','REQ-002','open','$T0','$T0');
INSERT INTO plan (id,requirement_id,kind,title,created_at,updated_at) VALUES ('PLAN-007','REQ-002','fix','fix for ISSUE-004','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-004','REQ-003','draft one','$T0','$T0');
INSERT INTO plan (id,requirement_id,kind,title,created_at,updated_at) VALUES ('PLAN-005','REQ-003','fix','fix for ISSUE-008','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-006','REQ-004','built','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-008','REQ-005','other','$T0','$T0');
UPDATE project SET status='proposed' WHERE id IN ('PROJ-001','PROJ-003');
UPDATE project SET status='approved', approved_by='user', approved_at='$T0', shape='single' WHERE id IN ('PROJ-001','PROJ-003');
UPDATE plan SET status='in-progress', claimed_by='dev', started_at='$T0' WHERE id='PLAN-001';
UPDATE plan SET status='in-progress', claimed_by='dev', started_at='$T0' WHERE id='PLAN-002';
UPDATE plan SET status='done', finished_at='$T0' WHERE id='PLAN-002';
UPDATE plan SET status='in-progress', claimed_by='dev', started_at='$T0' WHERE id='PLAN-006';
UPDATE plan SET status='done', finished_at='$T0' WHERE id='PLAN-006';
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,status,title,found_by,fix_plan_id,fix_ref,created_at,updated_at) VALUES
 ('ISSUE-001','PROJ-001',NULL,NULL,'user','open','project only','u',NULL,'','$T0','$T0'),
 ('ISSUE-002','PROJ-001','REQ-001',NULL,'user','in-progress','requirement','u',NULL,'','$T0','$T0'),
 ('ISSUE-003','PROJ-001','REQ-001','PLAN-001','discovered','open','plan','dev',NULL,'','$T0','$T0'),
 ('ISSUE-004','PROJ-001','REQ-002','PLAN-003','review','open','has a fix plan','reviewer','PLAN-007','','$T0','$T0'),
 ('ISSUE-005','PROJ-001',NULL,NULL,'user','done','fixed','u',NULL,'abc1234','$T0','$T0'),
 ('ISSUE-006','PROJ-001',NULL,NULL,'user','wontfix','dropped','u',NULL,'','$T0','$T0'),
 ('ISSUE-007','PROJ-002','REQ-003','PLAN-004','user','open','on the draft project','u',NULL,'','$T0','$T0'),
 ('ISSUE-008','PROJ-002',NULL,NULL,'user','open','fix plan only','u','PLAN-005','','$T0','$T0'),
 ('ISSUE-009','PROJ-003',NULL,NULL,'user','open','on the done project','u',NULL,'','$T0','$T0'),
 ('ISSUE-010','PROJ-004',NULL,NULL,'user','open','under another goal','u',NULL,'','$T0','$T0'),
 ('ISSUE-011','PROJ-001','REQ-001','PLAN-002','user','open','on a done plan','u',NULL,'','$T0','$T0');
UPDATE guild_state SET value='tester' WHERE key='actor';
"
scn() { CDB="$SCRATCH/case-$RANDOM-$RANDOM.db"; cp "$TEMPLATE" "$CDB"; crun "$SEED" > /dev/null; }

scn
expect "the seed: project 3 is done through the roll-up" "done" "$(st project PROJ-003)"
expect "the seed: eleven issues, nine of them live or open" "ISSUE-001=open,ISSUE-002=in-progress,ISSUE-003=open,ISSUE-004=open,ISSUE-005=done,ISSUE-006=wontfix,ISSUE-007=open,ISSUE-008=open,ISSUE-009=open,ISSUE-010=open,ISSUE-011=open" "$(statuses)"
expect "the seed board is healthy for G5, G8 and G9" "" "$(breaches G5)$(breaches G8)$(breaches G9)"
contains "board-sql.md has the cancel, close and reopen statements the check runs" "UPDATE project SET status = 'cancelled'" "$(docsql "Cancel work" 1)"

# ---- cancel a project: its open and in-progress issues are closed, the rest stay -----------------
echo "== cancel a project"
scn
out="$(cancel project PROJ-001 'scope dropped')"
expect "cancel PROJ-001 returns the project" "PROJ-001|cancelled" "$(printf '%s' "$out" | head -n 1)"
expect "the issues of the project's own work are wontfix, the others are as they were" "ISSUE-001=wontfix,ISSUE-002=wontfix,ISSUE-003=wontfix,ISSUE-004=wontfix,ISSUE-005=done,ISSUE-006=wontfix,ISSUE-007=open,ISSUE-008=open,ISSUE-009=open,ISSUE-010=open,ISSUE-011=wontfix" "$(statuses)"
expect "ISSUE-001: a moved event, then a closed event, in that order" "moved,closed" "$(crun "SELECT group_concat(verb, ',') FROM (SELECT verb FROM event WHERE subject_type='issue' AND subject_id='ISSUE-001' AND verb IN ('moved','closed') ORDER BY id);")"
expect "ISSUE-001: the closed event follows the moved event directly" "1" "$(crun "SELECT (SELECT id FROM event WHERE subject_id='ISSUE-001' AND verb='closed') - (SELECT id FROM event WHERE subject_id='ISSUE-001' AND verb='moved' AND json_extract(payload,'\$.to')='wontfix');")"
expect "ISSUE-001: moved payload from and to" "open|wontfix" "$(crun "SELECT json_extract(payload,'\$.from')||'|'||json_extract(payload,'\$.to') FROM event WHERE subject_id='ISSUE-001' AND verb='moved' AND json_extract(payload,'\$.to')='wontfix';")"
expect "ISSUE-001: closed payload reason, from, via and by" "PROJ-001 was cancelled: scope dropped|open|cancel|PROJ-001" "$(crun "SELECT json_extract(payload,'\$.reason')||'|'||json_extract(payload,'\$.from')||'|'||json_extract(payload,'\$.via')||'|'||json_extract(payload,'\$.by') FROM event WHERE subject_id='ISSUE-001' AND verb='closed';")"
expect "ISSUE-002 was in-progress: the closed event says so" "in-progress" "$(crun "SELECT json_extract(payload,'\$.from') FROM event WHERE subject_id='ISSUE-002' AND verb='closed';")"
expect "the closed events carry the actor label of the cancel statement" "orchestrator" "$(crun "SELECT group_concat(DISTINCT actor) FROM event WHERE verb='closed';")"
expect "five issues were closed, five closed events" "5" "$(crun "SELECT COUNT(*) FROM event WHERE verb='closed';")"
expect "ISSUE-004 keeps its fix plan" "PLAN-007" "$(crun "SELECT fix_plan_id FROM issue WHERE id='ISSUE-004';")"
expect "ISSUE-005 (done) keeps its fix reference" "abc1234" "$(crun "SELECT fix_ref FROM issue WHERE id='ISSUE-005';")"
expect "ISSUE-006 (already wontfix) gets no event" "0" "$(crun "SELECT COUNT(*) FROM event WHERE subject_id='ISSUE-006' AND verb IN ('moved','closed');")"
expect "ISSUE-005 (done) gets no event" "0" "$(crun "SELECT COUNT(*) FROM event WHERE subject_id='ISSUE-005' AND verb IN ('moved','closed');")"
expect "the cancelled event of the project counts the issues it closed" "5" "$(ev project "json_extract(payload,'\$.cascaded.issues')" "subject_id='PROJ-001' AND verb='cancelled'")"
expect "the cancelled event counts the rest of the cascade too" "2|3" "$(ev project "json_extract(payload,'\$.cascaded.requirements')||'|'||json_extract(payload,'\$.cascaded.plans')" "subject_id='PROJ-001' AND verb='cancelled'")"
expect "the project's cancelled event is written once" "1" "$(crun "SELECT COUNT(*) FROM event WHERE verb='cancelled' AND subject_id='PROJ-001';")"
expect "an issue on another project is untouched, with no event" "0" "$(crun "SELECT COUNT(*) FROM event WHERE verb IN ('moved','closed') AND subject_id IN ('ISSUE-007','ISSUE-008','ISSUE-009','ISSUE-010');")"
expect "the board is healthy after the cancel (G5, G8, G9)" "" "$(breaches G5)$(breaches G8)$(breaches G9)"
expect "v_open_issues no longer lists the closed issues" "ISSUE-007,ISSUE-008,ISSUE-009,ISSUE-010" "$(crun "SELECT group_concat(id, ',') FROM (SELECT id FROM v_open_issues ORDER BY id);")"
expect "open_issues of the done project counts its issue" "1" "$(crun "SELECT open_issues FROM v_project_progress WHERE id='PROJ-003';")"
expect "open_issues of the cancelled project is zero" "0" "$(crun "SELECT open_issues FROM v_project_progress WHERE id='PROJ-001';")"

# ---- the reason: cut to 500 characters, and the other cancel words ------------------------
echo "== the reason"
scn
cancel project PROJ-001 "$(longreason 500)" > /dev/null
expect "a 500 character cancel reason gives a closed reason cut to 500" "500|PROJ-001 was cancelled: xxxxxxxxxxx" "$(crun "SELECT length(json_extract(payload,'\$.reason'))||'|'||substr(json_extract(payload,'\$.reason'),1,35) FROM event WHERE subject_id='ISSUE-001' AND verb='closed';")"
expect "the cancelled event keeps the whole 500 character reason" "500" "$(ev project "length(json_extract(payload,'\$.reason'))" "subject_id='PROJ-001' AND verb='cancelled'")"
scn
cancel project PROJ-001 "  spaced out  " > /dev/null
expect "a cancel reason is trimmed in the closed reason" "PROJ-001 was cancelled: spaced out" "$(crun "SELECT json_extract(payload,'\$.reason') FROM event WHERE subject_id='ISSUE-001' AND verb='closed';")"

# ---- cancel a requirement and a plan -----------------------------------------------------
echo "== cancel a requirement and a plan"
scn
cancel requirement REQ-001 'req dropped' > /dev/null
expect "cancel REQ-001: the issues on it, on its plans and on its done plan are closed" "ISSUE-001=open,ISSUE-002=wontfix,ISSUE-003=wontfix,ISSUE-004=open,ISSUE-005=done,ISSUE-006=wontfix,ISSUE-007=open,ISSUE-008=open,ISSUE-009=open,ISSUE-010=open,ISSUE-011=wontfix" "$(statuses)"
expect "the closed reason names the requirement" "REQ-001 was cancelled: req dropped|REQ-001" "$(crun "SELECT json_extract(payload,'\$.reason')||'|'||json_extract(payload,'\$.by') FROM event WHERE subject_id='ISSUE-002' AND verb='closed';")"
expect "the requirement's cancelled event counts three issues" "3" "$(ev requirement "json_extract(payload,'\$.cascaded.issues')" "subject_id='REQ-001' AND verb='cancelled'")"
expect "the project stays as it is" "in-progress" "$(st project PROJ-001)"
expect "G5, G8 and G9 are quiet" "" "$(breaches G5)$(breaches G8)$(breaches G9)"
scn
cancel plan PLAN-001 'plan dropped' > /dev/null
expect "cancel PLAN-001: only the issue on that plan is closed" "ISSUE-001=open,ISSUE-002=in-progress,ISSUE-003=wontfix,ISSUE-004=open,ISSUE-005=done,ISSUE-006=wontfix,ISSUE-007=open,ISSUE-008=open,ISSUE-009=open,ISSUE-010=open,ISSUE-011=open" "$(statuses)"
expect "the plan's cancelled event counts one issue" "1" "$(ev plan "json_extract(payload,'\$.cascaded.issues')" "subject_id='PLAN-001' AND verb='cancelled'")"
scn
cancel plan PLAN-005 'fix plan dropped' > /dev/null
expect "cancel a fix plan: the issue linked only by fix_plan_id stays open" "open" "$(st issue ISSUE-008)"
expect "the cancelled event has no issues key when none was closed" "" "$(ev plan "json_extract(payload,'\$.cascaded.issues')" "subject_id='PLAN-005' AND verb='cancelled'")"
expect "that issue keeps its fix plan" "PLAN-005" "$(crun "SELECT fix_plan_id FROM issue WHERE id='ISSUE-008';")"
expect "a cancel that closes nothing writes no moved or closed event" "0" "$(crun "SELECT COUNT(*) FROM event WHERE verb='closed';")"
expect "G8 is quiet with a cancelled fix plan and an open issue" "" "$(breaches G8)"

# ---- cancel a goal: its live projects close their issues, a done project keeps its ---------
echo "== cancel a goal"
scn
cancel goal GOAL-001 'goal dropped' > /dev/null
expect "the goal's live projects closed their issues, the done project kept its" "ISSUE-001=wontfix,ISSUE-002=wontfix,ISSUE-003=wontfix,ISSUE-004=wontfix,ISSUE-005=done,ISSUE-006=wontfix,ISSUE-007=wontfix,ISSUE-008=wontfix,ISSUE-009=open,ISSUE-010=open,ISSUE-011=wontfix" "$(statuses)"
expect "the goal's closed reasons name the goal, with it as by" "GOAL-001 was cancelled: goal dropped|GOAL-001" "$(crun "SELECT json_extract(payload,'\$.reason')||'|'||json_extract(payload,'\$.by') FROM event WHERE subject_id='ISSUE-007' AND verb='closed';")"
expect "the goal's cancelled event counts every issue its projects closed" "7" "$(ev goal "json_extract(payload,'\$.cascaded.issues')" "subject_id='GOAL-001' AND verb='cancelled'")"
expect "the done project is still done" "done" "$(st project PROJ-003)"
expect "the issue on the done project is still open" "open" "$(st issue ISSUE-009)"
expect "G5, G8 and G9 are quiet after the goal cancel" "" "$(breaches G5)$(breaches G8)$(breaches G9)"
expect "an issue on a done project under a cancelled goal is not listed by G5" "" "$(crun "SELECT group_concat(x) FROM (SELECT row_id AS x FROM ($(assertion G5)) WHERE breach='issue-open-on-cancelled-work');")"

# ---- a cancel that changes nothing ---------------------------------------------------------
echo "== a cancel that changes nothing"
scn
before="$(nevents)"
out="$(cancel project PROJ-003 'already done')"
expect "cancelling a done project returns nothing" "" "$out"
expect "a done project's cancel moved no issue" "open" "$(st issue ISSUE-009)"
expect "a done project's cancel wrote no event" "$before" "$(nevents)"
cancel project PROJ-001 'first' > /dev/null
before="$(nevents)"; snap="$(statuses)"
out="$(cancel project PROJ-001 'second')"
expect "cancelling a cancelled project returns nothing" "" "$out"
expect "and writes no event" "$before" "$(nevents)"
expect "and moves no issue" "$snap" "$(statuses)"
scn
before="$(nevents)"; snap="$(statuses)"
out="$(cancel project PROJ-001 '   ')"
contains "a blank reason is refused" "reason" "$out"
expect "a refused cancel moves no issue" "$snap" "$(statuses)"
expect "a refused cancel writes no event" "$before" "$(nevents)"
expect "a refused cancel leaves the project as it was" "in-progress" "$(st project PROJ-001)"
crun "DELETE FROM guild_state WHERE key = 'cancel';" > /dev/null

# ---- reopening cancelled work reopens no issue -----------------------------------------------
echo "== reopen cancelled work"
scn
cancel project PROJ-001 'paused' > /dev/null
crun "UPDATE project SET status='draft' WHERE id='PROJ-001';" > /dev/null
expect "the project is a draft again" "draft" "$(st project PROJ-001)"
expect "its issues are still wontfix" "wontfix,wontfix,wontfix,wontfix" "$(crun "SELECT group_concat(status, ',') FROM (SELECT status FROM issue WHERE id IN ('ISSUE-001','ISSUE-002','ISSUE-003','ISSUE-004') ORDER BY id);")"
crun "UPDATE requirement SET status='open' WHERE id='REQ-001'; UPDATE plan SET status='open' WHERE id='PLAN-001';" > /dev/null
expect "reopening its requirement and plan reopens no issue" "wontfix,wontfix" "$(crun "SELECT group_concat(status, ',') FROM (SELECT status FROM issue WHERE id IN ('ISSUE-002','ISSUE-003') ORDER BY id);")"
expect "and writes no event for an issue after the cancel" "0" "$(crun "SELECT COUNT(*) FROM event WHERE subject_type='issue' AND verb='moved' AND json_extract(payload,'\$.to') IN ('open','in-progress');")"

# ---- close by hand, with the statements of board-sql.md ---------------------------------------
echo "== close by hand"
scn
out="$(closeby ISSUE-001 'The importer was dropped.')"
expect "a close with a reason returns the issue" "ISSUE-001|wontfix" "$(printf '%s' "$out" | head -n 1)"
expect "ISSUE-001 is wontfix" "wontfix" "$(st issue ISSUE-001)"
expect "a moved event, then a closed event" "moved,closed" "$(crun "SELECT group_concat(verb, ',') FROM (SELECT verb FROM event WHERE subject_type='issue' AND subject_id='ISSUE-001' AND verb IN ('moved','closed') ORDER BY id);")"
expect "the closed event: reason, from and via hand, and no by" "The importer was dropped.|open|hand|" "$(crun "SELECT json_extract(payload,'\$.reason')||'|'||json_extract(payload,'\$.from')||'|'||json_extract(payload,'\$.via')||'|'||COALESCE(json_extract(payload,'\$.by'),'') FROM event WHERE subject_id='ISSUE-001' AND verb='closed';")"
expect "the closed event carries the actor label of the close" "orchestrator" "$(crun "SELECT actor FROM event WHERE subject_id='ISSUE-001' AND verb='closed';")"
expect "the board leaves no close request behind" "0" "$(crun "SELECT COUNT(*) FROM guild_state WHERE key IN ('close','reopen','cancel');")"
closeby ISSUE-002 '  trimmed reason  ' > /dev/null
expect "an in-progress issue is closed too, and the reason is trimmed" "wontfix|trimmed reason|in-progress" "$(st issue ISSUE-002)|$(crun "SELECT json_extract(payload,'\$.reason')||'|'||json_extract(payload,'\$.from') FROM event WHERE subject_id='ISSUE-002' AND verb='closed';")"
closeby ISSUE-008 "$(longreason 500)" > /dev/null
expect "a 500 character reason is accepted" "wontfix|500" "$(st issue ISSUE-008)|$(crun "SELECT length(json_extract(payload,'\$.reason')) FROM event WHERE subject_id='ISSUE-008' AND verb='closed';")"
expect "a closed issue keeps its fix plan" "PLAN-005" "$(crun "SELECT fix_plan_id FROM issue WHERE id='ISSUE-008';")"
# refusals: nothing is written
refused() { # name, issue, hex-of-reason, needle
  local b a
  b="$(nevents)|$(statuses)"
  out="$(closehex "$2" "$3")"
  a="$(nevents)|$(statuses)"
  contains "$1: refused" "$4" "$out"
  expect "$1: nothing written" "$b" "$a"
}
refused "a blank reason" ISSUE-003 "$(hex '')" "reason"
refused "an all-space reason" ISSUE-003 "$(hex '     ')" "reason"
refused "a reason of tabs and line breaks" ISSUE-003 "$(hex "$(printf ' \t\n ')")" "reason"
refused "a no-break-space reason" ISSUE-003 "c2a0c2a0" "reason"
refused "a 501 character reason" ISSUE-003 "$(hex "$(longreason 501)")" "reason"
refused "a reason with a NUL character" ISSUE-003 "6162006364" "reason"
b="$(nevents)|$(statuses)"
out="$(closeby ISSUE-005 'done already')"
contains "a done issue is refused, naming its status" "done" "$out"
expect "a done issue stays done" "done" "$(st issue ISSUE-005)"
out="$(closeby ISSUE-006 'closed already')"
contains "a wontfix issue is refused, naming its status" "wontfix" "$out"
a="$(nevents)|$(statuses)"
expect "the refusals wrote no event and moved no issue" "$b" "$a"
expect "a refused close leaves no request row behind (the last line of the doc deletes it)" "0" "$(crun "SELECT COUNT(*) FROM guild_state WHERE key IN ('close','reopen','cancel');")"
# a plain move to wontfix is allowed: it writes closed with no reason
crun "UPDATE issue SET status='wontfix' WHERE id='ISSUE-003';" > /dev/null
expect "a plain move to wontfix is allowed and writes a closed event with no reason" "wontfix|hand|" "$(st issue ISSUE-003)|$(crun "SELECT json_extract(payload,'\$.via')||'|'||COALESCE(json_extract(payload,'\$.reason'),'') FROM event WHERE subject_id='ISSUE-003' AND verb='closed';")"
# a move to done is unchanged
contains "a move to done still needs a fix plan or a fix reference" "CHECK" "$(crun "UPDATE issue SET status='done' WHERE id='ISSUE-007';")"
crun "UPDATE issue SET status='done', fix_ref='sha1' WHERE id='ISSUE-007';" > /dev/null
expect "a move to done with a fix reference works and writes no closed event" "done|0" "$(st issue ISSUE-007)|$(crun "SELECT COUNT(*) FROM event WHERE subject_id='ISSUE-007' AND verb='closed';")"
crun "UPDATE issue SET status='in-progress' WHERE id='ISSUE-010'; UPDATE issue SET status='open' WHERE id='ISSUE-010';" > /dev/null
expect "an ordinary open, in-progress, open move is never refused" "open" "$(st issue ISSUE-010)"
expect "the healthy board after hand closes: G5, G8 and G9" "" "$(breaches G5)$(breaches G8)$(breaches G9)"

# ---- reopen -----------------------------------------------------------------------------------
echo "== reopen"
scn
out="$(reopen ISSUE-005)"
expect "a done issue is reopened" "ISSUE-005|open" "$(printf '%s' "$out" | head -n 1)"
expect "and keeps its fix reference" "abc1234" "$(crun "SELECT fix_ref FROM issue WHERE id='ISSUE-005';")"
expect "a reopen writes a moved event and no closed event" "1|0" "$(crun "SELECT COUNT(*) FROM event WHERE subject_id='ISSUE-005' AND verb='moved' AND json_extract(payload,'\$.to')='open';")|$(crun "SELECT COUNT(*) FROM event WHERE subject_id='ISSUE-005' AND verb='closed';")"
expect "the board leaves no reopen request behind" "0" "$(crun "SELECT COUNT(*) FROM guild_state WHERE key IN ('close','reopen','cancel');")"
out="$(reopen ISSUE-006)"
expect "a wontfix issue is reopened" "ISSUE-006|open" "$(printf '%s' "$out" | head -n 1)"
out="$(reopen ISSUE-001)"
contains "an open issue is refused, naming its status" "open" "$out"
expect "an open issue is unchanged" "open" "$(st issue ISSUE-001)"
crun "UPDATE issue SET status='in-progress' WHERE id='ISSUE-001';" > /dev/null
out="$(reopen ISSUE-001)"
contains "an in-progress issue is refused, naming its status" "in-progress" "$out"
expect "an in-progress issue is unchanged" "in-progress" "$(st issue ISSUE-001)"
expect "the refused reopens left no request row" "0" "$(crun "SELECT COUNT(*) FROM guild_state WHERE key IN ('close','reopen','cancel');")"
# on cancelled work
scn
cancel plan PLAN-001 'plan dropped' > /dev/null
before="$(nevents)"
out="$(reopen ISSUE-003)"
contains "a reopen on a cancelled plan is refused, naming the plan" "PLAN-001" "$out"
contains "and tells what to do first" "reopen" "$out"
expect "the issue stays wontfix" "wontfix" "$(st issue ISSUE-003)"
expect "and nothing is written" "$before" "$(nevents)"
contains "however the move is written: a plain move to open is refused too" "PLAN-001" "$(crun "UPDATE issue SET status='open' WHERE id='ISSUE-003';")"
contains "and a plain move to in-progress" "PLAN-001" "$(crun "UPDATE issue SET status='in-progress' WHERE id='ISSUE-003';")"
crun "UPDATE requirement SET status='open' WHERE id='REQ-001'; UPDATE plan SET status='open' WHERE id='PLAN-001';" > /dev/null
expect "the plan is open again" "open" "$(st plan PLAN-001)"
expect "reopening the plan does not reopen the issue" "wontfix" "$(st issue ISSUE-003)"
out="$(reopen ISSUE-003)"
expect "after the plan is reopened the issue can be reopened" "ISSUE-003|open" "$(printf '%s' "$out" | head -n 1)"
scn
cancel requirement REQ-001 'req dropped' > /dev/null
contains "a reopen on a cancelled requirement is refused, naming it" "REQ-001" "$(reopen ISSUE-002)"
scn
cancel project PROJ-001 'project dropped' > /dev/null
contains "a reopen on a cancelled project is refused, naming it" "PROJ-001" "$(reopen ISSUE-001)"
contains "an issue that was already wontfix on cancelled work is refused too" "PROJ-001" "$(reopen ISSUE-006)"

# ---- an issue filed on cancelled work stays open, and G5 names it ----------------------------
echo "== an issue filed after the cancel"
scn
cancel project PROJ-001 'scope dropped' > /dev/null
out="$(crun "INSERT INTO issue (id,project_id,requirement_id,plan_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-020','PROJ-001','REQ-001','PLAN-001','user','filed late','u','$T0','$T0') RETURNING id;")"
expect "the board does not refuse an issue on cancelled work" "ISSUE-020" "$out"
expect "it stays open" "open" "$(st issue ISSUE-020)"
expect "G5 names it, once for each cancelled level" "issue-open-on-cancelled-work:ISSUE-020,issue-open-on-cancelled-work:ISSUE-020,issue-open-on-cancelled-work:ISSUE-020" "$(breaches G5)"
expect "the detail names the cancelled rows" "plan PLAN-001,project PROJ-001,requirement REQ-001" "$(crun "SELECT group_concat(detail, ',') FROM (SELECT detail FROM ($(assertion G5)) WHERE breach='issue-open-on-cancelled-work' ORDER BY detail);")"
expect "v_open_issues leaves it out" "ISSUE-007,ISSUE-008,ISSUE-009,ISSUE-010" "$(crun "SELECT group_concat(id, ',') FROM (SELECT id FROM v_open_issues ORDER BY id);")"
out="$(closeby ISSUE-020 'filed after the project was cancelled')"
expect "it is closed by hand with a reason" "ISSUE-020|wontfix" "$(printf '%s' "$out" | head -n 1)"
expect "G5 is quiet again" "" "$(breaches G5)"
expect "a hand close on cancelled work says via hand" "hand" "$(crun "SELECT json_extract(payload,'\$.via') FROM event WHERE subject_id='ISSUE-020' AND verb='closed';")"
expect "G9 is quiet on the closed events" "" "$(breaches G9)"
# the same board, but the issue is in-progress
scn
cancel plan PLAN-001 'plan dropped' > /dev/null
crun "INSERT INTO issue (id,project_id,plan_id,source,status,title,found_by,created_at,updated_at) VALUES ('ISSUE-021','PROJ-001','PLAN-001','user','in-progress','late and running','u','$T0','$T0');" > /dev/null
expect "an in-progress issue on a cancelled plan is named too" "issue-open-on-cancelled-work:ISSUE-021" "$(breaches G5)"

# ---- check-in 1.4 and the shift preflight find an issue filed on cancelled work ---------------
echo "== find and close an issue filed on cancelled work"
CHECKIN="$PLUGIN/skills/check-in/SKILL.md"
SHIFT="$PLUGIN/skills/shift/SKILL.md"
# the read of check-in Step 1.4, as written in SKILL.md: from its first line to the line that ends with `;`
cancelled_read() { awk '/^### 1[.]4 /{f=1} f && /^SELECT i[.]id, i[.]status, w[.]level/{c=1} c{print} c && /;[[:space:]]*$/{exit}' "$CHECKIN"; }
shift_read() { awk '/^## Step 1 /{f=1} f && /^SELECT i[.]id, i[.]status, w[.]level/{c=1} c{print} c && /;[[:space:]]*$/{exit}' "$SHIFT"; }
expect "the read of check-in Step 1.4 and the read of the shift preflight are the same statement" "$(cancelled_read)" "$(shift_read)"
contains "the read of Step 1.4 is taken from SKILL.md" "v_issue_cancelled_row" "$(cancelled_read)"
scn
expect "a board with no issue on cancelled work lists nothing" "" "$(crun "$(cancelled_read)")"
cancel plan PLAN-001 'plan dropped' > /dev/null
cancel project PROJ-002 'draft dropped' > /dev/null
expect "after the cancels the read still lists nothing: the cancel closed what was open" "" "$(crun "$(cancelled_read)")"
crun "INSERT INTO issue (id,project_id,requirement_id,plan_id,source,status,title,found_by,created_at,updated_at) VALUES
 ('ISSUE-040','PROJ-001','REQ-001','PLAN-001','user','open','late on the plan','u','$T0','$T0'),
 ('ISSUE-041','PROJ-002',NULL,NULL,'user','open','late on the project','u','$T0','$T0'),
 ('ISSUE-042','PROJ-002','REQ-003',NULL,'user','in-progress','late and running','u','$T0','$T0');" > /dev/null
crun "INSERT INTO issue (id,project_id,source,status,title,found_by,fix_ref,created_at,updated_at) VALUES ('ISSUE-044','PROJ-002','user','done','late but done','u','abc1234','$T0','$T0');" > /dev/null
expect "the read lists exactly the open and in-progress issues on cancelled work" "ISSUE-040|open|plan|PLAN-001|PLAN-001|late on the plan
ISSUE-041|open|project|PROJ-002|PROJ-002|late on the project
ISSUE-042|in-progress|requirement|REQ-003|PROJ-002|late and running" "$(crun "$(cancelled_read)")"
expect "the read lists the issues G5 names" "ISSUE-040,ISSUE-041,ISSUE-042" "$(crun "SELECT group_concat(row_id, ',') FROM (SELECT DISTINCT row_id FROM ($(assertion G5)) WHERE breach='issue-open-on-cancelled-work' ORDER BY row_id);")"
expect "v_open_issues hides them, which is why a read is needed" "" "$(crun "SELECT group_concat(id, ',') FROM (SELECT id FROM v_open_issues WHERE id IN ('ISSUE-040','ISSUE-041','ISSUE-042') ORDER BY id);")"
for k in ISSUE-040 ISSUE-041 ISSUE-042; do
  out="$(closeby "$k" "PLAN-001 is cancelled: the issue was filed on cancelled work")"
  expect "$k is closed with the close of board-sql.md" "$k|wontfix" "$(printf '%s' "$out" | head -n 1)"
done
expect "the read is empty after the closes" "" "$(crun "$(cancelled_read)")"
expect "the invariant issue-open-on-cancelled-work returns no row" "" "$(crun "SELECT group_concat(row_id, ',') FROM ($(assertion G5)) WHERE breach='issue-open-on-cancelled-work';")"
expect "the closed events read via hand with the reason given" "hand|3" "$(crun "SELECT json_extract(payload,'\$.via')||'|'||COUNT(*) FROM event WHERE verb='closed' AND subject_id IN ('ISSUE-040','ISSUE-041','ISSUE-042') AND json_extract(payload,'\$.reason')='PLAN-001 is cancelled: the issue was filed on cancelled work';")"
expect "the done issue on cancelled work was never listed and stays done" "done" "$(st issue ISSUE-044)"
expect "G5, G8 and G9 are quiet after the closes" "" "$(breaches G5)$(breaches G8)$(breaches G9)"

# ---- a stale close or reopen request never stops a later cancel -------------------------------
echo "== a stale request and a cancel"
# the request rows, written as board-sql.md writes them but without the line that deletes them: a
# refused close or reopen leaves the row behind, as a caller that forgot to delete it would
stale_close() { # issue-id hex-of-reason
  crun "INSERT OR REPLACE INTO guild_state (key, value) VALUES ('close', json_object('key', '$1', 'reason', CAST(x'$2' AS TEXT)));" > /dev/null
}
stale_reopen() { # issue-id
  crun "INSERT OR REPLACE INTO guild_state (key, value) VALUES ('reopen', json_object('key', '$1'));" > /dev/null
}
nrows() { crun "SELECT COUNT(*) FROM guild_state WHERE key IN ('close','reopen','cancel');"; }
closed_by() { crun "SELECT json_extract(payload,'\$.via')||'|'||COALESCE(json_extract(payload,'\$.by'),'')||'|'||json_extract(payload,'\$.reason') FROM event WHERE subject_id='$1' AND verb='closed';"; }
# a: a close with a blank reason is refused and the request stays; the cancel still goes through
scn
stale_close ISSUE-001 "$(hex '   ')"
out="$(crun "UPDATE issue SET status='wontfix' WHERE id='ISSUE-001';")"
contains "a blank-reason close is refused" "reason" "$out"
expect "the refused close leaves its request row" "1" "$(crun "SELECT COUNT(*) FROM guild_state WHERE key='close';")"
expect "and the issue is still open" "open" "$(st issue ISSUE-001)"
out="$(cancel project PROJ-001 'scope dropped')"
expect "the cancel of the project succeeds despite the stale close request" "PROJ-001|cancelled" "$(printf '%s' "$out" | head -n 1)"
expect "the issue is wontfix" "wontfix" "$(st issue ISSUE-001)"
expect "its closed event reads via cancel, by the project, with the cancel reason" "cancel|PROJ-001|PROJ-001 was cancelled: scope dropped" "$(closed_by ISSUE-001)"
expect "every issue of the project was closed by the cancel" "5" "$(crun "SELECT COUNT(*) FROM event WHERE verb='closed' AND json_extract(payload,'\$.via')='cancel';")"
expect "no request row outlives the issue's close" "0" "$(nrows)"
expect "G5, G8 and G9 are quiet" "" "$(breaches G5)$(breaches G8)$(breaches G9)"
# b: a valid close request left by a refused move to done: the cancel reads via cancel, not hand
scn
stale_close ISSUE-001 "$(hex 'stale but valid reason')"
out="$(crun "UPDATE issue SET status='done' WHERE id='ISSUE-001';")"
contains "a close request then a move to done is refused" "wontfix" "$out"
expect "the issue is still open and the request stays" "open|1" "$(st issue ISSUE-001)|$(crun "SELECT COUNT(*) FROM guild_state WHERE key='close';")"
out="$(cancel project PROJ-001 'scope dropped')"
expect "the cancel succeeds despite the stale valid close request" "PROJ-001|cancelled" "$(printf '%s' "$out" | head -n 1)"
expect "the issue is wontfix" "wontfix" "$(st issue ISSUE-001)"
expect "its closed event reads via cancel, not hand, and not the stale reason" "cancel|PROJ-001|PROJ-001 was cancelled: scope dropped" "$(closed_by ISSUE-001)"
expect "the stale close request is gone" "0" "$(nrows)"
expect "G9 is quiet on the closed events" "" "$(breaches G9)"
# c: a reopen request naming an open issue is refused and stays; a requirement cancel still goes through
scn
stale_reopen ISSUE-002
out="$(crun "UPDATE issue SET status='open' WHERE id='ISSUE-002';")"
contains "a reopen of an in-progress issue is refused" "in-progress" "$out"
expect "the refused reopen leaves its request row" "1" "$(crun "SELECT COUNT(*) FROM guild_state WHERE key='reopen';")"
out="$(cancel requirement REQ-001 'req dropped')"
expect "the cancel of the requirement succeeds despite the stale reopen request" "REQ-001|cancelled" "$(printf '%s' "$out" | head -n 1)"
expect "the issue on the requirement is wontfix and closed by the cancel" "wontfix|cancel|REQ-001|REQ-001 was cancelled: req dropped" "$(st issue ISSUE-002)|$(closed_by ISSUE-002)"
expect "no reopen request names the issue any more" "0" "$(crun "SELECT COUNT(*) FROM guild_state WHERE key='reopen';")"
expect "G5, G8 and G9 are quiet" "" "$(breaches G5)$(breaches G8)$(breaches G9)"
# a plan cancel, with both stale rows for the two issues of different plans
scn
stale_close ISSUE-003 "$(hex '')"
stale_reopen ISSUE-003
out="$(cancel plan PLAN-001 'plan dropped')"
expect "a plan cancel succeeds with a stale blank close and a stale reopen request" "PLAN-001|cancelled" "$(printf '%s' "$out" | head -n 1)"
expect "the issue on the plan is closed by the cancel and both rows are gone" "wontfix|cancel|PLAN-001|0" "$(st issue ISSUE-003)|$(closed_by ISSUE-003 | cut -d'|' -f1,2)|$(nrows)"
# a goal cancel reaches the guards through two levels of cascade
scn
stale_close ISSUE-007 "$(hex '   ')"
out="$(cancel goal GOAL-001 'goal dropped')"
expect "a goal cancel succeeds with a stale blank close request" "GOAL-001|cancelled" "$(printf '%s' "$out" | head -n 1)"
expect "the issue is closed by the cancel, by the goal" "wontfix|cancel|GOAL-001" "$(st issue ISSUE-007)|$(closed_by ISSUE-007 | cut -d'|' -f1,2)"
# d: outside a cancel the guards fire as before, also for an issue filed on cancelled work
scn
cancel project PROJ-001 'scope dropped' > /dev/null
crun "INSERT INTO issue (id,project_id,requirement_id,plan_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-022','PROJ-001','REQ-001','PLAN-001','user','filed late','u','$T0','$T0');" > /dev/null
b="$(nevents)|$(statuses)"
out="$(closehex ISSUE-022 "$(hex '   ')")"
contains "on cancelled work, a blank-reason close by hand is still refused" "reason" "$out"
expect "and writes nothing" "$b" "$(nevents)|$(statuses)"
out="$(reopen ISSUE-022)"
contains "on cancelled work, a reopen of an open issue is still refused" "open" "$out"
expect "and the issue is still open, with no row left" "open|0" "$(st issue ISSUE-022)|$(nrows)"
out="$(closeby ISSUE-022 'filed after the cancel')"
expect "a close with a reason still works, and reads via hand" "ISSUE-022|wontfix" "$(printf '%s' "$out" | head -n 1)"
expect "its closed event reads hand with its own reason" "hand||filed after the cancel" "$(closed_by ISSUE-022)"

# ---- the G9 rules about the closed event -------------------------------------------------------
echo "== G9 and S4"
scn
cancel project PROJ-001 'scope dropped' > /dev/null
crun "INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES ('$T0','orchestrator','closed','issue','ISSUE-007','{\"from\":\"open\",\"via\":\"hand\"}');" > /dev/null
expect "a closed event written by hand with no move is named" "closed-event-without-move:issue ISSUE-007" "$(breaches G9)"
scn
cancel project PROJ-001 'scope dropped' > /dev/null
crun "INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES ('$T0','orchestrator','moved','issue','ISSUE-007','{\"from\":\"open\",\"to\":\"wontfix\"}');" > /dev/null
expect "a move to wontfix with no closed event after it is named (after the board's first closed event)" "wontfix-move-without-closed:ISSUE-007" "$(breaches G9)"
scn
crun "INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES ('$T0','orchestrator','moved','issue','ISSUE-007','{\"from\":\"open\",\"to\":\"wontfix\"}');" > /dev/null
expect "the same move on a board with no closed event yet is not held to the rule" "" "$(breaches G9)"
scn
cancel project PROJ-001 'scope dropped' > /dev/null
crun "INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES ('$T0','orchestrator','bogus','goal','GOAL-001','{}');" > /dev/null
expect "an unknown verb is still named" "event-verb:$(crun "SELECT MAX(id) FROM event;")" "$(breaches G9)"
# S4: a shift may not mark an issue wontfix, except what the board closed and a close with a reason on cancelled work
scn
crun "INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES ('$T0','orchestrator','started','shift','SHIFT-20260101T000000Z','{\"max_projects\":3,\"max_minutes\":120,\"branch\":\"b\"}');" > /dev/null
S4="$(crun "SELECT COALESCE(group_concat(x, ','), '') FROM (SELECT breach||':'||row_id AS x FROM ($(assertion S4)) ORDER BY x);")"
expect "S4 is quiet in an open shift with no issue move" "" "$S4"
crun "UPDATE issue SET status='wontfix' WHERE id='ISSUE-001';" > /dev/null
s4() { crun "SELECT COALESCE(group_concat(x, ','), '') FROM (SELECT breach||':'||row_id AS x FROM ($(assertion S4)) ORDER BY x);"; }
expect "S4 names a plain move to wontfix inside a shift" "shift-marked-wontfix:ISSUE-001" "$(s4)"
cancel project PROJ-001 'dropped in a shift' > /dev/null
expect "S4 does not name an issue the cancel closed, only the plain one" "shift-marked-wontfix:ISSUE-001" "$(s4)"
scn
crun "INSERT INTO event (ts,actor,verb,subject_type,subject_id,payload) VALUES ('$T0','orchestrator','started','shift','SHIFT-20260101T000000Z','{\"max_projects\":3,\"max_minutes\":120,\"branch\":\"b\"}');" > /dev/null
cancel project PROJ-001 'dropped in a shift' > /dev/null
expect "S4 is quiet for every issue the board closed in a shift" "" "$(s4)"
crun "INSERT INTO issue (id,project_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-030','PROJ-001','user','late','u','$T0','$T0');" > /dev/null
closeby ISSUE-030 'filed on cancelled work' > /dev/null
expect "S4 is quiet for a close with a reason on cancelled work" "" "$(s4)"
closeby ISSUE-007 'live work, not cancelled' > /dev/null
expect "S4 names a close with a reason on work that is not cancelled" "shift-marked-wontfix:ISSUE-007" "$(s4)"

# ---- the whole board stays healthy through all of it ----------------------------------------
echo "== every assertion, after a full life"
scn
cancel requirement REQ-002 'req dropped' > /dev/null
closeby ISSUE-001 'not needed' > /dev/null
reopen ISSUE-006 > /dev/null
cancel project PROJ-002 'draft dropped' > /dev/null
all=""
for g in G1 G2 G3 G4 G5 G6 G7 G8 G9 G10 G11; do all="$all$(breaches $g)"; done
expect "G1 to G11 print nothing on a board with cancels, a hand close and a reopen" "" "$all"
bad=""
for v in $(crun "SELECT name FROM sqlite_master WHERE type='view' ORDER BY name;"); do
  o="$(crun "SELECT * FROM $v;")"
  case "$o" in *"×"*|*rror*) bad="$bad $v" ;; esac
done
expect "every view runs without error on that board" "" "$bad"

# ---- the closed words of the docs match the board ---------------------------------------------
echo "== the docs say what the board does"
sqlpage="$(cat "$BOARD_SQL")"
contains "board-sql.md says a cancel closes the issues of the cancelled work" "A cancel closes the issues of the cancelled work (version 14)" "$sqlpage"
contains "board-sql.md says a reopen of work reopens no issue" "Reopening the work alone never reopens an issue" "$sqlpage"
absent "board-sql.md puts no status test in the close statement" "WHERE id = 'ISSUE-007' AND status" "$sqlpage"

echo
if [ "$fail" = 0 ]; then echo "ALL CHECKS HELD"; else echo "SOME CHECKS FAILED"; fi
exit "$fail"
