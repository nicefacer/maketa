from pydantic_settings import BaseSettings
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://user:password@localhost:5432/s8_outreach"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379"
    
    # AI (Claude or OpenAI) — legacy; still honored as a fallback
    ANTHROPIC_API_KEY: str = ""
    OPENAI_API_KEY: str = ""

    # Provider-agnostic LLM (recommended). Plug in ANY model:
    #   LLM_PROVIDER: auto | openai | anthropic | ollama   (auto = infer from keys)
    #   LLM_BASE_URL: OpenAI-compatible endpoint (OpenAI/OpenRouter/Groq/Together/
    #                 DeepSeek/Mistral/local Ollama http://localhost:11434/v1 ...)
    #   LLM_API_KEY / LLM_MODEL
    LLM_PROVIDER: str = "auto"
    LLM_BASE_URL: str = ""
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""
    
    # Email (Webmail SMTP)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_NAME: str = "Outreach"

    # Inbound mail (reply detection via IMAP)
    IMAP_HOST: str = ""
    IMAP_PORT: int = 993
    IMAP_USER: str = ""
    IMAP_PASSWORD: str = ""

    # Bounce threshold (%) that auto-pauses a project
    BOUNCE_THRESHOLD: float = 5.0

    # Optional shared secret required on inbound provider webhooks
    # (bounce / purchase). If set, callers must pass ?secret=... or X-Webhook-Secret.
    WEBHOOK_SECRET: str = ""

    # Fallback Email Providers
    MAILJET_API_KEY: str = ""
    MAILJET_SECRET_KEY: str = ""
    SMTP2GO_API_KEY: str = ""
    
    # Email Validation — self-hosted open-source Reacher backend (no API key).
    # Point this at your own Reacher container, e.g. http://localhost:8080
    REACHER_API_URL: str = ""
    # Optional header secret if your Reacher backend sets RCH_HEADER_SECRET
    REACHER_HEADER_SECRET: str = ""
    # When true, Reacher must confirm a mailbox before a lead is validated.
    # No soft-pass: if Reacher is unset/unreachable, the lead is NOT validated.
    STRICT_VERIFICATION: bool = True

    # Scraping — open-source ScrapeGraphAI uses your existing LLM key.
    # Provider is inferred from which key is set (OpenAI preferred, else Anthropic).
    SCRAPING_MODEL: str = "gpt-4o-mini"

    # Source discovery — when an admin gives only a prompt (no URLs), the engine
    # finds US sources itself. Preferred backend is a self-hosted open-source
    # SearXNG metasearch instance (no API key); falls back to a keyless DuckDuckGo
    # HTML query if SEARXNG_URL is unset.
    SEARXNG_URL: str = ""
    DISCOVERY_MAX_URLS: int = 15
    # Restrict discovered sources to US-oriented domains.
    DISCOVERY_US_ONLY: bool = True
    # Optional official-API source: Google Places (New) Text Search, US region-biased.
    # Returns real US business websites (property managers, REIAs, local firms) to
    # scrape for contact info. Requires a Google Cloud key with Places API enabled.
    GOOGLE_PLACES_API_KEY: str = ""
    # Optional MaxMind GeoLite2-Country DB for real domain geolocation.
    # If set (and geoip2 installed), non-US domains are resolved+rejected.
    GEOIP_DB_PATH: str = ""
    # Comma-separated extra domains to always allow / always block (US filter).
    US_DOMAIN_ALLOWLIST: str = ""
    US_DOMAIN_DENYLIST: str = ""

    # Company profile used to assess "how we qualify" when analyzing a grant.
    GRANT_COMPANY_PROFILE: str = (
        "We are a US-based for-profit technology company. We build open-source "
        "AI/crypto/blockchain data-analytics tooling (on-chain dashboards, treasury "
        "and token analytics), a faceless AI-generated news media platform covering "
        "AI, crypto, blockchain and traditional finance, and an automated outreach/"
        "marketing engine. Tech stack: Python, FastAPI, React, PostgreSQL. We are "
        "seeking funding for open-source tooling, web3/crypto data infrastructure, and "
        "public-interest media/journalism work."
    )

    # Application
    API_URL: str = "http://localhost:8000"
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ENVIRONMENT: str = "development"

    # Admin bootstrap + alerts
    ADMIN_EMAIL: str = ""
    ADMIN_PASSWORD: str = ""
    SLACK_WEBHOOK_URL: str = ""
    
    # Cal.com
    CALCOM_LINK: str = ""

    # Video Engine
    REDDIT_CLIENT_ID: str = ""
    REDDIT_CLIENT_SECRET: str = ""
    REDDIT_USER_AGENT: str = "s8-video-engine/1.0"
    PEXELS_API_KEY: str = ""
    # Distribution — self-hosted open-source Postiz (not the hosted SaaS).
    # POSTIZ_API_URL points at your own Postiz instance; the API key is issued
    # by that instance. POSTIZ_INTEGRATION_IDS is the comma-separated list of
    # channel/integration ids (connected inside the Postiz UI) to post to.
    POSTIZ_API_URL: str = ""
    POSTIZ_API_KEY: str = ""
    POSTIZ_INTEGRATION_IDS: str = ""

    # Video pipeline guardrails (Tier 3)
    MAX_VIDEO_POSTS_PER_PLATFORM_PER_DAY: int = 5
    MAX_SCRIPT_GENERATIONS_PER_DAY: int = 30   # caps LLM script-gen spend
    MAX_VIDEO_ATTEMPTS: int = 3                # per-video render/post retries
    MIN_VIDEO_DURATION_SEC: float = 5.0        # render validation bounds
    MAX_VIDEO_DURATION_SEC: float = 180.0
    # Comma-separated words that block a script from being rendered/posted
    SCRIPT_BANNED_WORDS: str = "guaranteed returns,get rich quick,risk-free,100% safe,ponzi"

    # CORS
    CORS_ORIGINS: list = ["http://localhost:3000", "http://localhost:8000"]
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
