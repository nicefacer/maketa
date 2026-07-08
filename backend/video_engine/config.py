"""
Video Engine Configuration
Pulls from app core settings + env vars
"""
import os
from app.core.config import settings

_NICHES_PATH = os.path.join(os.path.dirname(__file__), "config", "niches.yaml")

# Fallback used if the YAML file or PyYAML is unavailable.
_DEFAULT_NICHES = {
    "course": {
        "subreddits": ["realestateinvesting", "realestate", "investing", "landlord", "passive_income"],
        "seed_phrases": ["section 8 investing", "rental property cash flow", "real estate passive income"],
        "tiktok_category": "business",
        "broll_keywords": ["real estate", "rental property", "money", "success"],
    },
}


def load_niches() -> dict:
    """Load the niche seed config, falling back to sane defaults."""
    try:
        import yaml
        with open(_NICHES_PATH, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        if isinstance(data, dict) and data:
            return data
    except Exception as e:
        print(f"[video config] using default niches ({e})")
    return _DEFAULT_NICHES


class VideoEngineConfig:
    ANTHROPIC_API_KEY = getattr(settings, "ANTHROPIC_API_KEY", "")
    REDDIT_CLIENT_ID = getattr(settings, "REDDIT_CLIENT_ID", "")
    REDDIT_CLIENT_SECRET = getattr(settings, "REDDIT_CLIENT_SECRET", "")
    REDDIT_USER_AGENT = getattr(settings, "REDDIT_USER_AGENT", "s8-video-engine/1.0")
    PEXELS_API_KEY = getattr(settings, "PEXELS_API_KEY", "")
    POSTIZ_API_URL = getattr(settings, "POSTIZ_API_URL", "")
    POSTIZ_API_KEY = getattr(settings, "POSTIZ_API_KEY", "")

    # Output paths (relative to backend/)
    OUTPUT_DIR = "video_engine/output"
    AUDIO_DIR = f"{OUTPUT_DIR}/audio"
    CAPTIONS_DIR = f"{OUTPUT_DIR}/captions"
    VIDEO_DIR = f"{OUTPUT_DIR}/rendered"
    BROLL_DIR = f"{OUTPUT_DIR}/broll"

    # Voice
    DEFAULT_VOICE_ID = "en-US-JennyNeural"

    # Whisper
    WHISPER_MODEL_SIZE = "tiny"
    WHISPER_COMPUTE_TYPE = "int8"

    # Rendering
    VIDEO_WIDTH = 1080
    VIDEO_HEIGHT = 1920
    FPS = 30
