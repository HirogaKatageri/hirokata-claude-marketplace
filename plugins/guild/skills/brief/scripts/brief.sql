-- guild brief, schema version 11. Read-only: every statement is a SELECT.
-- Free text goes through json_object so one row is always one line.
SELECT '## brief';        SELECT fact, value FROM v_brief;
SELECT '## direction';    SELECT json_object('id',id,'status',status,'p',priority,
                                 'projects',projects_total,'done',projects_done,
                                 'criteria',success_criteria,'title',title)
                            FROM v_goal_progress WHERE status <> 'done';
SELECT '## goals-complete'; SELECT json_object('id',id,'criteria',success_criteria,'title',title)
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
SELECT '## coverage';     SELECT json_object('id',id,'risk',risk,'due',interval_days,
                                 'since',COALESCE(days_since,-1),'area',area)
                            FROM v_coverage_due;
SELECT '## moved';        SELECT json_object('ts',ts,'actor',actor,'verb',verb,
                                 'type',subject_type,'id',subject_id,'title',subject_title,
                                 'phrase',phrase)
                            FROM v_recent_activity
                           WHERE ts >= COALESCE(NULLIF((SELECT value FROM guild_state
                                                         WHERE key = 'last-checkin'),'null'),'')
                           ORDER BY ts DESC, id DESC LIMIT 30;
