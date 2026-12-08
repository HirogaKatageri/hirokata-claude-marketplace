-- guild brief, schema version 14. Read-only: every statement is a SELECT.
-- Free text goes through json_object so one row is always one line.
SELECT '## brief';        SELECT fact, value FROM v_brief;
SELECT '## direction';    SELECT json_object('id',id,'status',status,'p',priority,
                                 'projects',projects_total,'done',projects_done,
                                 'cancelled',projects_cancelled,
                                 'criteria',success_criteria,'title',title)
                            FROM v_goal_progress WHERE status NOT IN ('done','cancelled');
-- complete goals still open. Both kinds wait for the owner: auto_close 0 is a standing goal, and
-- auto_close 1 is a goal the board has not closed (it closes a goal only when a project changes).
-- Say "it looks complete: close it by hand if you agree".
SELECT '## goals-complete'; SELECT json_object('id',id,'auto_close',auto_close,
                                 'criteria',success_criteria,'title',title)
                            FROM v_goals_complete;
SELECT '## decide';       SELECT json_object('id',id,'goal',goal_id,'p',priority,
                                 'reqs',requirements,'plans',plans,'stops',stop_issues,
                                 'since',created_at,'title',title)
                            FROM v_projects_proposed
                           ORDER BY CASE WHEN stop_issues > 0 THEN 0 ELSE 1 END,
                                    priority, created_at, id;
SELECT '## stops';        SELECT json_object('issue',i.id,'project',i.project_id,
                                 'req',i.requirement_id,'by',i.found_by,'title',i.title,
                                 'body',i.body)
                            FROM issue i
                           WHERE i.source = 'requirement' AND i.status IN ('open','in-progress')
                           ORDER BY i.created_at, i.id;
SELECT '## review';       SELECT json_object('id',id,'goal',goal_id,'round',review_rounds,
                                 'done_at',done_at,'title',title)
                            FROM v_projects_to_review;
SELECT '## document';     SELECT json_object('id',id,'goal',goal_id,'reviewed',reviewed_at,
                                 'open_issues',open_issues,'title',title)
                            FROM v_projects_to_document;
SELECT '## building';     SELECT json_object('id',id,'goal',goal_id,'status',status,'shape',shape,
                                 'open',plans_open,'running',plans_running,'done',plans_done,
                                 'cancelled',(SELECT COUNT(*) FROM plan pl
                                               JOIN requirement q ON q.id = pl.requirement_id
                                              WHERE q.project_id = v_projects_ready.id
                                                AND pl.status = 'cancelled'),
                                 'title',title)
                            FROM v_projects_ready;
SELECT '## running';      SELECT json_object('id',r.id,'req',r.requirement_id,
                                 'project',q.project_id,'by',r.claimed_by,
                                 'minutes',r.minutes,'title',r.title)
                            FROM v_plans_running r
                            JOIN requirement q ON q.id = r.requirement_id;
SELECT '## ready';        SELECT json_object('id',id,'req',requirement_id,'project',project_id,
                                 'kind',kind,'needs',needs,'title',title)
                            FROM v_plans_ready;
SELECT '## waiting';      SELECT json_object('id',id,'req',requirement_id,'project',project_id,
                                 'wait',wait,'title',title)
                            FROM v_plans_blocked;
SELECT '## stuck';        SELECT json_object('id',s.id,'req',s.requirement_id,
                                 'issue',s.issue_id,'sev',s.severity,'issue_title',s.issue_title,
                                 'log',COALESCE((SELECT l.agent || ': ' || l.entry FROM plan_log l
                                                  WHERE l.plan_id = s.id
                                                  ORDER BY l.ts DESC, l.id DESC LIMIT 1),''),
                                 'title',s.title)
                            FROM v_plans_stuck s;
SELECT '## issues';       SELECT json_object('id',id,'project',project_id,'req',COALESCE(requirement_id,''),
                                 'plan',COALESCE(plan_id,''),'source',source,'sev',severity,
                                 'status',status,'by',found_by,'fix',COALESCE(fix_plan_id,''),
                                 'at',CASE WHEN file IS NULL THEN '' ELSE file || ':' || COALESCE(line,'') END,
                                 'title',title)
                            FROM v_open_issues;
SELECT '## no-fix';       SELECT json_object('id',id,'project',project_id,'source',source,
                                 'sev',severity,'title',title)
                            FROM v_issues_without_fix;
SELECT '## to-write';     SELECT json_object('kind','goal-without-projects','id',id,'title',title)
                            FROM v_goals_without_projects
                          UNION ALL
                          SELECT json_object('kind','project-without-requirements','id',id,'title',title)
                            FROM v_projects_without_requirements
                          UNION ALL
                          SELECT json_object('kind','requirement-without-plans','id',id,'title',title)
                            FROM v_requirements_without_plans
                          UNION ALL
                          SELECT json_object('kind','plan-without-capability','id',id,'title',title)
                            FROM v_plans_without_capabilities
                          UNION ALL
                          SELECT json_object('kind','ready-to-propose','id',id,'title',title)
                            FROM v_projects_to_propose;
-- cancelled work: one counts row, then the rows cancelled directly (not by a cascade), newest first.
-- One row per cancelled row, with its latest cancel: a row cancelled, reopened and cancelled again
-- shows only the newer reason. The direct-cancel test (no `by`) is applied to that latest event.
SELECT '## cancelled';    SELECT json_object('kind','counts',
                                 'goals',(SELECT COUNT(*) FROM goal WHERE status = 'cancelled'),
                                 'projects',(SELECT COUNT(*) FROM project WHERE status = 'cancelled'),
                                 'requirements',(SELECT COUNT(*) FROM requirement WHERE status = 'cancelled'),
                                 'plans',(SELECT COUNT(*) FROM plan WHERE status = 'cancelled'))
                          UNION ALL
                          SELECT json_object('kind','recent','ts',ts,'actor',actor,'type',subject_type,
                                 'id',subject_id,'title',subject_title,
                                 'reason',COALESCE(json_extract(payload,'$.reason'),''),
                                 'with',COALESCE(json_extract(payload,'$.cascaded'),json('{}')))
                            FROM v_recent_activity a
                           WHERE verb = 'cancelled' AND json_extract(payload,'$.by') IS NULL
                             AND a.id = (SELECT MAX(c.id) FROM event c WHERE c.verb = 'cancelled'
                                          AND c.subject_type = a.subject_type AND c.subject_id = a.subject_id)
                             AND ((subject_type = 'goal' AND EXISTS (SELECT 1 FROM goal x WHERE x.id = a.subject_id AND x.status = 'cancelled'))
                               OR (subject_type = 'project' AND EXISTS (SELECT 1 FROM project x WHERE x.id = a.subject_id AND x.status = 'cancelled'))
                               OR (subject_type = 'requirement' AND EXISTS (SELECT 1 FROM requirement x WHERE x.id = a.subject_id AND x.status = 'cancelled'))
                               OR (subject_type = 'plan' AND EXISTS (SELECT 1 FROM plan x WHERE x.id = a.subject_id AND x.status = 'cancelled')))
                           LIMIT 10;
SELECT '## moved';        SELECT json_object('ts',ts,'actor',actor,'verb',verb,
                                 'type',subject_type,'id',subject_id,'title',subject_title,
                                 'phrase',phrase)
                            FROM v_recent_activity
                           WHERE ts >= COALESCE(NULLIF((SELECT value FROM guild_state
                                                         WHERE key = 'last-checkin'),'null'),'')
                           ORDER BY ts DESC, id DESC LIMIT 30;
