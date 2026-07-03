"""
Stage 2 - Text-to-Speech voiceover
Uses edge-tts (free, no API key) to render script to MP3
"""
import os
from typing import Optional
from video_engine.config import VideoEngineConfig as cfg


async def render_tts(script_text: str, voice_id: str = None,
                     output_path: str = None) -> Optional[str]:
    """
    Render script text to MP3 using edge-tts.
    Returns path to output audio file, or None on failure.
    """
    if voice_id is None:
        voice_id = cfg.DEFAULT_VOICE_ID

    if output_path is None:
        os.makedirs(cfg.AUDIO_DIR, exist_ok=True)
        filename = f"voice_{hash(script_text)}.mp3"
        output_path = os.path.join(cfg.AUDIO_DIR, filename)

    try:
        import edge_tts

        communicate = edge_tts.Communicate(script_text, voice_id)
        await communicate.save(output_path)
        print(f"[tts_render] Saved audio to {output_path}")
        return output_path

    except ImportError:
        print("[tts_render] edge-tts not installed. Install with: pip install edge-tts")
        return None
    except Exception as e:
        print(f"[tts_render] TTS failed: {e}")
        return None
