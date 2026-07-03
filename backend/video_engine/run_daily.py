"""
Daily orchestrator for the faceless video content engine.
Runs Stage 0 -> 5 as one cron job for a given project.
"""
import os
import uuid
from typing import Optional
from datetime import datetime

from app.core.database import db
from app.models.project import Project
from app.models.video import VideoTopicCreate, VideoCreate
from app.services.video_service import VideoService
from video_engine.config import VideoEngineConfig as cfg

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

        # === Stage 0: Trend Discovery ===
        print(f"[orchestrator] Stage 0: Trend discovery for '{niche}'")
        subreddits = ["realestateinvesting", "realestate", "investing",
                       "landlord", "passive_income"]
        topics = []

        reddit_topics = await scan_reddit(subreddits)
        topics.extend(reddit_topics)
        result["stages"]["reddit"] = len(reddit_topics)

        autocomplete_topics = await scan_autocomplete([niche, "section 8", "rental property"])
        topics.extend(autocomplete_topics)
        result["stages"]["autocomplete"] = len(autocomplete_topics)

        tiktok_topics = await scan_tiktok_trends("business")
        topics.extend(tiktok_topics)
        result["stages"]["tiktok"] = len(tiktok_topics)

        news_topics = await ingest_news()
        topics.extend(news_topics)
        result["stages"]["news"] = len(news_topics)

        scored = await score_and_cluster(str(project_id), topics, "course")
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

        # === Stage 1: Script Generation ===
        print("[orchestrator] Stage 1: Script generation")
        scripts = []
        for topic in scored[:limit]:
            script = await generate_script(topic, "course", voice_id)
            if script:
                scripts.append(script)
        result["stages"]["scripts"] = len(scripts)

        if not scripts:
            return {**result, "error": "No scripts generated"}

        # === Stage 2-4: For each script, produce a video ===
        videos_created = 0
        for i, script in enumerate(scripts[:limit]):
            print(f"[orchestrator] Processing script {i+1}/{min(limit, len(scripts))}")

            # Create video record
            video = await VideoService.create_video(VideoCreate(
                project_id=project_id,
                title=script.get("title", "Real Estate Investing"),
                script_text=script.get("script", ""),
            ))

            # Stage 2: Voiceover
            audio_path = await render_tts(script["script"], voice_id)
            if audio_path:
                await VideoService.update_video(video.id, {"audio_path": audio_path})
            result["stages"]["voiceover"] = result["stages"].get("voiceover", 0) + 1

            # Stage 3: Captions
            captions_path = None
            if audio_path:
                captions_path = await generate_captions(audio_path)
                if captions_path:
                    await VideoService.update_video(video.id, {"status": "captioned"})
            result["stages"]["captions"] = result["stages"].get("captions", 0) + 1

            # Stage 4: Assembly
            if audio_path and captions_path:
                # Extract keywords from script for b-roll
                keywords = [niche.split(",")[0], "real estate",
                            "rental property", "money", "success"]
                broll_clips = await fetch_broll(keywords)

                video_path = await render_video(
                    audio_path, captions_path, broll_clips
                )
                if video_path:
                    await VideoService.update_video(video.id, {
                        "video_path": video_path,
                        "status": "rendered",
                    })

                    # Stage 5: Distribution via per-project social accounts
                    from video_engine.stage5_distribute.postiz_client import distribute_video
                    platforms = [p.strip() for p in target.split(",")]
                    post_results = await distribute_video(
                        project_id, video_path,
                        script.get("title", "Real Estate Investing"),
                        platforms,
                    )
                    posted_platforms = [r["platform"] for r in post_results if r.get("success")]
                    if posted_platforms:
                        await VideoService.update_video(video.id, {
                            "status": "posted",
                            "posted_at": datetime.utcnow(),
                        })
                    result["stages"]["distributed"] = result["stages"].get("distributed", 0) + len(posted_platforms)

                    videos_created += 1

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
