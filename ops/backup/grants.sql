-- Read-only database user for backups. Safe to run again.
\set ON_ERROR_STOP on
SELECT 'CREATE ROLE todo_backup LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'todo_backup') \gexec

GRANT CONNECT ON DATABASE todo TO todo_backup;
\connect todo
GRANT USAGE ON SCHEMA public TO todo_backup;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO todo_backup;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO todo_backup;
-- Also covers tables that future migrations create.
ALTER DEFAULT PRIVILEGES FOR ROLE todo_owner IN SCHEMA public GRANT SELECT ON TABLES TO todo_backup;
ALTER DEFAULT PRIVILEGES FOR ROLE todo_owner IN SCHEMA public GRANT SELECT ON SEQUENCES TO todo_backup;
