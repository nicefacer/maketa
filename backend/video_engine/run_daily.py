"""
Daily orchestrator for the faceless video content engine.
Runs Stage 0 -> 5 as one cron job for a given project, with preflight gating,
per-stage error handling, render validation, idempotency, and rate/cost caps.
"""
import hashlib
import re
import uuid
from datetime import datetime

from app.core.database import db
from app.core.config import settings
from app.models.project import Project
from app.models.video import VideoTopicCreate, VideoCreate
from app.services.video_service import VideoService
from app.services import engine_limits
from video_engine.config import VideoEngineConfig as cfg, load_niches
from video_engine.preflight import check_readiness
from video_engine.validation import validate_rendered_video
from video_engine.quality import check_script
from video_engine.errors import mark_video_failed, log_stage_error

from video_engine.stage0_trends.reddit_scan import scan_reddit
from video_engine.stage0_trends.autocomplete_scan import scan_autocomplete
from video_engine.stage0_trends.tiktok_trend_scan import scan_tiktok_trends
from video_engine.stage0_trends.news_ingest import ingest_news
from video_engine.stage0_trends.score_and_cluster import score_and_cluster
from video_engine.stage1_script.generate_script import generate_script
from video_engine.stage2_voice.tts_render import render_tts
from video_engine.stage3_captions.transcribe_and_style import generate_captions
from video_engine.stage4_assembly.fetch_broll import fetch_broll
from video_engine.stage4_assembly.render_video import render_video
from video_engine.stage6_feedback.pull_analytics import pull_all_performance


def _content_hash(script_text: str) -> str:
    norm = re.sub(r"\s+", " ", (script_text or "").strip().lower())
    return hashlib.sha256(norm.encode()).hexdigest()


def _select_niche(niches: dict, project) -> tuple:
    """Match a project to a niche block by its video_niche text."""
    text = (getattr(project, "video_niche", "") or "").lower()

    # Direct key match (e.g. video_niche contains 'crypto_data')
    for key in niches:
        if key.lower() in text:
            return key, niches[key]

    # Keyword heuristics
    keymap = {
        "section8": ["section 8", "section8", "landlord", "real estate", "rental", "reia"],
        "crypto_data": ["crypto", "blockchain", "on-chain", "onchain", "web3", "defi", "token", "analytics"],
        "news": ["news", "breaking", "media", "newsletter"],
    }
    for key, words in keymap.items():
        if key in niches and any(w in text for w in words):
            return key, niches[key]

    # Default: first defined niche
    first = next(iter(niches))
    return first, niches[first]


async def run_daily_pipeline(project_id: uuid.UUID) -> dict:
    """
    Run the full video pipeline for a project:
    Stage 0 (trends) -> Stage 1 (script) -> Stage 2 (voice) -> Stage 3 (captions)
    -> Stage 4 (assembly) -> Stage 5 (distribution)
    """
    result = {"stages": {}, "success": False, "error": None}

    try:
        # Load project
        project_row = await db.fetchrow("SELECT * FROM projects WHERE id = $1", project_id)
        if not project_row:
            return {**result, "error": "Project not found"}
        project = Project(**dict(project_row))

        niche = project.video_niche or "real estate investing"
        target = project.target_platforms or "tiktok,instagram,youtube"
        limit = project.daily_video_target or 1
        voice_id = project.voice_id or cfg.DEFAULT_VOICE_ID

        result["project"] = project.name

        # === Preflight: don't create broken videos if we can't render ===
        readiness = await check_readiness(ping_postiz=False)
        result["readiness"] = {"can_render": readiness["can_render"],
                               "can_post": readiness["can_post"],
                               "missing_required": readiness["missing_required"]}
        if not readiness["can_render"]:
            await log_stage_error("preflight",
                                  f"Pipeline blocked — missing: {readiness['missing_required']}",
                                  severity="high", project_id=project_id)
            return {**result, "error": f"Not ready to render: missing {readiness['missing_required']}"}

        # === Stage 0: Trend Discovery ===
        niches = load_niches()
        niche_key, seeds = _select_niche(niches, project)
        print(f"[orchestrator] Stage 0: Trend discovery for '{niche}' (niche='{niche_key}')")
        subreddits = seeds.get("subreddits") or ["realestateinvesting", "realestate", "investing"]
        seed_phrases = seeds.get("seed_phrases") or [niche, "section 8", "rental property"]
        tiktok_category = seeds.get("tiktok_category", "business")
        topics = []

        reddit_topics = await scan_reddit(subreddits)
        topics.extend(reddit_topics)
        result["stages"]["reddit"] = len(reddit_topics)

        autocomplete_topics = await scan_autocomplete(seed_phrases)
        topics.extend(autocomplete_topics)
        result["stages"]["autocomplete"] = len(autocomplete_topics)

        tiktok_topics = await scan_tiktok_trends(tiktok_category)
        topics.extend(tiktok_topics)
        result["stages"]["tiktok"] = len(tiktok_topics)

        news_topics = await ingest_news()
        topics.extend(news_topics)
        result["stages"]["news"] = len(news_topics)

        scored = await score_and_cluster(str(project_id), topics, niche_key)
        result["stages"]["scored_topics"] = len(scored)

        # Store scored topics in DB
        for t in scored[:limit * 3]:
            await VideoService.create_topic(VideoTopicCreate(
                project_id=project_id,
                topic_text=t["topic_text"],
                source=t.get("source", "unknown"),
                raw_mentions=t.get("raw_mentions", 1),
                score=t.get("score", 0),
            ))

        if not scored:
            return {**result, "error": "No topics found"}

        # === Stage 1: Script Generation (cost-capped + quality-gated) ===
        print("[orchestrator] Stage 1: Script generation")
        scripts = []
        for topic in scored:
            if len(scripts) >= limit:
                break
            if not await engine_limits.can_generate_script():
                await log_stage_error("script", "Daily script-generation cap reached", "low", project_id=project_id)
                break
            try:
                script = await generate_script(topic, niche_key, voice_id, niche_cfg=seeds)
            except Exception as e:
                await log_stage_error("script", f"generation error: {e}", project_id=project_id)
                continue
            await engine_limits.record_script_generation()
            if not script:
                continue
            # Quality / brand-safety gate — nothing embarrassing goes public
            q = check_script(script.get("script", ""), script.get("title", ""))
            if not q["ok"]:
                await log_stage_error("quality", f"script rejected: {q['issues']}", "medium", project_id=project_id)
                continue
            scripts.append(script)
        result["stages"]["scripts"] = len(scripts)
        if not scripts:
            return {**result, "error": "No usable scripts (cap, errors, or quality gate)"}

        # === Stage 2-4: produce one video per script, fail-soft per stage ===
        videos_created = 0
        can_post = readiness["can_post"]
        for i, script in enumerate(scripts):
            script_text = script.get("script", "")
            title = script.get("title", "Untitled")
            chash = _content_hash(script_text)

            # Idempotency: don't re-produce a script we already rendered/posted
            dup = await db.fetchrow(
                """SELECT id FROM videos WHERE project_id = $1 AND content_hash = $2
                   AND status IN ('rendered', 'posted') LIMIT 1""",
                project_id, chash)
            if dup:
                result["stages"]["skipped_duplicate"] = result["stages"].get("skipped_duplicate", 0) + 1
                continue

            video = await VideoService.create_video(VideoCreate(
                project_id=project_id, title=title, script_text=script_text))
            await VideoService.update_video(video.id, {"content_hash": chash, "attempts": 1})

            # Stage 2: Voiceover
            try:
                audio_path = await render_tts(script_text, voice_id)
            except Exception as e:
                await mark_video_failed(video.id, "voice", f"TTS error: {e}", project_id); continue
            if not audio_path:
                await mark_video_failed(video.id, "voice", "TTS produced no audio", project_id); continue
            await VideoService.update_video(video.id, {"audio_path": audio_path})
            result["stages"]["voiceover"] = result["stages"].get("voiceover", 0) + 1

            # Stage 3: Captions
            try:
                captions_path = await generate_captions(audio_path)
            except Exception as e:
                await mark_video_failed(video.id, "captions", f"caption error: {e}", project_id); continue
            if not captions_path:
                await mark_video_failed(video.id, "captions", "no captions produced", project_id); continue
            await VideoService.update_video(video.id, {"status": "captioned"})
            result["stages"]["captions"] = result["stages"].get("captions", 0) + 1

            # Stage 4: Assembly
            keywords = seeds.get("broll_keywords") or [niche.split(",")[0], "money", "success"]
            try:
                broll_clips = await fetch_broll(keywords)
                video_path = await render_video(audio_path, captions_path, broll_clips)
            except Exception as e:
                await mark_video_failed(video.id, "assembly", f"render error: {e}", project_id); continue
            if not video_path:
                await mark_video_failed(video.id, "assembly", "render produced no file", project_id); continue

            # Render validation — never post a broken clip
            v = validate_rendered_video(video_path)
            if not v["ok"]:
                await mark_video_failed(video.id, "validation", f"invalid render: {v['reason']}", project_id); continue
            await VideoService.update_video(video.id, {
                "video_path": video_path, "status": "rendered",
                "duration_seconds": int(v.get("duration") or 0)})
            videos_created += 1

            # Stage 5: Distribution (per-platform rate-capped)
            if not can_post:
                result["stages"]["post_skipped_not_configured"] = result["stages"].get("post_skipped_not_configured", 0) + 1
                continue
            platforms = [p.strip() for p in target.split(",") if p.strip()]
            allowed = [p for p in platforms if await engine_limits.can_post_to_platform(p)]
            if not allowed:
                await log_stage_error("distribute", "per-platform daily post cap reached",
                                      "low", project_id=project_id, video_id=video.id)
                continue
            try:
                from video_engine.stage5_distribute.postiz_client import distribute_video
                post_results = await distribute_video(project_id, video_path, title, allowed)
            except Exception as e:
                await mark_video_failed(video.id, "distribute", f"postiz error: {e}", project_id); continue
            posted = [r for r in post_results if r.get("success")]
            if posted:
                post_id = next((r.get("post_id") for r in posted if r.get("post_id")), None)
                updates = {"status": "posted", "posted_at": datetime.utcnow()}
                if post_id:
                    updates["postiz_post_id"] = post_id
                await VideoService.update_video(video.id, updates)
                for p in allowed:
                    await engine_limits.record_post(p)
                result["stages"]["distributed"] = result["stages"].get("distributed", 0) + len(posted)
            else:
                await mark_video_failed(video.id, "distribute", f"no successful post: {post_results}", project_id)

        result["videos_created"] = videos_created
        result["success"] = True

    except Exception as e:
        print(f"[orchestrator] Pipeline failed: {e}")
        result["error"] = str(e)

    return result


async def run_feedback_loop():
    """Nightly job to pull analytics from Postiz"""
    print("[orchestrator] Running feedback loop")
    return await pull_all_performance()
