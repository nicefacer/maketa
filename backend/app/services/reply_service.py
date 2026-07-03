from typing import List, Optional
import uuid
from datetime import datetime
from app.core.database import db
from app.models.reply import Reply, ReplyCreate, ReplyUpdate, ReplyTag


class ReplyService:
    @staticmethod
    async def create(reply: ReplyCreate) -> Reply:
        """Create a new reply"""
        query = """
            INSERT INTO replies (lead_id, project_id, original_email_id, reply_content)
            VALUES ($1, $2, $3, $4)
            RETURNING *
        """
        row = await db.fetchrow(
            query,
            reply.lead_id,
            reply.project_id,
            reply.original_email_id,
            reply.reply_content
        )
        
        # Update lead status to replied
        await db.execute(
            "UPDATE leads SET status = 'replied' WHERE id = $1",
            reply.lead_id
        )
        
        # Update email log to mark as replied
        await db.execute(
            """UPDATE email_logs 
               SET replied = true, replied_at = NOW()
               WHERE id = $1""",
            reply.original_email_id
        )
        
        return Reply(**dict(row))

    @staticmethod
    async def get_by_project(project_id: uuid.UUID) -> List[Reply]:
        """Get all replies for a project"""
        query = """
            SELECT * FROM replies 
            WHERE project_id = $1 
            ORDER BY received_at DESC
        """
        rows = await db.fetch(query, project_id)
        return [Reply(**dict(row)) for row in rows]

    @staticmethod
    async def get(reply_id: uuid.UUID) -> Optional[Reply]:
        """Get a single reply by ID"""
        query = "SELECT * FROM replies WHERE id = $1"
        row = await db.fetchrow(query, reply_id)
        return Reply(**dict(row)) if row else None

    @staticmethod
    async def update(reply_id: uuid.UUID, reply_update: ReplyUpdate) -> Optional[Reply]:
        """Update a reply"""
        update_fields = []
        values = []
        param_count = 1

        if reply_update.tag is not None:
            update_fields.append(f"tag = ${param_count}")
            values.append(reply_update.tag.value)
            param_count += 1

        if reply_update.admin_response is not None:
            update_fields.append(f"admin_response = ${param_count}")
            values.append(reply_update.admin_response)
            param_count += 1
            update_fields.append(f"admin_responded_at = ${param_count}")
            values.append(datetime.utcnow())
            param_count += 1

        if reply_update.admin_responded_by is not None:
            update_fields.append(f"admin_responded_by = ${param_count}")
            values.append(reply_update.admin_responded_by)
            param_count += 1

        if not update_fields:
            return await ReplyService.get(reply_id)

        values.append(reply_id)
        query = f"""
            UPDATE replies 
            SET {', '.join(update_fields)}
            WHERE id = ${param_count}
            RETURNING *
        """
        row = await db.fetchrow(query, *values)
        return Reply(**dict(row)) if row else None

    @staticmethod
    async def get_untagged_replies(project_id: uuid.UUID) -> List[Reply]:
        """Get replies that haven't been tagged yet"""
        query = """
            SELECT * FROM replies 
            WHERE project_id = $1 AND tag IS NULL
            ORDER BY received_at DESC
        """
        rows = await db.fetch(query, project_id)
        return [Reply(**dict(row)) for row in rows]

    @staticmethod
    async def get_by_tag(project_id: uuid.UUID, tag: ReplyTag) -> List[Reply]:
        """Get replies by tag"""
        query = """
            SELECT * FROM replies 
            WHERE project_id = $1 AND tag = $2
            ORDER BY received_at DESC
        """
        rows = await db.fetch(query, project_id, tag.value)
        return [Reply(**dict(row)) for row in rows]
