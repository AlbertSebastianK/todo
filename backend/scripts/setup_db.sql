-- One-time setup, run as the postgres superuser:
--   sudo -u postgres psql -f - < scripts/setup_db.sql
-- The users have no password yet, so set one for each afterwards (see README).
\set ON_ERROR_STOP on

CREATE ROLE todo_owner LOGIN;
CREATE ROLE todo_app LOGIN;

ALTER ROLE todo_app SET statement_timeout = '5s';
ALTER ROLE todo_app SET lock_timeout = '2s';
ALTER ROLE todo_app SET idle_in_transaction_session_timeout = '10s';

CREATE DATABASE todo OWNER todo_owner;
CREATE DATABASE todo_test OWNER todo_owner;

REVOKE ALL ON DATABASE todo, todo_test FROM PUBLIC;
GRANT CONNECT ON DATABASE todo, todo_test TO todo_app;

\connect todo
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO todo_app;

\connect todo_test
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO todo_app;
