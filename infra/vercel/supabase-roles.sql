-- One-time setup on a new Supabase project. Run as `postgres` through the session pooler:
--   psql "postgresql://postgres.REF@HOST:5432/postgres?sslmode=require" \
--     -v migrator_pw='...' -v runtime_pw='...' -f infra/vercel/supabase-roles.sql
-- Mirrors infra/postgres/01-roles.sh. Keep the two in step.
-- The API must connect as app_runtime. `postgres` bypasses row level security.
\set ON_ERROR_STOP on
BEGIN;
CREATE ROLE app_migrator LOGIN PASSWORD :'migrator_pw' NOSUPERUSER NOBYPASSRLS;
CREATE ROLE app_runtime  LOGIN PASSWORD :'runtime_pw'  NOSUPERUSER NOBYPASSRLS;
GRANT app_migrator TO CURRENT_USER;

-- In public, because the app roles do not search Supabase's `extensions` schema.
CREATE EXTENSION IF NOT EXISTS citext WITH SCHEMA public;
DO $$ BEGIN
  IF (SELECT extnamespace::regnamespace::text FROM pg_extension WHERE extname = 'citext') <> 'public'
  THEN RAISE EXCEPTION 'citext is installed outside public: drop it, then run this again';
  END IF;
END $$;

-- Only the app's own roles may use public. This keeps Supabase's Data API roles out.
REVOKE ALL ON SCHEMA public FROM PUBLIC, anon, authenticated, service_role;
GRANT USAGE, CREATE ON SCHEMA public TO app_migrator;
GRANT USAGE ON SCHEMA public TO app_runtime;

ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_runtime;
ALTER DEFAULT PRIVILEGES FOR ROLE app_migrator IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO app_runtime;
COMMIT;
