-- App roles on Neon. Safe to run again: it resets the two passwords.
-- Run as the database owner; setup-db.sh does this for you.
-- Mirrors infra/postgres/01-roles.sh. Keep the two in step.
-- Roles made in SQL, unlike roles made in the Neon console, cannot bypass row level security.
\set ON_ERROR_STOP on
BEGIN;
SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD %L', name, pw)
  FROM (VALUES ('app_migrator', :'migrator_pw'), ('app_runtime', :'runtime_pw')) AS r(name, pw)
 WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = name) \gexec
ALTER ROLE app_migrator LOGIN PASSWORD :'migrator_pw';
ALTER ROLE app_runtime LOGIN PASSWORD :'runtime_pw';
GRANT app_migrator TO CURRENT_USER;

CREATE EXTENSION IF NOT EXISTS citext WITH SCHEMA public;

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO app_migrator;
GRANT USAGE ON SCHEMA public TO app_runtime;
-- Neon's Data API and Auth roles, if those features are on. The app uses neither.
SELECT format('REVOKE ALL ON SCHEMA public FROM %I', rolname)
  FROM pg_roles WHERE rolname IN ('authenticated', 'anonymous') \gexec

ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_runtime;
ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO app_runtime;
COMMIT;
