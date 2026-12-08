-- guild dashboard data, schema version 14. Read-only: one SELECT, one row, one column.
-- The three replace() calls at the end escape & < > inside the engine, so the value can sit
-- in a script element. Empty sections come out as [] (json_group_array), never null.
SELECT replace(replace(replace(json_object(
  'brief', (SELECT json_group_array(json_object('fact',fact,'value',value)) FROM v_brief),
  'goals', (SELECT json_group_array(json_object('id',id,'status',status,'priority',priority,
              'projects',projects_total,'projects_done',projects_done,
              'cancelled',projects_cancelled,'auto_close',auto_close,
              'criteria',success_criteria,'title',title))
            FROM (SELECT g.*, (SELECT auto_close FROM goal WHERE id = g.id) AS auto_close
                    FROM v_goal_progress g)),
  'goals_complete', (SELECT json_group_array(json_object('id',id,'auto_close',auto_close,'title',title))
            FROM (SELECT * FROM v_goals_complete)),
  'projects', (SELECT json_group_array(json_object('id',g.id,'goal',g.goal_id,'status',g.status,
              'priority',g.priority,'shape',g.shape,
              'approved_by',COALESCE(p.approved_by,''),'approved_at',COALESCE(p.approved_at,''),
              'reviewed_by',COALESCE(p.reviewed_by,''),'reviewed_at',COALESCE(p.reviewed_at,''),
              'rounds',p.review_rounds,'documented',COALESCE(p.documented_at,''),
              'reqs',g.requirements_total,'reqs_done',g.requirements_done,
              'reqs_cancelled',g.requirements_cancelled,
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
              'plans_cancelled',plans_cancelled,'title',title))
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
            FROM (SELECT * FROM v_recent_activity LIMIT 200)),
  -- one row per cancelled row, with its latest cancel
  'cancelled', (SELECT json_group_array(json_object('ts',ts,'actor',actor,'type',subject_type,
              'id',subject_id,'title',subject_title,'reason',reason,'with',json(with_rows),'by',by))
            FROM (SELECT a.ts, a.actor, a.subject_type, a.subject_id, a.subject_title,
                         COALESCE(json_extract(a.payload,'$.reason'),'') AS reason,
                         COALESCE(json_extract(a.payload,'$.cascaded'),json('{}')) AS with_rows,
                         COALESCE(json_extract(a.payload,'$.by'),'') AS by
                    FROM v_recent_activity a
                   WHERE a.verb = 'cancelled'
                     AND a.id = (SELECT MAX(c.id) FROM event c WHERE c.verb = 'cancelled'
                                  AND c.subject_type = a.subject_type AND c.subject_id = a.subject_id)
                     AND ((a.subject_type = 'goal' AND EXISTS (SELECT 1 FROM goal x WHERE x.id = a.subject_id AND x.status = 'cancelled'))
                       OR (a.subject_type = 'project' AND EXISTS (SELECT 1 FROM project x WHERE x.id = a.subject_id AND x.status = 'cancelled'))
                       OR (a.subject_type = 'requirement' AND EXISTS (SELECT 1 FROM requirement x WHERE x.id = a.subject_id AND x.status = 'cancelled'))
                       OR (a.subject_type = 'plan' AND EXISTS (SELECT 1 FROM plan x WHERE x.id = a.subject_id AND x.status = 'cancelled')))
                   LIMIT 200))
),
  '&', char(92) || 'u0026'),
  '<', char(92) || 'u003c'),
  '>', char(92) || 'u003e');
