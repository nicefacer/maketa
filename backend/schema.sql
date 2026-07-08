-- S8 Outreach Engine Database Schema
-- PostgreSQL 15+

-- Projects
CREATE TABLE projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    project_type VARCHAR(20) NOT NULL DEFAULT 'email',
    campaign_prompt TEXT,
    daily_email_volume INTEGER CHECK (daily_email_volume BETWEEN 200 AND 390),
    sending_window_start TIME,
    sending_window_end TIME,
    video_niche TEXT,
    target_platforms TEXT DEFAULT 'tiktok,instagram,youtube',
    voice_id VARCHAR(50) DEFAULT 'en-US-JennyNeural',
    daily_video_target INTEGER DEFAULT 1,
    status VARCHAR(50) NOT NULL DEFAULT 'draft',
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    created_by VARCHAR(255) NOT NULL,
    sources_config JSONB DEFAULT '[]'::jsonb,
    email_templates JSONB DEFAULT '[]'::jsonb,
    enable_calcom BOOLEAN NOT NULL DEFAULT false,
    enable_whatsapp BOOLEAN NOT NULL DEFAULT false,
    physical_address TEXT
);

-- Leads
CREATE TABLE leads (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL,
    source_url TEXT NOT NULL,
    source_type VARCHAR(50) NOT NULL,
    context TEXT,
    score VARCHAR(20) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'new',
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    converted_at TIMESTAMP,
    validated BOOLEAN NOT NULL DEFAULT FALSE,
    validation_score INTEGER,
    verification_detail TEXT,
    next_email_number INTEGER DEFAULT 1,
    last_email_sent TIMESTAMP,
    company TEXT,
    company_domain TEXT,
    company_size TEXT DEFAULT 'unknown',
    company_industry TEXT,
    domain_reputation INTEGER DEFAULT 50,
    enriched_title TEXT,
    UNIQUE(project_id, email)
);

-- Email Logs
CREATE TABLE email_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id UUID NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    source_type VARCHAR(50) NOT NULL,     -- lead origin (linkedin/reddit/...) for attribution
    provider VARCHAR(50),                 -- delivery provider (smtp/mailjet/smtp2go)
    source_url TEXT NOT NULL,
    email_number INTEGER NOT NULL,
    subject VARCHAR(500) NOT NULL,
    body TEXT NOT NULL,
    sent_at TIMESTAMP NOT NULL DEFAULT NOW(),
    opened BOOLEAN DEFAULT FALSE,
    opened_at TIMESTAMP,
    clicked BOOLEAN DEFAULT FALSE,
    clicked_at TIMESTAMP,
    clicked_link TEXT,
    replied BOOLEAN DEFAULT FALSE,
    replied_at TIMESTAMP,
    bounced BOOLEAN DEFAULT FALSE,
    bounced_at TIMESTAMP,
    bounce_reason TEXT,
    unsubscribed BOOLEAN DEFAULT FALSE,
    unsubscribed_at TIMESTAMP
);

-- Replies
CREATE TABLE replies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id UUID NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    original_email_id UUID REFERENCES email_logs(id) ON DELETE SET NULL,
    reply_content TEXT NOT NULL,
    received_at TIMESTAMP NOT NULL DEFAULT NOW(),
    tag VARCHAR(50),
    admin_response TEXT,
    admin_responded_at TIMESTAMP,
    admin_responded_by VARCHAR(255)
);

-- Video Topics
CREATE TABLE video_topics (
    id SERIAL PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    topic_text TEXT NOT NULL,
    source VARCHAR(50) NOT NULL,
    raw_mentions INTEGER DEFAULT 1,
    score REAL DEFAULT 0,
    cluster_id INTEGER,
    date_found DATE NOT NULL DEFAULT CURRENT_DATE,
    used BOOLEAN DEFAULT FALSE
);

-- Videos
CREATE TABLE videos (
    id SERIAL PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    topic_id INTEGER REFERENCES video_topics(id),
    title TEXT,
    script_text TEXT,
    audio_path TEXT,
    video_path TEXT,
    thumbnail_path TEXT,
    duration_seconds INTEGER,
    status VARCHAR(50) NOT NULL DEFAULT 'draft',
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    posted_at TIMESTAMP,
    postiz_post_id TEXT,
    failure_reason TEXT,
    failed_stage VARCHAR(30),
    attempts INTEGER NOT NULL DEFAULT 0,
    content_hash TEXT
);

-- Social Accounts (per-project, self-contained)
CREATE TABLE social_accounts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    platform VARCHAR(50) NOT NULL,
    account_name VARCHAR(255),
    account_id VARCHAR(255),
    access_token TEXT,
    refresh_token TEXT,
    token_expires_at TIMESTAMP,
    auth_method VARCHAR(20) NOT NULL DEFAULT 'password',
    session_data TEXT,
    connected_at TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE(project_id, platform)
);

-- Video Performance
CREATE TABLE video_performance (
    id SERIAL PRIMARY KEY,
    video_id INTEGER NOT NULL REFERENCES videos(id) ON DELETE CASCADE,
    platform VARCHAR(50) NOT NULL,
    views INTEGER DEFAULT 0,
    likes INTEGER DEFAULT 0,
    comments INTEGER DEFAULT 0,
    shares INTEGER DEFAULT 0,
    ctr REAL DEFAULT 0,
    pulled_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Global Suppression List
CREATE TABLE suppression_list (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    reason TEXT,
    added_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Error Logs
CREATE TABLE error_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    error_type VARCHAR(100) NOT NULL,
    error_message TEXT NOT NULL,
    severity VARCHAR(20) NOT NULL,
    context JSONB,
    occurred_at TIMESTAMP NOT NULL DEFAULT NOW(),
    resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMP,
    resolution_notes TEXT
);

-- Indexes
CREATE INDEX idx_leads_project_id ON leads(project_id);
CREATE INDEX idx_leads_email ON leads(email);
CREATE INDEX idx_leads_status ON leads(status);
CREATE INDEX idx_email_logs_project_id ON email_logs(project_id);
CREATE INDEX idx_email_logs_lead_id ON email_logs(lead_id);
CREATE INDEX idx_email_logs_source_type ON email_logs(source_type);
CREATE INDEX idx_replies_project_id ON replies(project_id);
CREATE INDEX idx_video_topics_project ON video_topics(project_id);
CREATE INDEX idx_video_topics_used ON video_topics(used);
CREATE INDEX idx_videos_project ON videos(project_id);
CREATE INDEX idx_videos_status ON videos(status);
CREATE INDEX idx_video_performance_video ON video_performance(video_id);
CREATE INDEX idx_social_accounts_project ON social_accounts(project_id);
CREATE INDEX idx_suppression_list_email ON suppression_list(email);
CREATE INDEX idx_error_logs_severity ON error_logs(severity);
CREATE INDEX idx_error_logs_resolved ON error_logs(resolved);

-- Trigger for updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_projects_updated_at BEFORE UPDATE ON projects
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Users (auth)
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    name VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'user',
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Email Warmup tracking
CREATE TABLE IF NOT EXISTS email_warmup (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    current_volume INTEGER NOT NULL DEFAULT 10,
    target_volume INTEGER NOT NULL,
    started_at TIMESTAMP NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMP
);

-- Pre-aggregated daily stats for fast dashboard queries
CREATE TABLE IF NOT EXISTS project_daily_stats (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    date DATE NOT NULL,
    leads_scraped INTEGER DEFAULT 0,
    emails_sent INTEGER DEFAULT 0,
    opens INTEGER DEFAULT 0,
    clicks INTEGER DEFAULT 0,
    replies INTEGER DEFAULT 0,
    bounces INTEGER DEFAULT 0,
    unsubscribes INTEGER DEFAULT 0,
    conversions INTEGER DEFAULT 0,
    UNIQUE(project_id, date)
);

-- Lead activity log for audit trail
CREATE TABLE IF NOT EXISTS lead_activity_log (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    lead_id UUID NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
    activity_type VARCHAR(50) NOT NULL,
    details JSONB,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Daily engine counters for rate limits + API/cost caps (video pipeline)
CREATE TABLE IF NOT EXISTS engine_counters (
    date DATE NOT NULL,
    key VARCHAR(100) NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (date, key)
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_videos_content_hash ON videos(content_hash);
CREATE INDEX IF NOT EXISTS idx_lead_activity_lead ON lead_activity_log(lead_id);
CREATE INDEX IF NOT EXISTS idx_daily_stats_project_date ON project_daily_stats(project_id, date);
CREATE INDEX IF NOT EXISTS idx_warmup_project ON email_warmup(project_id);
