-- Runs automatically on first container start (empty data directory only),
-- via Postgres's /docker-entrypoint-initdb.d/ convention.
CREATE EXTENSION IF NOT EXISTS vector;
