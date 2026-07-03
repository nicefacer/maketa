"""
Stage 4 - Video assembly via ffmpeg
Composites: background clips -> audio -> burned .ass captions -> logo overlay
Outputs vertical 1080x1920 mp4
"""
import os
import subprocess
from typing import List, Optional
from video_engine.config import VideoEngineConfig as cfg


async def render_video(audio_path: str, captions_path: str,
                        broll_clips: List[str], output_path: str = None,
                        logo_path: str = None) -> Optional[str]:
    """
    Assemble final video using ffmpeg:
    - Background b-roll clips
    - Audio voiceover track
    - Burned-in .ass captions
    - Optional logo overlay
    Returns path to final mp4, or None on failure.
    """
    if output_path is None:
        os.makedirs(cfg.VIDEO_DIR, exist_ok=True)
        output_path = os.path.join(cfg.VIDEO_DIR, f"video_{hash(audio_path)}.mp4")

    if not broll_clips:
        # Create a solid color background if no b-roll
        broll_clips = ["color=c=black:s=1080x1920:d=60"]

    try:
        # Build ffmpeg filter complex
        if len(broll_clips) == 1 and broll_clips[0].startswith("color="):
            # Solid color fallback
            filter_parts = [
                f"[0:v]scale={cfg.VIDEO_WIDTH}:{cfg.VIDEO_HEIGHT}:force_original_aspect_ratio=decrease,pad={cfg.VIDEO_WIDTH}:{cfg.VIDEO_HEIGHT}:(ow-iw)/2:(oh-ih)/2[v0]",
            ]
            video_inputs = ""
            video_map = "[v0]"
        else:
            # Concatenate b-roll clips
            input_labels = []
            for i in range(len(broll_clips)):
                label = f"v{i}"
                filter_parts = [
                    f"[{i}:v]scale={cfg.VIDEO_WIDTH}:{cfg.VIDEO_HEIGHT}:force_original_aspect_ratio=decrease,pad={cfg.VIDEO_WIDTH}:{cfg.VIDEO_HEIGHT}:(ow-iw)/2:(oh-ih)/2,setpts=PTS-STARTPTS[{label}]",
                ]
                input_labels.append(label)

            concat_in = "".join(f"[{l}]" for l in input_labels)
            filter_parts.append(
                f"{concat_in}concat=n={len(input_labels)}:v=1:a=0,format=yuv420p[video]"
            )
            video_inputs = " ".join(f"-i {c}" for c in broll_clips)
            video_map = "[video]"

        # Audio from TTS
        filter_parts.append(f"[1:a]aformat=sample_fmts=fltp:sample_rates=44100:channel_layouts=stereo[audio]")

        # Burn captions
        filter_parts.append(f"{video_map}[audio]overlay=0:0,subtitles={captions_path}[out]")

        # Logo overlay if provided
        if logo_path and os.path.exists(logo_path):
            filter_parts.append(f"[out][2:v]overlay=W-w-20:H-h-20")

        filter_complex = ";".join(filter_parts)

        cmd = [
            "ffmpeg",
            "-y",
            *(["-i"] + [broll_clips[0]] if broll_clips[0].startswith("color=") else
              [item for pair in zip(["-i"] * len(broll_clips), broll_clips) for item in pair]),
            "-i", audio_path,
            *(["-i", logo_path] if logo_path and os.path.exists(logo_path) else []),
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "23",
            "-c:a", "aac",
            "-shortest",
            output_path,
        ]

        # Flatten cmd for subprocess
        flat_cmd = []
        for part in cmd:
            if isinstance(part, list):
                flat_cmd.extend(part)
            else:
                flat_cmd.append(part)

        result = subprocess.run(
            flat_cmd,
            capture_output=True,
            text=True,
            timeout=300,
        )

        if result.returncode != 0:
            print(f"[render_video] ffmpeg error: {result.stderr}")
            return None

        print(f"[render_video] Saved video to {output_path}")
        return output_path

    except FileNotFoundError:
        print("[render_video] ffmpeg not found. Install ffmpeg and add to PATH.")
        return None
    except subprocess.TimeoutExpired:
        print("[render_video] ffmpeg timed out after 5 minutes")
        return None
    except Exception as e:
        print(f"[render_video] Assembly failed: {e}")
        return None
