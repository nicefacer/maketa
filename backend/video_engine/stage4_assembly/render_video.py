"""
Stage 4 - Video assembly via ffmpeg
Composites: background clips -> burned .ass captions -> audio voiceover -> optional logo
Outputs vertical 1080x1920 mp4.
"""
import os
import subprocess
from typing import List, Optional
from video_engine.config import VideoEngineConfig as cfg


def _escape_subs_path(path: str) -> str:
    """Escape a path for use inside ffmpeg's subtitles filter."""
    p = path.replace("\\", "/")
    # Escape the drive colon on Windows-style paths and any filter separators
    p = p.replace(":", "\\:")
    return p


async def render_video(audio_path: str, captions_path: str,
                       broll_clips: List[str], output_path: str = None,
                       logo_path: str = None) -> Optional[str]:
    """
    Assemble the final vertical video with ffmpeg. Returns the mp4 path or None.
    """
    if output_path is None:
        os.makedirs(cfg.VIDEO_DIR, exist_ok=True)
        output_path = os.path.join(cfg.VIDEO_DIR, f"video_{abs(hash(audio_path))}.mp4")

    W, H = cfg.VIDEO_WIDTH, cfg.VIDEO_HEIGHT
    real_clips = [c for c in (broll_clips or []) if c and not c.startswith("color=")]

    inputs: List[str] = []
    filters: List[str] = []

    if real_clips:
        for c in real_clips:
            inputs += ["-i", c]
        for i in range(len(real_clips)):
            filters.append(
                f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=increase,"
                f"crop={W}:{H},setsar=1,setpts=PTS-STARTPTS[v{i}]"
            )
        concat_in = "".join(f"[v{i}]" for i in range(len(real_clips)))
        filters.append(f"{concat_in}concat=n={len(real_clips)}:v=1:a=0[vbg]")
        audio_idx = len(real_clips)
    else:
        # Solid-color background via lavfi (must be declared with -f lavfi)
        inputs += ["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:d=90"]
        filters.append(f"[0:v]setsar=1[vbg]")
        audio_idx = 1

    inputs += ["-i", audio_path]

    # Burn captions onto the background
    if captions_path and os.path.exists(captions_path):
        filters.append(f"[vbg]subtitles='{_escape_subs_path(captions_path)}'[vcap]")
        last_label = "[vcap]"
    else:
        filters.append(f"[vbg]null[vcap]")
        last_label = "[vcap]"

    # Optional logo overlay (added as the final input)
    logo_idx = None
    if logo_path and os.path.exists(logo_path):
        inputs += ["-i", logo_path]
        logo_idx = audio_idx + 1
        filters.append(f"{last_label}[{logo_idx}:v]overlay=W-w-20:H-h-20[vout]")
        video_out = "[vout]"
    else:
        filters.append(f"{last_label}format=yuv420p[vout]")
        video_out = "[vout]"

    filter_complex = ";".join(filters)

    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", video_out,
        "-map", f"{audio_idx}:a",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest",
        "-r", str(cfg.FPS),
        output_path,
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if result.returncode != 0:
            print(f"[render_video] ffmpeg error: {result.stderr[-1500:]}")
            return None
        print(f"[render_video] Saved video to {output_path}")
        return output_path
    except FileNotFoundError:
        print("[render_video] ffmpeg not found. Install ffmpeg and add to PATH.")
        return None
    except subprocess.TimeoutExpired:
        print("[render_video] ffmpeg timed out")
        return None
    except Exception as e:
        print(f"[render_video] Assembly failed: {e}")
        return None
