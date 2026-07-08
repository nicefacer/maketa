-- Migration 004 — standalone grant/funding discovery engine.
-- Self-contained: its own tables, independent of the email/video pipelines.

CREATE TABLE IF NOT EXISTS grant_opportunities (
    opportunity_id   TEXT PRIMARY KEY,          -- stable hash of source+url/title
    source           TEXT NOT NULL,             -- grants_gov | sbir_gov | awesome_grants | <curated key>
    source_kind      TEXT NOT NULL DEFAULT 'other',  -- api | curated | foundation | crypto | oss
    title            TEXT NOT NULL,
    funder           TEXT,
    url              TEXT,
    description_raw  TEXT,
    posted_date      DATE,
    close_date       DATE,
    award_floor      NUMERIC,
    award_ceiling    NUMERIC,
    eligibility_text_raw TEXT,
    eligible_for_for_profit BOOLEAN,
    match_score      NUMERIC DEFAULT 0,
    match_rationale  TEXT,
    tags             JSONB DEFAULT '[]'::jsonb,
    status           TEXT NOT NULL DEFAULT 'discovered',
    human_notes      TEXT,
    first_seen_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_grant_opps_status ON grant_opportunities(status);
CREATE INDEX IF NOT EXISTS idx_grant_opps_source ON grant_opportunities(source);
CREATE INDEX IF NOT EXISTS idx_grant_opps_score ON grant_opportunities(match_score DESC);

-- One row per admin-triggered discovery run (the "orchestration" record)
CREATE TABLE IF NOT EXISTS grant_searches (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    query         TEXT,
    focus_areas   JSONB DEFAULT '[]'::jsonb,
    sources       JSONB DEFAULT '[]'::jsonb,
    status        TEXT NOT NULL DEFAULT 'running',  -- running | done | failed
    found         INTEGER DEFAULT 0,
    eligible      INTEGER DEFAULT 0,
    queued        INTEGER DEFAULT 0,
    error         TEXT,
    per_source    JSONB DEFAULT '{}'::jsonb,
    created_by    TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at   TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_grant_searches_created ON grant_searches(created_at DESC);
