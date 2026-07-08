"""
Video engine preflight / readiness checks (Tier 1).

Reports which stages are ready without running the pipeline: binaries (ffmpeg,
ffprobe), Python packages (edge-tts, faster-whisper, praw, playwright, anthropic),
API keys (Pexels), and the Postiz distribution target (config + optional reachability).
"""
import importlib.util
import shutil
import subprocess
from typing import Dict

import httpx

from video_engine.config import VideoEngineConfig as cfg
from app.core.config import settings


def _has_module(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def _binary(name: str) -> Dict:
    path = shutil.which(name)
    if not path:
        return {"ok": False, "detail": f"{name} not found on PATH"}
    try:
        out = subprocess.run([name, "-version"], capture_output=True, text=True, timeout=10)
        first = (out.stdout or out.stderr or "").splitlines()[:1]
        return {"ok": out.returncode == 0, "detail": (first[0] if first else path)}
    except Exception as e:
        return {"ok": False, "detail": f"{name} present but not runnable: {e}"}


async def check_readiness(ping_postiz: bool = True) -> Dict:
    """Return a per-stage readiness report + overall can_render / can_post flags."""
    checks: Dict[str, Dict] = {}

    # Stage 0 — trend discovery (all optional; pipeline degrades)
    checks["reddit"] = {
        "ok": bool(cfg.REDDIT_CLIENT_ID and cfg.REDDIT_CLIENT_SECRET and _has_module("praw")),
        "required": False,
        "detail": "praw + REDDIT_CLIENT_ID/SECRET" if _has_module("praw") else "pip install praw",
    }
    checks["tiktok_scan"] = {
        "ok": _has_module("playwright"), "required": False,
        "detail": "playwright" if _has_module("playwright") else "pip install playwright && playwright install chromium",
    }

    # Stage 1 — script generation (falls back to template without a key)
    checks["script_llm"] = {
        "ok": bool(settings.ANTHROPIC_API_KEY), "required": False,
        "detail": "ANTHROPIC_API_KEY set" if settings.ANTHROPIC_API_KEY else "no key — template fallback used",
    }

    # Stage 2 — voiceover (required to render)
    checks["tts"] = {
        "ok": _has_module("edge_tts"), "required": True,
        "detail": "edge-tts" if _has_module("edge_tts") else "pip install edge-tts",
    }

    # Stage 3 — captions (required to render)
    checks["captions"] = {
        "ok": _has_module("faster_whisper"), "required": True,
        "detail": "faster-whisper (model downloads on first use)" if _has_module("faster_whisper")
        else "pip install faster-whisper",
    }

    # Stage 4 — assembly (required to render)
    checks["ffmpeg"] = {**_binary("ffmpeg"), "required": True}
    checks["ffprobe"] = {**_binary("ffprobe"), "required": True}
    checks["broll"] = {
        "ok": bool(cfg.PEXELS_API_KEY), "required": False,
        "detail": "PEXELS_API_KEY set" if cfg.PEXELS_API_KEY else "no key — solid-color background fallback",
    }

    # Stage 5 — distribution (Postiz)
    postiz_configured = bool(cfg.POSTIZ_API_URL and cfg.POSTIZ_API_KEY and settings.POSTIZ_INTEGRATION_IDS)
    postiz_detail = "configured" if postiz_configured else "missing POSTIZ_API_URL/KEY/INTEGRATION_IDS"
    if postiz_configured and ping_postiz:
        try:
            async with httpx.AsyncClient() as client:
                r = await client.get(f"{cfg.POSTIZ_API_URL.rstrip('/')}/public/v1/integrations",
                                     headers={"Authorization": cfg.POSTIZ_API_KEY}, timeout=8)
            postiz_ok = r.status_code < 500
            postiz_detail = f"reachable (HTTP {r.status_code})" if postiz_ok else f"error HTTP {r.status_code}"
        except Exception as e:
            postiz_ok = False
            postiz_detail = f"unreachable: {type(e).__name__}"
    else:
        postiz_ok = postiz_configured
    checks["postiz"] = {"ok": postiz_ok, "required": False, "detail": postiz_detail}

    can_render = all(checks[k]["ok"] for k in ("tts", "captions", "ffmpeg", "ffprobe"))
    can_post = checks["postiz"]["ok"]
    missing_required = [k for k, v in checks.items() if v.get("required") and not v["ok"]]

    return {
        "can_render": can_render,
        "can_post": can_post,
        "missing_required": missing_required,
        "checks": checks,
    }
