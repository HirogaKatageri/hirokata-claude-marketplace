#!/bin/bash
# Schema check: applies schema.sql to a scratch board, walks one project through the whole
# version 12 life (draft, proposed, approved, built, reviewed, documented), then tries to
# break each rule. It also checks that the QA testing model of version 11 is gone. No model is involved and nothing is paid for. Exit 0 means every check
# held. Usage: schema-check.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SCHEMA="$(cd "$HERE/../.." && pwd)/schema.sql"
TURSO="${TURSO:-$HOME/.turso/tursodb}"
DB="$(mktemp -d)/guild.db"
fail=0

run() { printf '%s\n' "PRAGMA foreign_keys = ON;" "$1" | "$TURSO" -q -m list "$DB" 2>&1; }
expect() { # name, expected, actual
  if [ "$2" = "$3" ]; then echo "PASS $1"; else echo "FAIL $1"; echo "  want: $2"; echo "  got:  $3"; fail=1; fi
}
contains() { # name, needle, actual
  case "$3" in *"$2"*) echo "PASS $1" ;; *) echo "FAIL $1"; echo "  want to contain: $2"; echo "  got: $3"; fail=1 ;; esac
}

"$TURSO" -q "$DB" < "$SCHEMA" > /dev/null 2>&1
"$TURSO" -q "$DB" < "$SCHEMA" 2>&1 | grep -qi error && { echo "FAIL schema applies twice"; fail=1; } || echo "PASS schema applies twice"
expect "version is 12" "12" "$(run "SELECT version FROM schema_version;")"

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
run "UPDATE project SET documented_at=$NOW WHERE id='PROJ-001';" > /dev/null
expect "goal complete once documented" "GOAL-001" "$(run "SELECT id FROM v_goals_complete;")"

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
expect "v_brief numbering runs 1 to 26 with no gap" "26|1|26" "$(run "SELECT COUNT(*)||'|'||MIN(ord)||'|'||MAX(ord) FROM v_brief;")"
expect "v_brief has no empty value" "0" "$(run "SELECT COUNT(*) FROM v_brief WHERE value IS NULL;")"
bad=""
for v in $(run "SELECT name FROM sqlite_master WHERE type = 'view' ORDER BY name;"); do
  out="$(run "SELECT * FROM $v;")"
  case "$out" in *"×"*|*rror*) bad="$bad $v" ;; esac
done
expect "every view runs without error" "" "$bad"

rm -rf "$(dirname "$DB")"
[ "$fail" = 0 ] && echo "ALL CHECKS HELD" || { echo "SOME CHECKS FAILED"; exit 1; }
