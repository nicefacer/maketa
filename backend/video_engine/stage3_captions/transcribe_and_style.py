"""
Stage 3 - Caption generation
Uses faster-whisper to transcribe audio with word-level timestamps,
then generates styled .ass subtitle file with word-by-word highlight
"""
import os
from typing import Optional
from video_engine.config import VideoEngineConfig as cfg


async def generate_captions(audio_path: str, output_path: str = None) -> Optional[str]:
    """
    Transcribe audio with faster-whisper, output .ass subtitle file.
    Returns path to .ass file, or None on failure.
    """
    if output_path is None:
        os.makedirs(cfg.CAPTIONS_DIR, exist_ok=True)
        filename = os.path.basename(audio_path).replace(".mp3", ".ass")
        output_path = os.path.join(cfg.CAPTIONS_DIR, filename)

    try:
        from faster_whisper import WhisperModel

        model = WhisperModel(
            cfg.WHISPER_MODEL_SIZE,
            device="cpu",
            compute_type=cfg.WHISPER_COMPUTE_TYPE,
        )

        segments, _ = model.transcribe(audio_path, word_timestamps=True)

        ass_content = _build_ass_subtitles(segments)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(ass_content)

        print(f"[captions] Saved .ass captions to {output_path}")
        return output_path

    except ImportError:
        print("[captions] faster-whisper not installed. Install with: pip install faster-whisper")
        return None
    except Exception as e:
        print(f"[captions] Transcription failed: {e}")
        return None


def _build_ass_subtitles(segments) -> str:
    """Build styled .ass subtitle content with word-by-word highlight effect"""
    ass_header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,48,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,2,10,10,30,1
Style: Highlight,Arial,48,&H00FFDD00,&H000000FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,2,10,10,30,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    events = []
    for segment in segments:
        if segment.words:
            for word in segment.words:
                start = _secs_to_ass_time(word.start)
                end = _secs_to_ass_time(word.end)
                events.append(
                    f"Dialogue: 0,{start},{end},Highlight,,0,0,0,,{word.word}"
                )

    # Fallback if no word-level timestamps
    if not events:
        for segment in segments:
            start = _secs_to_ass_time(segment.start)
            end = _secs_to_ass_time(segment.end)
            events.append(
                f"Dialogue: 0,{start},{end},Default,,0,0,0,,{segment.text}"
            )

    return ass_header + "\n".join(events)


def _secs_to_ass_time(seconds: float) -> str:
    """Convert seconds to ASS time format H:MM:SS.cc"""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int((seconds - int(seconds)) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"
