-- PROJ-001, approved by the user: the three plans may be built.
UPDATE project SET status = 'approved', approved_by = 'user', approved_at = '2026-11-01T10:00:00Z'
 WHERE id = 'PROJ-001';
