from pydantic_settings import BaseSettings
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://user:password@localhost:5432/s8_outreach"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379"
    
    # AI (Claude or OpenAI)
    ANTHROPIC_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    
    # Email (Webmail SMTP)
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    
    # Fallback Email Providers
    MAILJET_API_KEY: str = ""
    MAILJET_SECRET_KEY: str = ""
    SMTP2GO_API_KEY: str = ""
    
    # Email Validation (self-hosted Reacher)
    REACHER_API_URL: str = ""
    
    # Application
    API_URL: str = "http://localhost:8000"
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ENVIRONMENT: str = "development"
    
    # Cal.com
    CALCOM_LINK: str = ""

    # Video Engine
    REDDIT_CLIENT_ID: str = ""
    REDDIT_CLIENT_SECRET: str = ""
    REDDIT_USER_AGENT: str = "s8-video-engine/1.0"
    PEXELS_API_KEY: str = ""
    POSTIZ_API_URL: str = ""
    POSTIZ_API_KEY: str = ""

    # CORS
    CORS_ORIGINS: list = ["http://localhost:3000", "http://localhost:8000"]
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
