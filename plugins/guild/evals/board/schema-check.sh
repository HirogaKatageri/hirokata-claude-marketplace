#!/bin/bash
# Schema check: applies schema.sql to a scratch board, walks one project through the whole
# version 14 life (draft, proposed, approved, built, reviewed, documented), then tries to
# break each rule. Then it checks cancelled work (cancel, cascade, reopen, the live-child
# rule), the roll-up and the views over cancelled work, and the goal that closes by itself,
# each on its own scratch board. It also checks that the QA testing model of version 11 is
# gone. No model is involved and nothing is paid for. Exit 0 means every check held.
# Usage: schema-check.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SCHEMA="$(cd "$HERE/../.." && pwd)/schema.sql"
TURSO="${TURSO:-$HOME/.turso/tursodb}"
SCRATCH="$(mktemp -d)"
DB="$SCRATCH/guild.db"
TEMPLATE="$SCRATCH/template.db"
fail=0

run() { printf '%s\n' "PRAGMA foreign_keys = ON;" "$1" | "$TURSO" -q -m list "$DB" 2>&1; }
expect() { # name, expected, actual
  if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1"; echo "  want: $2"; echo "  got:  $3"; fail=1; fi
}
contains() { # name, needle, actual
  case "$3" in *"$2"*) echo "PASS $1" ;; *) echo "FAIL $1"; echo "  want to contain: $2"; echo "  got: $3"; fail=1 ;; esac
}

"$TURSO" -q "$DB" < "$SCHEMA" > /dev/null 2>&1
"$TURSO" -q "$TEMPLATE" < "$SCHEMA" > /dev/null 2>&1
"$TURSO" -q "$DB" < "$SCHEMA" 2>&1 | grep -qi error && { echo "FAIL schema applies twice"; fail=1; } || echo "PASS schema applies twice"
expect "version is 14" "14" "$(run "SELECT version FROM schema_version;")"

NOW="strftime('%Y-%m-%dT%H:%M:%SZ','now')"
run "
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-001','g','c',$NOW,$NOW);
INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-001','GOAL-001','p',$NOW,$NOW);
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-001','PROJ-001','r1',$NOW,$NOW);
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-002','PROJ-001','r2',$NOW,$NOW);
" > /dev/null

# ---- define
expect "draft project with plan-less requirements is not proposable" "" "$(run "SELECT id FROM v_projects_to_propose;")"
expect "requirements without plans listed" "REQ-001|REQ-002" "$(run "SELECT group_concat(id,'|') FROM v_requirements_without_plans;")"
run "
INSERT INTO plan (id,requirement_id,title,files,created_at,updated_at) VALUES ('PLAN-001','REQ-001','a','[\"a.ts\"]',$NOW,$NOW);
INSERT INTO plan (id,requirement_id,title,files,created_at,updated_at) VALUES ('PLAN-002','REQ-002','b','[\"b.ts\"]',$NOW,$NOW);
INSERT INTO plan_dependency (plan_id,depends_on) VALUES ('PLAN-002','PLAN-001');
" > /dev/null
expect "plans without capabilities hold the project back" "PLAN-001|PLAN-002" "$(run "SELECT group_concat(id,'|') FROM v_plans_without_capabilities;")"
run "INSERT INTO plan_capability VALUES ('PLAN-001','svelte'); INSERT INTO plan_capability VALUES ('PLAN-002','svelte');" > /dev/null
expect "fully written draft is proposable" "PROJ-001|2|2" "$(run "SELECT id||'|'||requirements||'|'||plans FROM v_projects_to_propose;")"

# ---- rules that must refuse
contains "a plan cannot start in a draft project" "not approved" "$(run "UPDATE plan SET status='in-progress' WHERE id='PLAN-001';")"
contains "a project cannot be approved without who and when" "CHECK" "$(run "UPDATE project SET status='approved' WHERE id='PROJ-001';")"

# ---- propose and approve
run "UPDATE project SET status='proposed' WHERE id='PROJ-001';" > /dev/null
expect "proposed project is listed for the user" "PROJ-001|0" "$(run "SELECT id||'|'||stop_issues FROM v_projects_proposed;")"
contains "a plan cannot start in a proposed project" "not approved" "$(run "UPDATE plan SET status='in-progress' WHERE id='PLAN-001';")"
run "UPDATE project SET status='approved', approved_by='user', approved_at=$NOW WHERE id='PROJ-001';" > /dev/null
expect "approval writes an approved event by the approver" "user" "$(run "SELECT actor FROM event WHERE verb='approved' AND subject_id='PROJ-001';")"
expect "approved project is ready" "PROJ-001" "$(run "SELECT id FROM v_projects_ready;")"
expect "only the plan with no dependency is ready" "PLAN-001" "$(run "SELECT id FROM v_plans_ready;")"
expect "the other plan is blocked on it" "PLAN-002|plan-deps:PLAN-001" "$(run "SELECT id||'|'||wait FROM v_plans_blocked;")"
expect "plan needs are listed" "svelte" "$(run "SELECT needs FROM v_plans_ready;")"

# ---- build and roll-up
run "UPDATE project SET shape='single' WHERE id='PROJ-001';
UPDATE plan SET status='in-progress', claimed_by='developer-svelte', started_at=$NOW WHERE id='PLAN-001';" > /dev/null
expect "a plan starting rolls the project and goal to in-progress" "in-progress|in-progress|in-progress" \
  "$(run "SELECT (SELECT status FROM requirement WHERE id='REQ-001')||'|'||(SELECT status FROM project WHERE id='PROJ-001')||'|'||(SELECT status FROM goal WHERE id='GOAL-001');")"
expect "running plan is listed" "PLAN-001" "$(run "SELECT id FROM v_plans_running;")"
run "UPDATE plan SET status='done' WHERE id='PLAN-001';" > /dev/null
expect "last plan done closes its requirement" "done" "$(run "SELECT status FROM requirement WHERE id='REQ-001';")"
expect "project is not done yet" "in-progress" "$(run "SELECT status FROM project WHERE id='PROJ-001';")"
expect "dependent plan becomes ready" "PLAN-002" "$(run "SELECT id FROM v_plans_ready;")"

# ---- a failed plan
run "UPDATE plan SET status='in-progress', claimed_by='developer-svelte' WHERE id='PLAN-002';
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,title,found_by,created_at,updated_at)
 VALUES ('ISSUE-001','PROJ-001','REQ-002','PLAN-002','execution','failed','developer-svelte',$NOW,$NOW);" > /dev/null
expect "failed plan is stuck, not running" "PLAN-002" "$(run "SELECT id FROM v_plans_stuck;")"
expect "stuck plan not in running" "" "$(run "SELECT id FROM v_plans_running;")"
run "UPDATE issue SET status='done', fix_ref='retried' WHERE id='ISSUE-001'; UPDATE plan SET status='done' WHERE id='PLAN-002';" > /dev/null
expect "last requirement done closes the project" "done" "$(run "SELECT status FROM project WHERE id='PROJ-001';")"

# ---- review
expect "done project waits for review" "PROJ-001|0" "$(run "SELECT id||'|'||review_rounds FROM v_projects_to_review;")"
contains "the builder cannot review its own project" "built a plan" "$(run "UPDATE project SET reviewed_by='developer-svelte', reviewed_at=$NOW WHERE id='PROJ-001';")"
expect "refused review left no mark" "" "$(run "SELECT reviewed_by FROM project WHERE id='PROJ-001';")"
contains "a review names its reviewer" "CHECK" "$(run "UPDATE project SET reviewed_at=$NOW WHERE id='PROJ-001';")"
run "INSERT INTO issue (id,project_id,requirement_id,plan_id,source,severity,title,found_by,created_at,updated_at)
 VALUES ('ISSUE-002','PROJ-001','REQ-001','PLAN-001','review','major','bug','reviewer',$NOW,$NOW);
UPDATE project SET reviewed_by='reviewer', reviewed_at=$NOW, review_rounds=1 WHERE id='PROJ-001';" > /dev/null
expect "issue needs a fix plan" "ISSUE-002" "$(run "SELECT id FROM v_issues_without_fix;")"
expect "review event names the reviewer" "reviewer" "$(run "SELECT json_extract(payload,'\$.reviewer') FROM event WHERE verb='reviewed';")"

# ---- fixes need no new approval: reopen, fix plan, run, close, review again
run "INSERT INTO plan (id,requirement_id,kind,title,created_at,updated_at) VALUES ('PLAN-003','REQ-001','fix','fix',$NOW,$NOW);
INSERT INTO plan_capability VALUES ('PLAN-003','svelte');
UPDATE issue SET fix_plan_id='PLAN-003', status='in-progress' WHERE id='ISSUE-002';
UPDATE requirement SET status='open' WHERE id='REQ-001';
UPDATE project SET status='approved', reviewed_at=NULL, reviewed_by=NULL, documented_at=NULL WHERE id='PROJ-001';" > /dev/null
expect "fix plan is ready with no new approval" "PLAN-003" "$(run "SELECT id FROM v_plans_ready;")"
run "UPDATE plan SET status='in-progress', claimed_by='developer-svelte' WHERE id='PLAN-003'; UPDATE plan SET status='done' WHERE id='PLAN-003';
UPDATE issue SET status='done' WHERE id='ISSUE-002';" > /dev/null
expect "project done again after the fix" "done" "$(run "SELECT status FROM project WHERE id='PROJ-001';")"
expect "waits for the second review" "PROJ-001|1" "$(run "SELECT id||'|'||review_rounds FROM v_projects_to_review;")"
run "UPDATE project SET reviewed_by='reviewer', reviewed_at=$NOW, review_rounds=2 WHERE id='PROJ-001';" > /dev/null

# ---- document and goal
contains "documentation needs a review first" "CHECK" "$(run "INSERT INTO project (id,goal_id,title,documented_at,created_at,updated_at) VALUES ('PROJ-009','GOAL-001','x',$NOW,$NOW,$NOW);")"
expect "reviewed project waits for the librarian" "PROJ-001" "$(run "SELECT id FROM v_projects_to_document;")"
expect "goal not complete before documentation" "" "$(run "SELECT id FROM v_goals_complete;")"
expect "goal still open before documentation" "in-progress" "$(run "SELECT status FROM goal WHERE id='GOAL-001';")"
run "UPDATE project SET documented_at=$NOW WHERE id='PROJ-001';" > /dev/null
expect "goal closes by itself once its project is documented" "done" "$(run "SELECT status FROM goal WHERE id='GOAL-001';")"
expect "a goal the board closed leaves v_goals_complete" "" "$(run "SELECT id FROM v_goals_complete;")"

# ---- a requirement stop
run "
INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-002','GOAL-001','q','approved','user',$NOW,$NOW,$NOW);
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-003','PROJ-002','r3',$NOW,$NOW);
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-004','REQ-003','c',$NOW,$NOW);
INSERT INTO plan_capability VALUES ('PLAN-004','rust');
UPDATE plan SET status='in-progress', claimed_by='developer' WHERE id='PLAN-004';
" > /dev/null
contains "a requirement issue must name the requirement" "CHECK" "$(run "INSERT INTO issue (id,project_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-010','PROJ-002','requirement','x','developer',$NOW,$NOW);")"
run "INSERT INTO issue (id,project_id,requirement_id,plan_id,source,severity,title,found_by,created_at,updated_at)
 VALUES ('ISSUE-011','PROJ-002','REQ-003','PLAN-004','requirement','critical','wrong','developer',$NOW,$NOW);
UPDATE plan SET status='open', claimed_by=NULL WHERE id='PLAN-004';
UPDATE project SET status='proposed' WHERE id='PROJ-002';" > /dev/null
expect "stopped project is proposed again with its stop issue" "PROJ-002|1" "$(run "SELECT id||'|'||stop_issues FROM v_projects_proposed;")"
expect "a stop writes a stopped event" "1" "$(run "SELECT COUNT(*) FROM event WHERE verb='stopped' AND subject_id='PROJ-002';")"
expect "a requirement issue needs no fix plan" "" "$(run "SELECT id FROM v_issues_without_fix WHERE id='ISSUE-011';")"
expect "no plan is out of turn after a clean stop" "" "$(run "SELECT plan_id FROM v_plans_out_of_turn;")"
run "UPDATE plan SET status='in-progress' WHERE id='PLAN-004';" > /dev/null
expect "nothing ran while proposed" "open" "$(run "SELECT status FROM plan WHERE id='PLAN-004';")"

# ---- the views that must stay empty, with a fault injected
expect "no mismatch, no review conflict, no plan out of turn" "" "$(run "SELECT id FROM v_issue_mismatch UNION ALL SELECT project_id FROM v_review_conflicts UNION ALL SELECT plan_id FROM v_plans_out_of_turn;")"
run "UPDATE plan SET claimed_by='reviewer' WHERE id='PLAN-001';" > /dev/null
expect "a review conflict is seen when claimed_by is rewritten" "PROJ-001" "$(run "SELECT project_id FROM v_review_conflicts;")"
run "UPDATE plan SET claimed_by='developer-svelte' WHERE id='PLAN-001';" > /dev/null
run "INSERT INTO issue (id,project_id,requirement_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-012','PROJ-001','REQ-003','user','x','user',$NOW,$NOW);" > /dev/null
expect "issue under the wrong project is seen" "ISSUE-012" "$(run "SELECT id FROM v_issue_mismatch;")"
contains "a plan cannot be finished in a proposed project either" "not approved" "$(run "UPDATE plan SET status='done' WHERE id='PLAN-004';")"

# ---- the old pieces are gone
expect "version 10 tables are gone" "" "$(run "SELECT name FROM sqlite_master WHERE name IN ('goal_dependency','requirement_dependency','v_plans_pending_approval');")"
expect "plan has no approval column" "0" "$(run "SELECT COUNT(*) FROM pragma_table_info('plan') WHERE name IN ('approval','approved_by','agent');")"

# ---- the testing model of version 11 is gone
expect "no testing table, view or trigger" "" "$(run "SELECT name FROM sqlite_master WHERE name IN ('coverage','inspection','inspection_coverage','v_coverage_due','trg_coverage_inspected','trg_inspection_moved');")"
expect "no object mentions coverage or inspection" "" "$(run "SELECT name FROM sqlite_master WHERE sql LIKE '%coverage%' OR sql LIKE '%inspection%';")"
contains "an issue from a QA pass is refused" "CHECK" "$(run "INSERT INTO issue (id,project_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-020','PROJ-001','qa','x','tester',$NOW,$NOW);")"
n=20
for src in review execution discovered requirement user; do
  n=$((n + 1))
  run "INSERT INTO issue (id,project_id,requirement_id,plan_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-0$n','PROJ-001','REQ-001','PLAN-001','$src','x','tester',$NOW,$NOW);" > /dev/null
  expect "an issue with source $src is accepted" "1" "$(run "SELECT COUNT(*) FROM issue WHERE id='ISSUE-0$n';")"
done
expect "v_brief has no coverage_due row" "0" "$(run "SELECT COUNT(*) FROM v_brief WHERE fact = 'coverage_due';")"
expect "v_brief numbering runs 1 to 27 with no gap" "27|1|27" "$(run "SELECT COUNT(*)||'|'||MIN(ord)||'|'||MAX(ord) FROM v_brief;")"
expect "v_brief has no empty value" "0" "$(run "SELECT COUNT(*) FROM v_brief WHERE value IS NULL;")"
bad=""
for v in $(run "SELECT name FROM sqlite_master WHERE type = 'view' ORDER BY name;"); do
  out="$(run "SELECT * FROM $v;")"
  case "$out" in *"×"*|*rror*) bad="$bad $v" ;; esac
done
expect "every view runs without error" "" "$bad"

# =====================================================================================
# CANCELLED WORK (schema 13, kept in 14): cancel, cascade, reopen, the live-child rule
# Every case runs on its own copy of an empty board, seeded the same way, so one case never
# leaks into the next. `crun` writes to the case board. `cancel` writes the reason to
# guild_state key cancel and then sets the status, as board-sql.md says.
# =====================================================================================
T0="2026-01-01T00:00:00Z"
SEED="
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-001','g','c','$T0','$T0');
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-002','g2','c','$T0','$T0');
INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-001','GOAL-001','p1','approved','user','$T0','$T0','$T0');
INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-002','GOAL-001','p2 draft','$T0','$T0');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-001','PROJ-001','r1','$T0','$T0');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-002','PROJ-001','r2','$T0','$T0');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-003','PROJ-002','r3','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-001','REQ-001','running','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-002','REQ-001','finished','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-003','REQ-002','open','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-004','REQ-003','in a draft project','$T0','$T0');
UPDATE plan SET status='in-progress', claimed_by='dev', started_at='$T0' WHERE id='PLAN-001';
UPDATE plan SET status='in-progress', claimed_by='dev', started_at='$T0' WHERE id='PLAN-002';
UPDATE plan SET status='done', finished_at='$T0' WHERE id='PLAN-002';
UPDATE guild_state SET value='tester' WHERE key='actor';
"
scn() { CDB="$SCRATCH/case-$RANDOM.db"; cp "$TEMPLATE" "$CDB"; crun "$SEED" > /dev/null; }
crun() { printf '%s\n' "PRAGMA foreign_keys = ON;" "$1" | "$TURSO" -q -m list "$CDB" 2>&1; }
cancelhex() { # table id hex-of-reason
  crun "INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','$2','reason',CAST(x'$3' AS TEXT)));
UPDATE $1 SET status='cancelled' WHERE id='$2' RETURNING id;"
}
cancel() { cancelhex "$1" "$2" "$(printf '%s' "$3" | xxd -p | tr -d '\n')"; }
ev() { crun "SELECT $2 FROM event WHERE subject_type='$1' AND $3 ORDER BY id;"; }
st() { crun "SELECT status FROM $1 WHERE id='$2';"; }
longreason() { python3 -I -c "print('x' * $1, end='')"; }
DOC="$(cd "$HERE/../.." && pwd)/docs/expectations.md"
# assertion ID: the first SQL block of that section of expectations.md, without the last `;`, so
# the check runs the text of the doc and not a copy of it
assertion() { awk -v id="$1" '$0 ~ "^### " id " " {f=1; next} f && /^```sql$/ && !c {c=1; next} c && /^```$/ {exit} c {print}' "$DOC" | sed '$ s/;[[:space:]]*$//'; }
# breaches ID: the breach name and row id of every row that assertion returns, sorted, in one line
breaches() { crun "SELECT COALESCE(group_concat(x, ','), '') FROM (SELECT breach||':'||row_id AS x FROM ($(assertion "$1")) ORDER BY x);"; }

# ---- cancel each level with a reason, one event with reason, from, by (actor) ----
scn
expect "cancel a plan with a reason" "PLAN-003" "$(cancel plan PLAN-003 'no longer needed')"
expect "the plan is cancelled" "cancelled" "$(st plan PLAN-003)"
expect "the cancelled event keeps reason and from" "no longer needed|open|tester" \
  "$(ev plan "json_extract(payload,'\$.reason')||'|'||json_extract(payload,'\$.from')||'|'||actor" "subject_id='PLAN-003' AND verb='cancelled'")"
expect "exactly one cancelled event" "1" "$(ev plan "COUNT(*)" "subject_id='PLAN-003' AND verb='cancelled'")"
expect "the moved event comes before the cancelled event" "moved,cancelled" \
  "$(crun "SELECT group_concat(verb, ',') FROM (SELECT verb FROM event WHERE subject_id='PLAN-003' AND verb IN ('moved','cancelled') ORDER BY id);")"
expect "the plan keeps no cascade note" "{}" "$(ev plan "json_extract(payload,'\$.cascaded')" "subject_id='PLAN-003' AND verb='cancelled'")"
expect "the cancel key is gone after the call" "0" "$(crun "SELECT COUNT(*) FROM guild_state WHERE key='cancel';")"
contains "after a cancel that happened, a second cancel with no new reason is refused" "cancel needs a reason" "$(crun "UPDATE plan SET status='cancelled' WHERE id='PLAN-001';")"
expect "the refused cancel left the plan running" "in-progress" "$(st plan PLAN-001)"

scn
expect "cancel a requirement" "REQ-002" "$(cancel requirement REQ-002 'dropped')"
expect "a requirement cancel cancels its open plan" "cancelled" "$(st plan PLAN-003)"
expect "the requirement event counts the plan" "{\"plans\":1}" "$(ev requirement "json_extract(payload,'\$.cascaded')" "subject_id='REQ-002' AND verb='cancelled'")"
expect "the plan event names the row that was cancelled directly" "REQ-002" "$(ev plan "json_extract(payload,'\$.by')" "subject_id='PLAN-003' AND verb='cancelled'")"
expect "the plan event keeps the reason of the cascade" "dropped" "$(ev plan "json_extract(payload,'\$.reason')" "subject_id='PLAN-003' AND verb='cancelled'")"
scn
expect "cancel a project" "PROJ-002" "$(cancel project PROJ-002 'not wanted')"
expect "a draft project cancel cascades to its requirement and plan" "cancelled|cancelled" "$(crun "SELECT (SELECT status FROM requirement WHERE id='REQ-003')||'|'||(SELECT status FROM plan WHERE id='PLAN-004');")"
expect "a project with no approval can be cancelled" "" "$(crun "SELECT approved_by FROM project WHERE id='PROJ-002';")"
expect "the project event counts what went with it" "{\"requirements\":1,\"plans\":1}" "$(ev project "json_extract(payload,'\$.cascaded')" "subject_id='PROJ-002' AND verb='cancelled'")"
scn
expect "cancel a goal" "GOAL-002" "$(cancel goal GOAL-002 'abandoned')"
expect "the goal is cancelled" "cancelled" "$(st goal GOAL-002)"

# ---- a reason of 1 to 500 characters, no NUL ----
scn
contains "a blank reason is refused" "cancel needs a reason" "$(cancel plan PLAN-003 '   ')"
contains "a missing reason is refused" "cancel needs a reason" "$(crun "UPDATE plan SET status='cancelled' WHERE id='PLAN-003';")"
contains "an empty reason is refused" "cancel needs a reason" "$(cancelhex plan PLAN-003 '')"
contains "a reason for another row is refused" "cancel needs a reason" "$(crun "INSERT OR REPLACE INTO guild_state (key,value) VALUES ('cancel', json_object('key','PLAN-001','reason','why'));
UPDATE plan SET status='cancelled' WHERE id='PLAN-003';")"
contains "a NUL character in the reason is refused" "cancel needs a reason" "$(cancelhex plan PLAN-003 '610062')"
contains "501 characters are refused" "cancel needs a reason" "$(cancel plan PLAN-003 "$(longreason 501)")"
expect "nothing changed after the refusals" "open" "$(st plan PLAN-003)"
expect "500 characters are accepted" "PLAN-003" "$(cancel plan PLAN-003 "$(longreason 500)")"
scn
# the whitespace of JavaScript trim(): no-break space, the Unicode spaces and the byte order mark count as blank
scn
contains "a reason of one no-break space is refused" "cancel needs a reason" "$(cancelhex plan PLAN-003 'c2a0')"
contains "a reason of an ideographic space and a narrow no-break space is refused" "cancel needs a reason" "$(cancelhex plan PLAN-003 'e38080e280af')"
contains "a reason of a byte order mark and a line separator is refused" "cancel needs a reason" "$(cancelhex plan PLAN-003 'efbbbfe280a8')"
expect "nothing changed after the Unicode-space refusals" "open" "$(st plan PLAN-003)"
expect "a reason between two no-break spaces is accepted" "PLAN-003" "$(cancelhex plan PLAN-003 'c2a06f6bc2a0')"
expect "and its event reason is exactly ok" "ok" "$(ev plan "json_extract(payload,'\$.reason')" "subject_id='PLAN-003' AND verb='cancelled'")"
scn
expect "a zero width space (not trimmed by JavaScript) alone is a reason" "PLAN-003" "$(cancelhex plan PLAN-003 'e2808b')"
expect "the zero width space is kept as written" "8203" "$(crun "SELECT unicode(json_extract(payload,'\$.reason')) FROM event WHERE subject_id='PLAN-003' AND verb='cancelled';")"
scn
expect "the reason is stored trimmed" "padded" "$(cancel plan PLAN-003 '  padded  ' >/dev/null; ev plan "json_extract(payload,'\$.reason')" "subject_id='PLAN-003' AND verb='cancelled'")"
scn
expect "a text with a pipe and a quote is kept as written" "a|b \"c\" it's" "$(cancel plan PLAN-003 "a|b \"c\" it's" >/dev/null; ev plan "json_extract(payload,'\$.reason')" "subject_id='PLAN-003' AND verb='cancelled'")"

# ---- a refused cancel leaves its reason behind: the caller deletes it ----
scn
contains "a cancel of a done plan is refused" "done plan cannot be cancelled" "$(cancel plan PLAN-002 'old reason')"
expect "the refused cancel left its reason behind" "1" "$(crun "SELECT COUNT(*) FROM guild_state WHERE key='cancel';")"
expect "the recipe's delete removes it" "0" "$(crun "DELETE FROM guild_state WHERE key='cancel'; SELECT COUNT(*) FROM guild_state WHERE key='cancel';")"
contains "a later cancel with no new reason is refused" "cancel needs a reason" "$(crun "UPDATE plan SET status='cancelled' WHERE id='PLAN-003';")"
expect "the live plan was not cancelled" "open" "$(st plan PLAN-003)"
scn
cancel plan PLAN-002 'old reason' > /dev/null
expect "a guarded cancel that changes no row leaves its reason behind too" "0|1" "$(crun "UPDATE plan SET status='cancelled' WHERE id='PLAN-002' AND status NOT IN ('done','cancelled') RETURNING id;" | wc -l)|$(crun "SELECT COUNT(*) FROM guild_state WHERE key='cancel';")"

# ---- done and cancelled rows cannot be cancelled ----
scn
contains "a done plan cannot be cancelled" "done plan cannot be cancelled" "$(cancel plan PLAN-002 'x')"
cancel plan PLAN-003 'first' > /dev/null
contains "a cancelled plan cannot be cancelled again" "already cancelled" "$(cancel plan PLAN-003 'again')"
scn
crun "UPDATE goal SET status='done' WHERE id='GOAL-002';" > /dev/null
contains "a done goal cannot be cancelled" "done goal cannot be cancelled" "$(cancel goal GOAL-002 'x')"

# ---- cascade: a done child stays done, a running plan keeps its claim ----
scn
cancel goal GOAL-001 'drop the whole goal' > /dev/null
expect "the cascade reaches every live row" "cancelled|cancelled|cancelled|cancelled|cancelled|cancelled|cancelled" \
  "$(crun "SELECT (SELECT status FROM goal WHERE id='GOAL-001')||'|'||(SELECT status FROM project WHERE id='PROJ-001')||'|'||(SELECT status FROM project WHERE id='PROJ-002')||'|'||(SELECT status FROM requirement WHERE id='REQ-001')||'|'||(SELECT status FROM requirement WHERE id='REQ-002')||'|'||(SELECT status FROM requirement WHERE id='REQ-003')||'|'||(SELECT status FROM plan WHERE id='PLAN-001');")"
expect "a done plan stays done" "done" "$(st plan PLAN-002)"
expect "a running plan is cancelled and keeps its claim" "cancelled|dev|$T0" "$(crun "SELECT status||'|'||claimed_by||'|'||started_at FROM plan WHERE id='PLAN-001';")"
expect "the goal event counts the cascade by level" "{\"projects\":2,\"requirements\":3,\"plans\":3}" "$(ev goal "json_extract(payload,'\$.cascaded')" "subject_id='GOAL-001' AND verb='cancelled'")"
expect "a cascaded row has by and no cascaded note" "GOAL-001|" "$(ev project "json_extract(payload,'\$.by')||'|'||COALESCE(json_extract(payload,'\$.cascaded'),'')" "subject_id='PROJ-001' AND verb='cancelled'")"
expect "every cancelled row has one cancelled event" "9" "$(crun "SELECT COUNT(*) FROM event WHERE verb='cancelled';")"
expect "every cancelled event follows its moved event" "0" \
  "$(crun "SELECT COUNT(*) FROM event c WHERE c.verb='cancelled' AND NOT EXISTS (SELECT 1 FROM event m WHERE m.verb='moved' AND m.subject_type=c.subject_type AND m.subject_id=c.subject_id AND json_extract(m.payload,'\$.to')='cancelled' AND m.id < c.id);")"
scn
cancel project PROJ-001 'drop the project' > /dev/null
expect "a project cancel leaves its goal alone" "in-progress" "$(st goal GOAL-001)"
expect "the other project is untouched" "draft" "$(st project PROJ-002)"
scn
cancel plan PLAN-004 'a plan of a draft project may be cancelled' > /dev/null
expect "a plan of an unapproved project is cancelled" "cancelled" "$(st plan PLAN-004)"
scn
expect "a running plan can be cancelled" "PLAN-001" "$(cancel plan PLAN-001 'stop it')"
expect "its claim stays on the row" "dev" "$(crun "SELECT claimed_by FROM plan WHERE id='PLAN-001';")"

# ---- reopen ----
scn
crun "UPDATE plan SET status='in-progress', claimed_by='dev', started_at='$T0' WHERE id='PLAN-003';" > /dev/null
cancel plan PLAN-003 'x' > /dev/null
expect "a cancelled plan reopens to open and loses its claim" "open||" "$(crun "UPDATE plan SET status='open' WHERE id='PLAN-003' RETURNING status||'|'||COALESCE(claimed_by,'')||'|'||COALESCE(started_at,'');")"
scn
cancel plan PLAN-001 'x' > /dev/null
contains "a cancelled plan moves only to open" "cancelled plan moves only to open" "$(crun "UPDATE plan SET status='in-progress' WHERE id='PLAN-001';")"
contains "a cancelled plan cannot be done" "moves only to open" "$(crun "UPDATE plan SET status='done' WHERE id='PLAN-001';")"
scn
cancel requirement REQ-002 'x' > /dev/null
contains "a plan cannot be reopened under a cancelled requirement" "REQ-002 is cancelled, reopen the requirement first" "$(crun "UPDATE plan SET status='open' WHERE id='PLAN-003';")"
expect "a requirement reopens to open" "open" "$(crun "UPDATE requirement SET status='open' WHERE id='REQ-002' RETURNING status;")"
expect "its plan stays cancelled until reopened" "cancelled" "$(st plan PLAN-003)"
expect "then the plan reopens" "open" "$(crun "UPDATE plan SET status='open' WHERE id='PLAN-003' RETURNING status;")"
scn
cancel requirement REQ-001 'x' > /dev/null
contains "a cancelled requirement moves only to open" "moves only to open" "$(crun "UPDATE requirement SET status='in-progress' WHERE id='REQ-001';")"
scn
crun "UPDATE project SET reviewed_by='rev', reviewed_at='$T0', documented_at='$T0', status='in-progress' WHERE id='PROJ-001';" > /dev/null
cancel project PROJ-001 'x' > /dev/null
expect "a cancelled project reopens to draft with approval, review and documentation cleared" "draft|||||" \
  "$(crun "UPDATE project SET status='draft' WHERE id='PROJ-001' RETURNING status||'|'||COALESCE(approved_by,'')||'|'||COALESCE(approved_at,'')||'|'||COALESCE(reviewed_by,'')||'|'||COALESCE(reviewed_at,'')||'|'||COALESCE(documented_at,'');")"
expect "its requirements stay cancelled until each is reopened" "cancelled" "$(st requirement REQ-001)"
scn
cancel project PROJ-001 'x' > /dev/null
contains "a cancelled project moves only to draft" "moves only to draft" "$(crun "UPDATE project SET status='approved' WHERE id='PROJ-001';")"
contains "a cancelled project cannot be proposed" "moves only to draft" "$(crun "UPDATE project SET status='proposed' WHERE id='PROJ-001';")"
scn
cancel goal GOAL-001 'x' > /dev/null
contains "a project cannot be reopened under a cancelled goal" "GOAL-001 is cancelled, reopen the goal first" "$(crun "UPDATE project SET status='draft' WHERE id='PROJ-001';")"
expect "a goal reopens to open" "open" "$(crun "UPDATE goal SET status='open' WHERE id='GOAL-001' RETURNING status;")"
expect "a goal reopen reopens nothing below" "cancelled" "$(st project PROJ-001)"
expect "a goal reopen writes the ordinary moved event" "cancelled -> open" "$(crun "SELECT phrase FROM v_recent_activity WHERE subject_id='GOAL-001' AND verb='moved' ORDER BY id DESC LIMIT 1;")"
contains "a cancelled goal moves only to open" "moves only to open" "$(cancel goal GOAL-002 'x' >/dev/null; crun "UPDATE goal SET status='in-progress' WHERE id='GOAL-002';")"
scn
crun "INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-003','GOAL-001','p3 done','done','user','$T0','$T0','$T0');" > /dev/null
cancel goal GOAL-001 'x' > /dev/null
expect "a done project stays done under a cancelled goal" "done" "$(st project PROJ-003)"
expect "a goal with a done project reopens to in-progress" "in-progress" \
  "$(crun "UPDATE goal SET status='open' WHERE id='GOAL-001'; SELECT status FROM goal WHERE id='GOAL-001';")"
scn
crun "UPDATE goal SET status='done' WHERE id='GOAL-002';" > /dev/null
expect "a done goal reopens to open" "open" "$(crun "UPDATE goal SET status='open' WHERE id='GOAL-002' RETURNING status;")"
scn
crun "UPDATE plan SET status='in-progress', claimed_by='dev' WHERE id='PLAN-003';" > /dev/null
contains "a goal in progress cannot move back to open" "cannot move back to open" "$(crun "UPDATE goal SET status='open' WHERE id='GOAL-001';")"
expect "the goal is still in progress" "in-progress" "$(st goal GOAL-001)"
expect "an open goal set to open is a no-op" "open" "$(crun "UPDATE goal SET status='open' WHERE id='GOAL-002' RETURNING status;")"

# ---- a done plan of a project that was approved before is not out of turn after a reopen ----
# PROJ-002 is approved by the board (so it has an `approved` event), builds PLAN-004 to done while
# REQ-010 keeps the project running, and is then cancelled and reopened, or stopped and sent back.
APPROVED2="UPDATE project SET status='proposed' WHERE id='PROJ-002';
UPDATE project SET status='approved', approved_by='user', approved_at='$T0', shape='single' WHERE id='PROJ-002';
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-010','PROJ-002','r10','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-010','REQ-010','open one','$T0','$T0');
UPDATE plan SET status='in-progress', claimed_by='dev', started_at='$T0' WHERE id='PLAN-004';
UPDATE plan SET status='done', finished_at='$T0' WHERE id='PLAN-004';"
scn
crun "$APPROVED2" > /dev/null
expect "an approved project with a done plan is running" "in-progress|done" "$(crun "SELECT (SELECT status FROM project WHERE id='PROJ-002')||'|'||(SELECT status FROM plan WHERE id='PLAN-004');")"
cancel project PROJ-002 'dropped for now' > /dev/null
crun "UPDATE project SET status='draft' WHERE id='PROJ-002';" > /dev/null
expect "a reopened project is a draft with its done plan" "draft|done|" "$(crun "SELECT (SELECT status FROM project WHERE id='PROJ-002')||'|'||(SELECT status FROM plan WHERE id='PLAN-004')||'|'||COALESCE((SELECT approved_at FROM project WHERE id='PROJ-002'),'');")"
expect "without the exemption the done plan would be listed" "PLAN-004" "$(crun "SELECT pl.id FROM plan pl JOIN requirement r ON r.id = pl.requirement_id JOIN project p ON p.id = r.project_id WHERE p.status = 'draft' AND pl.status NOT IN ('open', 'cancelled');")"
expect "ISSUE-002: the done plan of a reopened project is not out of turn" "" "$(crun "SELECT plan_id FROM v_plans_out_of_turn;")"
expect "ISSUE-002: and G6 fires nothing for it" "" "$(breaches G6)"
# the real fault still fires: a plan written by hand past open in this reopened project
crun "INSERT INTO plan (id,requirement_id,title,status,claimed_by,started_at,created_at,updated_at) VALUES ('PLAN-011','REQ-003','by hand','in-progress','dev','$T0','$T0','$T0');" > /dev/null
expect "a running plan of a reopened project is still out of turn" "PLAN-011" "$(crun "SELECT plan_id FROM v_plans_out_of_turn;")"
expect "and G6 fires both breaches for it" "plan-moved-in-unapproved-project:PLAN-011,plan-out-of-turn:PLAN-011" "$(breaches G6)"
scn
crun "$APPROVED2
UPDATE plan SET status='in-progress', claimed_by='dev', started_at='$T0' WHERE id='PLAN-010';
UPDATE plan SET status='open', claimed_by=NULL, started_at=NULL WHERE id='PLAN-010';
UPDATE project SET status='proposed' WHERE id='PROJ-002';" > /dev/null
expect "a stopped project is proposed and its done plan stays done" "proposed|done" "$(crun "SELECT (SELECT status FROM project WHERE id='PROJ-002')||'|'||(SELECT status FROM plan WHERE id='PLAN-004');")"
expect "a stopped project has no plan out of turn and G6 is quiet" "|" "$(crun "SELECT COALESCE((SELECT group_concat(plan_id) FROM v_plans_out_of_turn),'');")|$(breaches G6)"
crun "UPDATE project SET status='draft' WHERE id='PROJ-002';" > /dev/null
expect "a stopped project sent back to draft has no plan out of turn" "" "$(crun "SELECT plan_id FROM v_plans_out_of_turn;")"
expect "and G6 is quiet for it" "" "$(breaches G6)"
# a project nobody approved: a plan written straight to done or in-progress still fires
scn
crun "INSERT INTO plan (id,requirement_id,title,status,claimed_by,started_at,finished_at,created_at,updated_at) VALUES ('PLAN-012','REQ-003','done by hand','done','dev','$T0','$T0','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,status,claimed_by,started_at,created_at,updated_at) VALUES ('PLAN-013','REQ-003','running by hand','in-progress','dev','$T0','$T0','$T0');" > /dev/null
expect "a project nobody approved lists both plans" "PLAN-012|PLAN-013" "$(crun "SELECT group_concat(plan_id,'|') FROM (SELECT plan_id FROM v_plans_out_of_turn ORDER BY plan_id);")"
expect "G6 fires both breaches for both plans" "plan-moved-in-unapproved-project:PLAN-012,plan-moved-in-unapproved-project:PLAN-013,plan-out-of-turn:PLAN-012,plan-out-of-turn:PLAN-013" "$(breaches G6)"

# ---- a cancelled parent takes no live child; done and cancelled children may sit there ----
scn
cancel goal GOAL-002 'x' > /dev/null
contains "a live project cannot be created under a cancelled goal" "GOAL-002 is cancelled, reopen the goal first" "$(crun "INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-009','GOAL-002','x','$T0','$T0');")"
contains "a live project cannot be moved under a cancelled goal" "is cancelled" "$(crun "UPDATE project SET goal_id='GOAL-002' WHERE id='PROJ-002';")"
expect "a project that is cancelled may be created under a cancelled goal" "PROJ-008" "$(crun "INSERT INTO project (id,goal_id,title,status,created_at,updated_at) VALUES ('PROJ-008','GOAL-002','x','cancelled','$T0','$T0') RETURNING id;")"
expect "validate catches a project inserted as cancelled (G9 cancelled-no-event)" "PROJ-008" "$(crun "SELECT COALESCE(group_concat(row_id, ','), '') FROM (SELECT row_id FROM ($(assertion G9)) WHERE breach = 'cancelled-no-event' ORDER BY row_id);")"
expect "a done project may be created under a cancelled goal" "PROJ-007" "$(crun "INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-007','GOAL-002','x','done','user','$T0','$T0','$T0') RETURNING id;")"
scn
cancel project PROJ-002 'x' > /dev/null
contains "a live requirement cannot be created under a cancelled project" "PROJ-002 is cancelled, reopen the project first" "$(crun "INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-009','PROJ-002','x','$T0','$T0');")"
contains "a live requirement cannot be moved under a cancelled project" "is cancelled" "$(crun "UPDATE requirement SET project_id='PROJ-002' WHERE id='REQ-002';")"
expect "a done requirement may sit under a cancelled project" "REQ-008" "$(crun "INSERT INTO requirement (id,project_id,title,status,created_at,updated_at) VALUES ('REQ-008','PROJ-002','x','done','$T0','$T0') RETURNING id;")"
scn
cancel requirement REQ-002 'x' > /dev/null
contains "a live plan cannot be created under a cancelled requirement" "is cancelled" "$(crun "INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-009','REQ-002','x','$T0','$T0');")"
contains "a live plan cannot be moved under a cancelled requirement" "is cancelled" "$(crun "UPDATE plan SET requirement_id='REQ-002' WHERE id='PLAN-001';")"
expect "a cancelled plan may be created under a cancelled requirement" "PLAN-008" "$(crun "INSERT INTO plan (id,requirement_id,title,status,created_at,updated_at) VALUES ('PLAN-008','REQ-002','x','cancelled','$T0','$T0') RETURNING id;")"
expect "validate catches a plan inserted as cancelled (G9 cancelled-no-event)" "PLAN-008" "$(crun "SELECT COALESCE(group_concat(row_id, ','), '') FROM (SELECT row_id FROM ($(assertion G9)) WHERE breach = 'cancelled-no-event' ORDER BY row_id);")"
scn
cancel project PROJ-002 'x' > /dev/null
contains "a live plan cannot be created under a requirement of a cancelled project" "is cancelled" "$(crun "INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-009','REQ-003','x','$T0','$T0');")"

# ---- a cancelled dependency still blocks ----
scn
crun "INSERT INTO plan_dependency (plan_id,depends_on) VALUES ('PLAN-003','PLAN-001');" > /dev/null
cancel plan PLAN-001 'x' > /dev/null
contains "a plan cannot start while a plan it depends on is cancelled" "a dependency of it is cancelled (PLAN-001)" "$(crun "UPDATE plan SET status='in-progress', claimed_by='dev' WHERE id='PLAN-003';")"
expect "the plan stayed open" "open" "$(st plan PLAN-003)"
crun "DELETE FROM plan_dependency WHERE plan_id='PLAN-003' AND depends_on='PLAN-001';" > /dev/null
expect "it starts once the dependency is removed" "in-progress" "$(crun "UPDATE plan SET status='in-progress', claimed_by='dev' WHERE id='PLAN-003' RETURNING status;")"
scn
crun "INSERT INTO project_dependency (project_id,depends_on) VALUES ('PROJ-001','PROJ-002');" > /dev/null
cancel project PROJ-002 'x' > /dev/null
contains "a plan cannot start while a project its project depends on is cancelled" "a dependency of it is cancelled (PROJ-002)" "$(crun "UPDATE plan SET status='in-progress', claimed_by='dev' WHERE id='PLAN-003';")"

# =====================================================================================
# ROLL-UP, PROGRESS AND VIEWS OVER CANCELLED WORK
# =====================================================================================
scn
cancel plan PLAN-001 'x' > /dev/null
expect "progress leaves a cancelled plan out of the total and the done count" "1|1|1" \
  "$(crun "SELECT plans_total||'|'||plans_done||'|'||plans_cancelled FROM v_requirement_progress WHERE id='REQ-001';")"
expect "the last live plan cancelled finishes the requirement when one plan is done" "done" "$(st requirement REQ-001)"
expect "the project is not done while a requirement is live" "in-progress" "$(st project PROJ-001)"
scn
cancel plan PLAN-003 'x' > /dev/null
expect "a requirement whose plans are all cancelled is not done" "open" "$(st requirement REQ-002)"
expect "progress shows 0 of 0 and 1 cancelled" "0|0|1" "$(crun "SELECT plans_total||'|'||plans_done||'|'||plans_cancelled FROM v_requirement_progress WHERE id='REQ-002';")"
scn
cancel requirement REQ-002 'x' > /dev/null
expect "a cancelled requirement alone does not finish the project" "in-progress" "$(st project PROJ-001)"
cancel plan PLAN-001 'x' > /dev/null
expect "the last live requirement done finishes the project, cancelled work left out" "done" "$(st project PROJ-001)"
expect "project progress counts 1 of 1 and 1 cancelled" "1|1|1" "$(crun "SELECT requirements_total||'|'||requirements_done||'|'||requirements_cancelled FROM v_project_progress WHERE id='PROJ-001';")"
scn
cancel requirement REQ-001 'x' > /dev/null
cancel requirement REQ-002 'x' > /dev/null
expect "a project with only cancelled requirements is not done" "in-progress" "$(st project PROJ-001)"
expect "and nothing is done by the roll-up" "0" "$(crun "SELECT COUNT(*) FROM requirement WHERE status='done';")"
scn
cancel requirement REQ-001 'x' > /dev/null
expect "a requirement reopened from cancelled ends done when a plan is done and the rest are cancelled" "done" "$(crun "UPDATE requirement SET status='open' WHERE id='REQ-001'; SELECT status FROM requirement WHERE id='REQ-001';")"
expect "its cancelled plan stays cancelled" "cancelled" "$(st plan PLAN-001)"
scn
cancel requirement REQ-002 'x' > /dev/null
expect "a requirement reopened from cancelled with only cancelled plans ends open" "open" "$(crun "UPDATE requirement SET status='open' WHERE id='REQ-002'; SELECT status FROM requirement WHERE id='REQ-002';")"
scn
crun "INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-003','GOAL-001','done one','done','user','$T0','$T0','$T0');" > /dev/null
cancel project PROJ-001 'x' > /dev/null
cancel project PROJ-002 'x' > /dev/null
expect "a goal with one done project and cancelled ones shows 1 of 1 and the cancelled count" "1|1|2" "$(crun "SELECT projects_total||'|'||projects_done||'|'||projects_cancelled FROM v_goal_progress WHERE id='GOAL-001';")"

# ---- a cancelled dependency blocks ----
scn
crun "INSERT INTO plan_dependency (plan_id,depends_on) VALUES ('PLAN-003','PLAN-001');" > /dev/null
expect "a plan that waits on a running plan is blocked" "PLAN-003" "$(crun "SELECT id FROM v_plans_blocked;")"
cancel plan PLAN-001 'x' > /dev/null
expect "a plan that depends on a cancelled plan is not ready" "" "$(crun "SELECT id FROM v_plans_ready WHERE id='PLAN-003';")"
expect "it is blocked and the reason names the cancelled plan" "PLAN-003|plan-deps:PLAN-001" "$(crun "SELECT id||'|'||wait FROM v_plans_blocked;")"
expect "the unfinished dependency says it is cancelled" "plan|PLAN-003|PLAN-001|cancelled" "$(crun "SELECT level||'|'||id||'|'||depends_on||'|'||dep_status FROM v_unfinished_deps;")"
scn
crun "INSERT INTO project_dependency (project_id,depends_on) VALUES ('PROJ-001','PROJ-002');" > /dev/null
cancel project PROJ-002 'x' > /dev/null
expect "a project that depends on a cancelled project is not ready" "" "$(crun "SELECT id FROM v_projects_ready;")"
expect "its plans are blocked by the project dependency" "PROJ-002" "$(crun "SELECT DISTINCT substr(wait, 14) FROM v_plans_blocked;")"
expect "the dependency is listed as cancelled" "project|PROJ-001|PROJ-002|cancelled" "$(crun "SELECT level||'|'||id||'|'||depends_on||'|'||dep_status FROM v_unfinished_deps;")"

# ---- the views skip cancelled work ----
SEED2="
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-004','PROJ-002','no plans','$T0','$T0');
INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-003','no projects','c','$T0','$T0');
INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-004','GOAL-002','draft, no requirement','$T0','$T0');
INSERT INTO project (id,goal_id,title,status,created_at,updated_at) VALUES ('PROJ-005','GOAL-002','proposed','proposed','$T0','$T0');
INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-005','PROJ-005','r5','$T0','$T0');
INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-005','REQ-005','p5','$T0','$T0');
INSERT INTO issue (id,project_id,requirement_id,plan_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-001','PROJ-001','REQ-001','PLAN-001','execution','failed','dev','$T0','$T0');
INSERT INTO issue (id,project_id,requirement_id,source,title,found_by,created_at,updated_at) VALUES ('ISSUE-002','PROJ-002','REQ-003','review','x','rev','$T0','$T0');
"
ALLVIEWS="SELECT 'v_plans_ready', COUNT(*) FROM v_plans_ready
UNION ALL SELECT 'v_plans_blocked', COUNT(*) FROM v_plans_blocked
UNION ALL SELECT 'v_plans_running', COUNT(*) FROM v_plans_running
UNION ALL SELECT 'v_plans_stuck', COUNT(*) FROM v_plans_stuck
UNION ALL SELECT 'v_plans_out_of_turn', COUNT(*) FROM v_plans_out_of_turn
UNION ALL SELECT 'v_projects_to_propose', COUNT(*) FROM v_projects_to_propose
UNION ALL SELECT 'v_projects_proposed', COUNT(*) FROM v_projects_proposed
UNION ALL SELECT 'v_projects_ready', COUNT(*) FROM v_projects_ready
UNION ALL SELECT 'v_open_issues', COUNT(*) FROM v_open_issues
UNION ALL SELECT 'v_issues_without_fix', COUNT(*) FROM v_issues_without_fix
UNION ALL SELECT 'v_goals_without_projects', COUNT(*) FROM v_goals_without_projects
UNION ALL SELECT 'v_projects_without_requirements', COUNT(*) FROM v_projects_without_requirements
UNION ALL SELECT 'v_requirements_without_plans', COUNT(*) FROM v_requirements_without_plans
UNION ALL SELECT 'v_plans_without_capabilities', COUNT(*) FROM v_plans_without_capabilities"
scn
crun "$SEED2 INSERT INTO plan_capability VALUES ('PLAN-005','rust'); UPDATE plan SET status='in-progress' WHERE id='PLAN-003';" > /dev/null
crun "UPDATE project SET status='proposed' WHERE id='PROJ-005';" >/dev/null
expect "before any cancel the views list the open work" "PLAN-004|PROJ-004|GOAL-003|REQ-004|ISSUE-001|ISSUE-002|PROJ-005" \
  "$(crun "SELECT (SELECT group_concat(id,'+') FROM v_plans_without_capabilities WHERE id='PLAN-004')||'|'||(SELECT id FROM v_projects_without_requirements WHERE id='PROJ-004')||'|'||(SELECT id FROM v_goals_without_projects WHERE id='GOAL-003')||'|'||(SELECT id FROM v_requirements_without_plans WHERE id='REQ-004')||'|'||(SELECT id FROM v_open_issues WHERE id='ISSUE-001')||'|'||(SELECT id FROM v_open_issues WHERE id='ISSUE-002')||'|'||(SELECT id FROM v_projects_proposed WHERE id='PROJ-005');")"
cancel goal GOAL-001 'x' > /dev/null
cancel goal GOAL-003 'x' > /dev/null
cancel project PROJ-004 'x' > /dev/null
cancel project PROJ-005 'x' > /dev/null
expect "no view lists cancelled work (GOAL-002 waits: all of its projects are cancelled)" "v_goals_without_projects|1
v_issues_without_fix|0
v_open_issues|0
v_plans_blocked|0
v_plans_out_of_turn|0
v_plans_ready|0
v_plans_running|0
v_plans_stuck|0
v_plans_without_capabilities|0
v_projects_proposed|0
v_projects_ready|0
v_projects_to_propose|0
v_projects_without_requirements|0
v_requirements_without_plans|0" "$(crun "SELECT * FROM ($ALLVIEWS) ORDER BY 1;" | sed 's/^\(v_[a-z_]*\)|\(.*\)$/\1|\2/')"
expect "the only goal without projects is the live one" "GOAL-002" "$(crun "SELECT id FROM v_goals_without_projects;")"
expect "cancelled work is not in v_goals_complete, review or document lists" "0" "$(crun "SELECT (SELECT COUNT(*) FROM v_goals_complete)+(SELECT COUNT(*) FROM v_projects_to_review)+(SELECT COUNT(*) FROM v_projects_to_document);")"
scn
crun "INSERT INTO plan_capability VALUES ('PLAN-004','rust');" > /dev/null
expect "a draft project with a written requirement is proposable" "PROJ-002|1|1" "$(crun "SELECT id||'|'||requirements||'|'||plans FROM v_projects_to_propose;")"
cancel requirement REQ-003 'x' > /dev/null
expect "a draft project with only cancelled requirements is not fully written" "" "$(crun "SELECT id FROM v_projects_to_propose;")"
expect "and it is a project without requirements" "PROJ-002" "$(crun "SELECT id FROM v_projects_without_requirements;")"
scn
crun "INSERT INTO requirement (id,project_id,title,created_at,updated_at) VALUES ('REQ-006','PROJ-002','x','$T0','$T0'); INSERT INTO plan (id,requirement_id,title,created_at,updated_at) VALUES ('PLAN-006','REQ-006','x','$T0','$T0'); INSERT INTO plan_capability VALUES ('PLAN-006','rust'); INSERT INTO plan_capability VALUES ('PLAN-004','rust');" > /dev/null
cancel requirement REQ-003 'x' > /dev/null
expect "a live written requirement beside a cancelled one is still proposable, counting live work only" "PROJ-002|1|1" "$(crun "SELECT id||'|'||requirements||'|'||plans FROM v_projects_to_propose;")"

# ---- assertions that prove the views skip cancelled work (G5: progress-counts-cancelled, cancelled-work-listed) ----
G5NEW="SELECT breach||':'||row_id AS x FROM ($(assertion G5)) WHERE breach IN ('progress-counts-cancelled','cancelled-work-listed') ORDER BY x"
scn
crun "$SEED2 INSERT INTO plan_capability VALUES ('PLAN-005','rust'); UPDATE project SET status='proposed' WHERE id='PROJ-005';" > /dev/null
crun "INSERT INTO plan_dependency (plan_id,depends_on) VALUES ('PLAN-003','PLAN-001');" > /dev/null
cancel plan PLAN-001 'x' > /dev/null
cancel plan PLAN-003 'x' > /dev/null
cancel requirement REQ-003 'x' > /dev/null
cancel project PROJ-005 'x' > /dev/null
cancel goal GOAL-003 'x' > /dev/null
expect "a board with cancelled work at every level fires neither new G5 breach" "0" "$(crun "SELECT COUNT(*) FROM ($G5NEW);")"
# a copy where the views count and list cancelled work (as the cancel-faults fixture does)
crun "DROP VIEW v_requirement_progress;
CREATE VIEW v_requirement_progress AS
SELECT r.id, r.project_id, r.status, r.priority, COALESCE(COUNT(pl.id), 0) AS plans_total,
       COALESCE(SUM(CASE WHEN pl.status = 'done' THEN 1 ELSE 0 END), 0) AS plans_done, r.title,
       COALESCE(SUM(CASE WHEN pl.status = 'cancelled' THEN 1 ELSE 0 END), 0) AS plans_cancelled
  FROM requirement r LEFT JOIN plan pl ON pl.requirement_id = r.id
 GROUP BY r.id, r.project_id, r.status, r.priority, r.title;
DROP VIEW v_plans_ready;
CREATE VIEW v_plans_ready AS
SELECT pl.id, pl.requirement_id, r.project_id, p.goal_id, pl.kind, pl.priority, '-' AS needs, pl.files, pl.title
  FROM plan pl JOIN requirement r ON r.id = pl.requirement_id JOIN project p ON p.id = r.project_id
 WHERE p.status IN ('approved', 'in-progress') AND pl.status IN ('open', 'cancelled');" > /dev/null
expect "a progress view that counts cancelled plans fires progress-counts-cancelled for each requirement with a cancelled plan" "progress-counts-cancelled:REQ-001,progress-counts-cancelled:REQ-002,progress-counts-cancelled:REQ-003,progress-counts-cancelled:REQ-005" "$(crun "SELECT group_concat(x, ',') FROM ($G5NEW) WHERE x LIKE 'progress-counts-cancelled:%';")"
expect "a plan view that lists cancelled plans fires cancelled-work-listed" "cancelled-work-listed:PLAN-001,cancelled-work-listed:PLAN-003" "$(crun "SELECT group_concat(x, ',') FROM ($G5NEW) WHERE x LIKE 'cancelled-work-listed:%';")"
scn
crun "DROP VIEW v_project_progress; CREATE VIEW v_project_progress AS SELECT p.id, p.goal_id, p.status, p.priority, COALESCE(p.shape, '-') AS shape, (SELECT COUNT(*) FROM requirement r WHERE r.project_id = p.id) AS requirements_total, 0 AS requirements_done, 0 AS open_issues, '-' AS after_done, p.title, (SELECT COUNT(*) FROM requirement r WHERE r.project_id = p.id AND r.status = 'cancelled') AS requirements_cancelled FROM project p;" > /dev/null
cancel requirement REQ-003 'x' > /dev/null
expect "a project view that counts a cancelled requirement fires progress-counts-cancelled" "progress-counts-cancelled:PROJ-002" "$(crun "SELECT group_concat(x, ',') FROM ($G5NEW);")"

# ---- the feed and the brief ----
scn
cancel goal GOAL-001 'x' > /dev/null
expect "the feed reads a cancel as from -> cancelled" "in-progress -> cancelled" "$(crun "SELECT phrase FROM v_recent_activity WHERE verb='cancelled' AND subject_id='GOAL-001';")"
expect "the brief has 27 facts" "27|1|27" "$(crun "SELECT COUNT(*)||'|'||MIN(ord)||'|'||MAX(ord) FROM v_brief;")"
expect "the brief counts cancelled work as its own fact" "9" "$(crun "SELECT value FROM v_brief WHERE fact='work_cancelled';")"
expect "the brief counts leave cancelled work out" "1|0|0" "$(crun "SELECT (SELECT value FROM v_brief WHERE fact='goals_open')||'|'||(SELECT value FROM v_brief WHERE fact='projects_open')||'|'||(SELECT value FROM v_brief WHERE fact='requirements_open');")"
# a plan cancelled, reopened and cancelled again has two cancelled events: brief and dashboard show the latest
scn
cancel plan PLAN-003 'first' > /dev/null
crun "UPDATE plan SET status='open' WHERE id='PLAN-003';" > /dev/null
cancel plan PLAN-003 'second' > /dev/null
expect "the plan has two cancelled events" "2" "$(ev plan "COUNT(*)" "subject_id='PLAN-003' AND verb='cancelled'")"
PLUGIN_DIR="$(cd "$HERE/../.." && pwd)"
brief_out="$(crun "$(cat "$PLUGIN_DIR/skills/brief/scripts/brief.sql")")"
expect "the brief lists the plan once, with the newer reason" "1|1|0" "$(printf '%s\n' "$brief_out" | grep '"kind":"recent"' | grep -c '"id":"PLAN-003"')|$(printf '%s\n' "$brief_out" | grep -c '"reason":"second"')|$(printf '%s\n' "$brief_out" | grep -c 'first')"
dash_out="$(crun "$(cat "$PLUGIN_DIR/skills/dashboard/scripts/dashboard.sql")")"
expect "the dashboard lists the plan once, with the newer reason" "1|1|0" "$(printf '%s\n' "$dash_out" | grep -o '"cancelled":\[.*\]' | grep -o '"id":"PLAN-003"' | wc -l | tr -d ' ')|$(printf '%s\n' "$dash_out" | grep -o '"reason":"second"' | wc -l | tr -d ' ')|$(printf '%s\n' "$dash_out" | grep -c 'first')"
# the same on Kumiai: dashboard-kumiai.py cancelled() on hand-made rows (one plan, two cancel events, status cancelled)
expect "dashboard-kumiai.py keeps one row for the plan, with the newer reason" "1|second" "$(python3 -I -c "
import importlib.util
spec = importlib.util.spec_from_file_location('dk', '$PLUGIN_DIR/skills/dashboard/scripts/dashboard-kumiai.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
class F:
    def __init__(self, d): self.d = d
    def get(self, n): return self.d.get(n, [])
ev = lambda i, ts, why: {'id': i, 'ts': ts, 'verb': 'cancelled', 'subject_type': 'plan', 'subject_id': 'PLAN-003', 'actor': 'o', 'payload': {'reason': why}}
rows = m.cancelled(F({'plans': [{'id': 'PLAN-003', 'status': 'cancelled', 'title': 't'}], 'cancel_events': [ev(5, '2026-01-01T00:00:01Z', 'first'), ev(9, '2026-01-01T00:00:09Z', 'second')]}))
print(str(len(rows)) + '|' + rows[0]['reason'])
")"
expect "no brief fact is empty" "0" "$(crun "SELECT COUNT(*) FROM v_brief WHERE value IS NULL;")"
bad=""
for v in $(crun "SELECT name FROM sqlite_master WHERE type = 'view' ORDER BY name;"); do
  out="$(crun "SELECT * FROM $v;")"
  case "$out" in *"×"*|*rror*) bad="$bad $v" ;; esac
done
expect "every view runs without error on a board with cancelled work" "" "$bad"

# =====================================================================================
# THE GOAL THAT CLOSES BY ITSELF (auto_close)
# =====================================================================================
GSEED="
INSERT INTO goal (id,title,success_criteria,status,created_at,updated_at) VALUES ('GOAL-010','auto','c','in-progress','$T0','$T0');
INSERT INTO goal (id,title,success_criteria,status,auto_close,created_at,updated_at) VALUES ('GOAL-011','standing','c','in-progress',0,'$T0','$T0');
INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-010','GOAL-010','a','in-progress','user','$T0','$T0','$T0');
INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-011','GOAL-011','s','in-progress','user','$T0','$T0','$T0');
"
gscn() { scn; crun "$GSEED" > /dev/null; }
finish() { crun "UPDATE project SET status='done' WHERE id='$1'; UPDATE project SET reviewed_by='rev', reviewed_at='$T0' WHERE id='$1';" > /dev/null; }
document() { crun "UPDATE project SET documented_at='$T0' WHERE id='$1';" > /dev/null; }

gscn
expect "auto_close is true by default" "1" "$(crun "SELECT auto_close FROM goal WHERE id='GOAL-010';")"
expect "auto_close refuses a value that is not 0 or 1" "CHECK" "$(crun "UPDATE goal SET auto_close=2 WHERE id='GOAL-010';" | grep -o CHECK | head -1)"
expect "a goal with a project in progress is in progress" "in-progress" "$(st goal GOAL-010)"
finish PROJ-010
expect "a done project not yet documented keeps the goal open" "in-progress" "$(st goal GOAL-010)"
expect "the goal is not complete yet" "" "$(crun "SELECT id FROM v_goals_complete WHERE id='GOAL-010';")"
document PROJ-010
expect "the goal closes when its last project is documented" "done" "$(st goal GOAL-010)"
expect "the board writes a normal moved event for it" "moved|in-progress|done" "$(crun "SELECT verb||'|'||json_extract(payload,'\$.from')||'|'||json_extract(payload,'\$.to') FROM event WHERE subject_id='GOAL-010' ORDER BY id DESC LIMIT 1;")"
expect "the actor of that event is the actor of the call" "tester" "$(crun "SELECT actor FROM event WHERE subject_id='GOAL-010' ORDER BY id DESC LIMIT 1;")"
expect "a complete goal with the switch on is not listed" "" "$(crun "SELECT id FROM v_goals_complete WHERE id='GOAL-010';")"

gscn
finish PROJ-011
document PROJ-011
expect "a goal with auto_close 0 is not closed by the board" "in-progress" "$(st goal GOAL-011)"
expect "but v_goals_complete lists it with its switch" "GOAL-011|0" "$(crun "SELECT id||'|'||auto_close FROM v_goals_complete;")"
expect "the owner can close it by hand" "done" "$(crun "UPDATE goal SET status='done' WHERE id='GOAL-011' RETURNING status;")"
expect "closing by hand keeps the switch" "0" "$(crun "SELECT auto_close FROM goal WHERE id='GOAL-011';")"
expect "reopening keeps the switch" "0" "$(crun "UPDATE goal SET status='open' WHERE id='GOAL-011'; SELECT auto_close FROM goal WHERE id='GOAL-011';")"
expect "a reopened goal whose work is done goes in progress" "in-progress" "$(st goal GOAL-011)"

gscn
expect "setting the switch writes no event and changes no status" "0|in-progress" \
  "$(n=$(crun "SELECT COUNT(*) FROM event;"); crun "UPDATE goal SET auto_close=0 WHERE id='GOAL-010';" >/dev/null; echo "$(( $(crun "SELECT COUNT(*) FROM event;") - n ))|$(st goal GOAL-010)")"
finish PROJ-010
document PROJ-010
expect "setting the switch back closes nothing" "in-progress" "$(crun "UPDATE goal SET auto_close=1 WHERE id='GOAL-010'; SELECT status FROM goal WHERE id='GOAL-010';")"
expect "it is listed as complete and open" "GOAL-010|1" "$(crun "SELECT id||'|'||auto_close FROM v_goals_complete;")"
crun "UPDATE project SET documented_at=NULL WHERE id='PROJ-010'; UPDATE project SET documented_at='$T0' WHERE id='PROJ-010';" > /dev/null
expect "a project change fires the close again" "done" "$(st goal GOAL-010)"
expect "a reopened complete goal is not closed again until a project changes" "in-progress" \
  "$(crun "UPDATE goal SET status='open' WHERE id='GOAL-010'; SELECT status FROM goal WHERE id='GOAL-010';")"

# A complete goal with the switch on can stay open (after a reopen, or the 12-to-13 upgrade): it is not
# a fault, it waits for the owner, who closes it by hand.
gscn
finish PROJ-010
document PROJ-010
expect "the board closed it, so it is done" "done" "$(st goal GOAL-010)"
crun "UPDATE goal SET status='open' WHERE id='GOAL-010';" > /dev/null
expect "a reopened complete goal with the switch on stays open" "in-progress" "$(st goal GOAL-010)"
expect "it is listed as complete with its switch on" "GOAL-010|1" "$(crun "SELECT id||'|'||auto_close FROM v_goals_complete;")"
n=$(crun "SELECT COUNT(*) FROM event WHERE subject_id='GOAL-010' AND verb='moved';")
expect "the owner closes it by hand with the guarded statement" "GOAL-010|done" "$(crun "UPDATE goal SET status='done' WHERE id='GOAL-010' AND status IN ('open','in-progress') RETURNING id||'|'||status;")"
expect "the hand close writes one more moved event, from in-progress to done" "1|in-progress|done" "$(crun "SELECT ((SELECT COUNT(*) FROM event WHERE subject_id='GOAL-010' AND verb='moved') - $n)||'|'||json_extract(payload,'\$.from')||'|'||json_extract(payload,'\$.to') FROM event WHERE subject_id='GOAL-010' AND verb='moved' ORDER BY id DESC LIMIT 1;")"
expect "it leaves the complete list once closed" "" "$(crun "SELECT id FROM v_goals_complete WHERE id='GOAL-010';")"

# the close-a-goal statement of check-in Step 7 is guarded by status IN ('open','in-progress')
GCLOSE="UPDATE goal SET status='done' WHERE id='GOAL-010' AND status IN ('open','in-progress') RETURNING id||'|'||status;"
gscn
cancel goal GOAL-010 'x' > /dev/null
expect "the guarded close of a cancelled goal returns no row and raises no error" "" "$(crun "$GCLOSE")"
expect "the cancelled goal is still cancelled" "cancelled" "$(st goal GOAL-010)"
gscn
finish PROJ-010
expect "the guarded close of a goal in progress returns it as done" "GOAL-010|done" "$(crun "$GCLOSE")"
expect "a goal that is already done returns no row" "" "$(crun "$GCLOSE")"

gscn
expect "a goal with no projects is not closed" "open" "$(st goal GOAL-002)"
crun "INSERT INTO goal (id,title,success_criteria,created_at,updated_at) VALUES ('GOAL-020','empty','c','$T0','$T0');" > /dev/null
expect "a goal with no project is not complete" "" "$(crun "SELECT id FROM v_goals_complete WHERE id='GOAL-020';")"
gscn
cancel project PROJ-010 'x' > /dev/null
expect "a goal whose projects are all cancelled is not closed" "in-progress|" "$(crun "SELECT status FROM goal WHERE id='GOAL-010';")|$(crun "SELECT id FROM v_goals_complete WHERE id='GOAL-010';")"
gscn
crun "INSERT INTO project (id,goal_id,title,created_at,updated_at) VALUES ('PROJ-012','GOAL-010','draft','$T0','$T0');" > /dev/null
finish PROJ-010
document PROJ-010
expect "a goal with one project still draft is not closed" "in-progress" "$(st goal GOAL-010)"
cancel project PROJ-012 'dropped' > /dev/null
expect "cancelling its last live project closes a goal that has a done and documented project" "done" "$(st goal GOAL-010)"
gscn
cancel goal GOAL-010 'x' > /dev/null
crun "INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-013','GOAL-010','done','done','user','$T0','$T0','$T0');" > /dev/null
document PROJ-013 2>/dev/null
expect "a cancelled goal is never closed by the board" "cancelled" "$(st goal GOAL-010)"
gscn
expect "a project documented before it is done is refused" "CHECK" "$(crun "UPDATE project SET documented_at='$T0' WHERE id='PROJ-010';" | grep -o CHECK | head -1)"
gscn
crun "INSERT INTO project (id,goal_id,title,status,approved_by,approved_at,created_at,updated_at) VALUES ('PROJ-014','GOAL-010','done 2','in-progress','user','$T0','$T0','$T0');" > /dev/null
finish PROJ-010
document PROJ-010
finish PROJ-014
expect "a goal waits for every done project to be documented" "in-progress" "$(st goal GOAL-010)"

rm -rf "$SCRATCH"
[ "$fail" = 0 ] && echo "ALL CHECKS HELD" || { echo "SOME CHECKS FAILED"; exit 1; }
