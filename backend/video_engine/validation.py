"""
Rendered-video validation (Tier 2, item 7).

Before a clip is posted to real brand accounts, confirm it's a valid mp4 with an
audio track and a sane duration/size. Uses ffprobe; degrades to a basic file check
if ffprobe is unavailable.
"""
import json
import os
import shutil
import subprocess
from typing import Dict

from app.core.config import settings


def validate_rendered_video(path: str) -> Dict:
    """Return {ok, reason, duration, has_audio, has_video, size_bytes}."""
    if not path or not os.path.exists(path):
        return {"ok": False, "reason": "file missing"}

    size = os.path.getsize(path)
    if size < 10 * 1024:  # < 10 KB is certainly broken
        return {"ok": False, "reason": f"file too small ({size} bytes)", "size_bytes": size}

    if not shutil.which("ffprobe"):
        # No ffprobe — accept a non-empty file but flag it as unverified
        return {"ok": True, "reason": "unverified (ffprobe missing)", "size_bytes": size,
                "duration": None, "has_audio": None, "has_video": None}

    try:
        out = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", path],
            capture_output=True, text=True, timeout=30,
        )
        data = json.loads(out.stdout or "{}")
    except Exception as e:
        return {"ok": False, "reason": f"ffprobe failed: {e}", "size_bytes": size}

    streams = data.get("streams", [])
    has_video = any(s.get("codec_type") == "video" for s in streams)
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    try:
        duration = float(data.get("format", {}).get("duration", 0) or 0)
    except (TypeError, ValueError):
        duration = 0.0

    reasons = []
    if not has_video:
        reasons.append("no video stream")
    if not has_audio:
        reasons.append("no audio stream")
    if duration < settings.MIN_VIDEO_DURATION_SEC:
        reasons.append(f"too short ({duration:.1f}s < {settings.MIN_VIDEO_DURATION_SEC}s)")
    if duration > settings.MAX_VIDEO_DURATION_SEC:
        reasons.append(f"too long ({duration:.1f}s > {settings.MAX_VIDEO_DURATION_SEC}s)")

    return {
        "ok": not reasons,
        "reason": "; ".join(reasons) if reasons else "valid",
        "duration": round(duration, 1),
        "has_audio": has_audio,
        "has_video": has_video,
        "size_bytes": size,
    }
