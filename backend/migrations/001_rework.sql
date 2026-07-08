-- Migration 001 — rework to meet requirements
-- Safe to run repeatedly against an existing s8_outreach database.

-- email_logs: separate delivery provider from lead-origin source_type (attribution fix)
ALTER TABLE email_logs ADD COLUMN IF NOT EXISTS provider VARCHAR(50);

-- social_accounts: columns the app already writes but schema was missing (connect() crash fix)
ALTER TABLE social_accounts ADD COLUMN IF NOT EXISTS auth_method VARCHAR(20) NOT NULL DEFAULT 'password';
ALTER TABLE social_accounts ADD COLUMN IF NOT EXISTS session_data TEXT;
ALTER TABLE social_accounts ALTER COLUMN access_token DROP NOT NULL;

-- leads: record when a lead converted (for revenue timeline)
ALTER TABLE leads ADD COLUMN IF NOT EXISTS converted_at TIMESTAMP;

-- replies: a matched reply may not always tie to a specific sent email
ALTER TABLE replies ALTER COLUMN original_email_id DROP NOT NULL;

-- videos: distribution id used by the feedback loop
ALTER TABLE videos ADD COLUMN IF NOT EXISTS distribution_ref TEXT;

CREATE INDEX IF NOT EXISTS idx_email_logs_provider ON email_logs(provider);
CREATE INDEX IF NOT EXISTS idx_leads_next_email ON leads(project_id, status, next_email_number);
