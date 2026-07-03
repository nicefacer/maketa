from typing import List, Optional
from datetime import datetime
import uuid
from app.core.database import db
from app.models.project import Project, ProjectCreate, ProjectUpdate, ProjectStatus


class ProjectService:
    @staticmethod
    async def create(project: ProjectCreate) -> Project:
        """Create a new project"""
        query = """
            INSERT INTO projects (name, project_type, campaign_prompt, daily_email_volume,
                                 sending_window_start, sending_window_end,
                                 video_niche, target_platforms, voice_id, daily_video_target,
                                 sources_config, email_templates,
                                 status, created_by, enable_calcom, enable_whatsapp,
                                 physical_address)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17)
            RETURNING *
        """
        row = await db.fetchrow(
            query,
            project.name,
            project.project_type.value,
            project.campaign_prompt,
            project.daily_email_volume,
            project.sending_window_start,
            project.sending_window_end,
            project.video_niche,
            project.target_platforms,
            project.voice_id,
            project.daily_video_target,
            project.sources_config or [],
            project.email_templates or [],
            ProjectStatus.draft.value,
            project.created_by,
            project.enable_calcom,
            project.enable_whatsapp,
            project.physical_address
        )
        return Project(**dict(row))

    @staticmethod
    async def get_all() -> List[Project]:
        """Get all projects"""
        query = "SELECT * FROM projects ORDER BY created_at DESC"
        rows = await db.fetch(query)
        return [Project(**dict(row)) for row in rows]

    @staticmethod
    async def get_by_type(project_type: str) -> List[Project]:
        """Get projects by type"""
        query = "SELECT * FROM projects WHERE project_type = $1 OR project_type = 'hybrid' ORDER BY created_at DESC"
        rows = await db.fetch(query, project_type)
        return [Project(**dict(row)) for row in rows]

    @staticmethod
    async def get(project_id: uuid.UUID) -> Optional[Project]:
        """Get a single project by ID"""
        query = "SELECT * FROM projects WHERE id = $1"
        row = await db.fetchrow(query, project_id)
        return Project(**dict(row)) if row else None

    @staticmethod
    async def update(project_id: uuid.UUID, project_update: ProjectUpdate) -> Optional[Project]:
        """Update a project"""
        update_fields = []
        values = []
        param_count = 1

        for field, value in project_update.model_dump(exclude_none=True).items():
            if field in ("name", "campaign_prompt", "daily_email_volume",
                         "sending_window_start", "sending_window_end",
                         "video_niche", "target_platforms", "voice_id", "daily_video_target",
                         "sources_config", "email_templates",
                         "enable_calcom", "enable_whatsapp",
                         "physical_address"):
                if field in ("sources_config", "email_templates"):
                    value = value if value is not None else []
                update_fields.append(f"{field} = ${param_count}")
                values.append(value)
                param_count += 1

        if not update_fields:
            return await ProjectService.get(project_id)

        values.append(project_id)
        query = f"""
            UPDATE projects 
            SET {', '.join(update_fields)}
            WHERE id = ${param_count}
            RETURNING *
        """
        row = await db.fetchrow(query, *values)
        return Project(**dict(row)) if row else None

    @staticmethod
    async def start(project_id: uuid.UUID) -> Optional[Project]:
        """Start a project"""
        query = """
            UPDATE projects 
            SET status = $1 
            WHERE id = $2
            RETURNING *
        """
        row = await db.fetchrow(query, ProjectStatus.active.value, project_id)
        return Project(**dict(row)) if row else None

    @staticmethod
    async def pause(project_id: uuid.UUID) -> Optional[Project]:
        """Pause a project"""
        query = """
            UPDATE projects 
            SET status = $1 
            WHERE id = $2
            RETURNING *
        """
        row = await db.fetchrow(query, ProjectStatus.paused.value, project_id)
        return Project(**dict(row)) if row else None

    @staticmethod
    async def stop(project_id: uuid.UUID) -> Optional[Project]:
        """Stop a project"""
        query = """
            UPDATE projects 
            SET status = $1 
            WHERE id = $2
            RETURNING *
        """
        row = await db.fetchrow(query, ProjectStatus.stopped.value, project_id)
        return Project(**dict(row)) if row else None

    @staticmethod
    async def delete(project_id: uuid.UUID) -> bool:
        """Delete a project"""
        query = "DELETE FROM projects WHERE id = $1"
        result = await db.execute(query, project_id)
        return result == "DELETE 1"
