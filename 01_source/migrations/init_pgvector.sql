-- PostgreSQL + pgvector initialization & least-privilege read-only analytics role
CREATE EXTENSION IF NOT EXISTS vector;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'aei_readonly') THEN
        CREATE ROLE aei_readonly WITH LOGIN PASSWORD 'aei_ro_pass';
    END IF;
END
$$;

CREATE SCHEMA IF NOT EXISTS analytics;
GRANT USAGE ON SCHEMA analytics TO aei_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA analytics GRANT SELECT ON TABLES TO aei_readonly;
