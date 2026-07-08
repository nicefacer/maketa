-- Migration 003 — faceless-video pipeline hardening (Tiers 1-4).
-- Safe to run repeatedly.

-- videos: failure tracking, retry attempts, and content dedup
ALTER TABLE videos ADD COLUMN IF NOT EXISTS failure_reason TEXT;
ALTER TABLE videos ADD COLUMN IF NOT EXISTS failed_stage VARCHAR(30);
ALTER TABLE videos ADD COLUMN IF NOT EXISTS attempts INTEGER NOT NULL DEFAULT 0;
ALTER TABLE videos ADD COLUMN IF NOT EXISTS content_hash TEXT;

-- Daily engine counters for per-platform posting limits + API/cost caps
CREATE TABLE IF NOT EXISTS engine_counters (
    date DATE NOT NULL,
    key VARCHAR(100) NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (date, key)
);

CREATE INDEX IF NOT EXISTS idx_videos_content_hash ON videos(content_hash);
