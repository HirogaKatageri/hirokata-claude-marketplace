-- guild dashboard data, schema version 11. Read-only: one SELECT, one row, one column.
-- The three replace() calls at the end escape & < > inside the engine, so the value can sit
-- in a script element. Empty sections come out as [] (json_group_array), never null.
SELECT replace(replace(replace(json_object(
  'brief', (SELECT json_group_array(json_object('fact',fact,'value',value)) FROM v_brief),
  'goals', (SELECT json_group_array(json_object('id',id,'status',status,'priority',priority,
              'projects',projects_total,'projects_done',projects_done,
              'criteria',success_criteria,'title',title))
            FROM (SELECT * FROM v_goal_progress)),
  'goals_complete', (SELECT json_group_array(json_object('id',id,'title',title))
            FROM (SELECT * FROM v_goals_complete)),
  'projects', (SELECT json_group_array(json_object('id',g.id,'goal',g.goal_id,'status',g.status,
              'priority',g.priority,'shape',g.shape,
              'approved_by',COALESCE(p.approved_by,''),'approved_at',COALESCE(p.approved_at,''),
              'reviewed_by',COALESCE(p.reviewed_by,''),'reviewed_at',COALESCE(p.reviewed_at,''),
              'rounds',p.review_rounds,'documented',COALESCE(p.documented_at,''),
              'reqs',g.requirements_total,'reqs_done',g.requirements_done,
              'open_issues',g.open_issues,'after_done',g.after_done,
              'stops',(SELECT COUNT(*) FROM issue i
                        WHERE i.project_id = g.id AND i.source = 'requirement'
                          AND i.status IN ('open','in-progress')),
              'ready',(SELECT COUNT(*) FROM v_projects_ready x WHERE x.id = g.id),
              'depends_on',COALESCE((SELECT group_concat(d.depends_on, ' ')
                                       FROM project_dependency d WHERE d.project_id = g.id),''),
              'title',g.title))
            FROM (SELECT * FROM v_project_progress) g
            JOIN project p ON p.id = g.id),
  'requirements', (SELECT json_group_array(json_object('id',id,'project',project_id,
              'status',status,'priority',priority,'plans',plans_total,'plans_done',plans_done,
              'title',title))
            FROM (SELECT * FROM v_requirement_progress)),
  'plans', (SELECT json_group_array(json_object('id',pl.id,'req',pl.requirement_id,
              'project',r.project_id,'kind',pl.kind,'status',pl.status,'priority',pl.priority,
              'by',COALESCE(pl.claimed_by,''),'started',COALESCE(pl.started_at,''),
              'finished',COALESCE(pl.finished_at,''),
              'needs',COALESCE((SELECT group_concat(c.capability, '+')
                                  FROM (SELECT capability FROM plan_capability
                                         WHERE plan_id = pl.id ORDER BY capability) c),''),
              'wait',COALESCE(w.wait,''),
              'stuck',(SELECT COUNT(*) FROM v_plans_stuck s WHERE s.id = pl.id),
              'depends_on',COALESCE((SELECT group_concat(d.depends_on, ' ')
                                       FROM plan_dependency d WHERE d.plan_id = pl.id),''),
              'title',pl.title))
            FROM (SELECT * FROM plan ORDER BY priority, created_at, id) pl
            JOIN requirement r ON r.id = pl.requirement_id
            JOIN v_plan_waits w ON w.plan_id = pl.id),
  'issues', (SELECT json_group_array(json_object('id',id,'project',project_id,
              'req',COALESCE(requirement_id,''),'plan',COALESCE(plan_id,''),'source',source,
              'severity',severity,'status',status,'by',found_by,'fix',COALESCE(fix_plan_id,''),
              'fix_ref',fix_ref,'file',COALESCE(file,''),'line',COALESCE(line,0),
              'created',created_at,'title',title,'body',body))
            FROM (SELECT i.*, CASE i.severity WHEN 'critical' THEN 1 WHEN 'major' THEN 2
                                              WHEN 'minor' THEN 3 ELSE 4 END AS rank
                    FROM issue i
                   ORDER BY CASE WHEN i.status IN ('open','in-progress') THEN 0 ELSE 1 END,
                            rank, i.created_at, i.id)),
  'coverage', (SELECT json_group_array(json_object('id',id,'area',area,'risk',risk,
              'spec',COALESCE(spec_path,''),'last',COALESCE(last_inspected_at,''),
              'notes',COALESCE(notes,'')))
            FROM (SELECT * FROM coverage ORDER BY id)),
  'coverage_due', (SELECT json_group_array(json_object('id',id,'due',interval_days,
              'since',COALESCE(days_since,-1)))
            FROM (SELECT * FROM v_coverage_due)),
  'docs', (SELECT json_group_array(json_object('slug',slug,'project',COALESCE(project_id,''),
              'title',title,'kind',kind,'status',status,'author',author,'tags',tags,
              'edges',edges,'created',created_at,'updated',updated_at))
            FROM (SELECT * FROM v_doc_current)),
  'links', (SELECT json_group_array(json_object('from',from_slug,'rel',rel,'to',to_slug,
              'note',note,'by',created_by))
            FROM (SELECT * FROM doc_edge ORDER BY from_slug, rel, to_slug)),
  'undocumented', (SELECT json_group_array(json_object('id',id,'goal',goal_id,
              'reviewed',reviewed_at,'open_issues',open_issues,'title',title))
            FROM (SELECT * FROM v_projects_to_document)),
  'activity', (SELECT json_group_array(json_object('ts',ts,'actor',actor,'verb',verb,
              'type',subject_type,'subject',subject_id,'title',subject_title,'phrase',phrase))
            FROM (SELECT * FROM v_recent_activity LIMIT 200))
),
  '&', char(92) || 'u0026'),
  '<', char(92) || 'u003c'),
  '>', char(92) || 'u003e');
