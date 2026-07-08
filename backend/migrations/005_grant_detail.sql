-- Migration 005 — cache the per-opportunity deep analysis (about / requirements /
-- eligibility / fit / what the grantor wants / deadline / fetched page excerpt).
ALTER TABLE grant_opportunities ADD COLUMN IF NOT EXISTS detail JSONB;
ALTER TABLE grant_opportunities ADD COLUMN IF NOT EXISTS detail_at TIMESTAMPTZ;
