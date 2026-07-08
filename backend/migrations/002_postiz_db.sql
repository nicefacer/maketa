-- Create a separate database for the self-hosted Postiz instance.
-- Runs at first-time Postgres init (empty volume). Idempotent via \gexec.
SELECT 'CREATE DATABASE postiz'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'postiz')\gexec
