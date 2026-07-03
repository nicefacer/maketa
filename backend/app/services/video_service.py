from typing import List, Optional
from datetime import datetime, date
import uuid
from app.core.database import db
from app.models.video import Video, VideoCreate, VideoTopic, VideoTopicCreate, VideoPerformance


class VideoService:
    @staticmethod
    async def create_topic(topic: VideoTopicCreate) -> VideoTopic:
        row = await db.fetchrow(
            """INSERT INTO video_topics (project_id, topic_text, source, raw_mentions, score)
               VALUES ($1, $2, $3, $4, $5) RETURNING *""",
            topic.project_id, topic.topic_text, topic.source,
            topic.raw_mentions, topic.score
        )
        return VideoTopic(**dict(row))

    @staticmethod
    async def get_topics(project_id: uuid.UUID, used: Optional[bool] = None) -> List[VideoTopic]:
        if used is not None:
            rows = await db.fetch(
                "SELECT * FROM video_topics WHERE project_id = $1 AND used = $2 ORDER BY score DESC",
                project_id, used
            )
        else:
            rows = await db.fetch(
                "SELECT * FROM video_topics WHERE project_id = $1 ORDER BY score DESC",
                project_id
            )
        return [VideoTopic(**dict(row)) for row in rows]

    @staticmethod
    async def get_unused_topics(project_id: uuid.UUID, limit: int = 10) -> List[VideoTopic]:
        rows = await db.fetch(
            "SELECT * FROM video_topics WHERE project_id = $1 AND used = false ORDER BY score DESC LIMIT $2",
            project_id, limit
        )
        return [VideoTopic(**dict(row)) for row in rows]

    @staticmethod
    async def create_video(video: VideoCreate) -> Video:
        row = await db.fetchrow(
            """INSERT INTO videos (project_id, topic_id, title, script_text)
               VALUES ($1, $2, $3, $4) RETURNING *""",
            video.project_id, video.topic_id, video.title, video.script_text
        )
        if video.topic_id:
            await db.execute("UPDATE video_topics SET used = true WHERE id = $1", video.topic_id)
        return Video(**dict(row))

    @staticmethod
    async def get_videos(project_id: uuid.UUID, status: Optional[str] = None) -> List[Video]:
        if status:
            rows = await db.fetch(
                "SELECT * FROM videos WHERE project_id = $1 AND status = $2 ORDER BY created_at DESC",
                project_id, status
            )
        else:
            rows = await db.fetch(
                "SELECT * FROM videos WHERE project_id = $1 ORDER BY created_at DESC",
                project_id
            )
        return [Video(**dict(row)) for row in rows]

    @staticmethod
    async def get_video(video_id: int) -> Optional[Video]:
        row = await db.fetchrow("SELECT * FROM videos WHERE id = $1", video_id)
        return Video(**dict(row)) if row else None

    @staticmethod
    async def update_video(video_id: int, updates: dict) -> Optional[Video]:
        fields = []
        values = []
        param = 1
        for key, val in updates.items():
            if val is not None:
                fields.append(f"{key} = ${param}")
                values.append(val)
                param += 1
        if not fields:
            return await VideoService.get_video(video_id)
        values.append(video_id)
        row = await db.fetchrow(
            f"UPDATE videos SET {', '.join(fields)} WHERE id = ${param} RETURNING *",
            *values
        )
        return Video(**dict(row)) if row else None

    @staticmethod
    async def get_all_videos() -> List[Video]:
        rows = await db.fetch("SELECT * FROM videos ORDER BY created_at DESC")
        return [Video(**dict(row)) for row in rows]

    @staticmethod
    async def get_performance(video_id: int) -> List[VideoPerformance]:
        rows = await db.fetch(
            "SELECT * FROM video_performance WHERE video_id = $1 ORDER BY pulled_at DESC",
            video_id
        )
        return [VideoPerformance(**dict(row)) for row in rows]

    @staticmethod
    async def record_performance(video_id: int, platform: str,
                                  views: int = 0, likes: int = 0,
                                  comments: int = 0, shares: int = 0,
                                  ctr: float = 0) -> VideoPerformance:
        row = await db.fetchrow(
            """INSERT INTO video_performance (video_id, platform, views, likes, comments, shares, ctr)
               VALUES ($1, $2, $3, $4, $5, $6, $7) RETURNING *""",
            video_id, platform, views, likes, comments, shares, ctr
        )
        return VideoPerformance(**dict(row))
