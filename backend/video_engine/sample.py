"""
Dry-run harness (Tier 1, item 1).

Renders ONE sample video from a fixed script through the real stages
(voice -> captions -> assembly), validates it, and optionally posts it via Postiz.
This is how you prove the pipeline actually produces a playable file end-to-end,
independent of trend discovery / LLM script generation.
"""
import uuid
from typing import Optional

from video_engine.config import VideoEngineConfig as cfg
from video_engine.preflight import check_readiness
from video_engine.validation import validate_rendered_video

SAMPLE_SCRIPT = (
    "Here's a quick test of the video engine. "
    "This clip was generated automatically from a script, with an AI voice, "
    "word-by-word captions, and stock background footage. "
    "If you can see and hear this, the pipeline works end to end."
)


async def render_sample(voice_id: Optional[str] = None, post: bool = False,
                        project_id: Optional[uuid.UUID] = None) -> dict:
    """Render (and optionally post) a single sample video. Returns a step report."""
    from video_engine.stage2_voice.tts_render import render_tts
    from video_engine.stage3_captions.transcribe_and_style import generate_captions
    from video_engine.stage4_assembly.fetch_broll import fetch_broll
    from video_engine.stage4_assembly.render_video import render_video

    report = {"steps": {}, "success": False}

    readiness = await check_readiness(ping_postiz=post)
    report["readiness"] = readiness
    if not readiness["can_render"]:
        report["error"] = f"cannot render — missing: {readiness['missing_required']}"
        return report

    voice_id = voice_id or cfg.DEFAULT_VOICE_ID

    audio_path = await render_tts(SAMPLE_SCRIPT, voice_id)
    report["steps"]["audio_path"] = audio_path
    if not audio_path:
        report["error"] = "TTS failed"
        return report

    captions_path = await generate_captions(audio_path)
    report["steps"]["captions_path"] = captions_path
    if not captions_path:
        report["error"] = "caption generation failed"
        return report

    broll = await fetch_broll(["technology", "abstract background", "city"])
    report["steps"]["broll_clips"] = len(broll)

    video_path = await render_video(audio_path, captions_path, broll)
    report["steps"]["video_path"] = video_path
    if not video_path:
        report["error"] = "render failed"
        return report

    validation = validate_rendered_video(video_path)
    report["validation"] = validation
    if not validation["ok"]:
        report["error"] = f"render invalid: {validation['reason']}"
        return report

    report["success"] = True

    if post:
        from video_engine.stage5_distribute.postiz_client import distribute_video
        results = await distribute_video(project_id or uuid.uuid4(), video_path,
                                         "Video engine test", ["postiz"])
        report["post_results"] = results

    return report
