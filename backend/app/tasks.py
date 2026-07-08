"""
Background tasks for scraping, sequenced email sending, reply polling and stats.
Run worker: celery -A app.celery_app worker --loglevel=info
Run beat:   celery -A app.celery_app beat --loglevel=info
"""
import asyncio
import uuid
from datetime import datetime

from celery.schedules import crontab

from app.celery_app import celery_app
from app.core.database import db

# How often the beat schedule fires the send task (minutes). Batch size is
# derived from this so the project's daily volume is spread across its window.
SEND_INTERVAL_MINUTES = 15


def run_async(coro):
    """Run an async coroutine from Celery's synchronous worker context."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ── Scrape Task ──────────────────────────────────────────────

@celery_app.task(bind=True, max_retries=3, default_retry_delay=300)
def scrape_project(self, project_id: str):
    """Scrape leads for a project (verification happens inside create_lead)."""
    from app.services.sending import scrape_and_store
    try:
        return run_async(scrape_and_store(uuid.UUID(project_id)))
    except Exception as e:
        run_async(_log_error("scrape_failed", str(e), "high", {"project_id": project_id}))
        raise self.retry(exc=e)


# ── Email Send Task (sequenced + throttled) ──────────────────

@celery_app.task(bind=True, max_retries=3, default_retry_delay=120)
def send_email_batch(self, project_id: str):
    """Send the due slice of the sequence for one project, respecting volume + window."""
    from app.services.sending import send_due_batch
    return run_async(send_due_batch(uuid.UUID(project_id), SEND_INTERVAL_MINUTES))


# ── Reply polling (IMAP) ─────────────────────────────────────

@celery_app.task
def poll_replies():
    """Pull unseen inbox messages and record any that match a known lead."""
    from app.services.imap_service import poll_inbox_for_replies
    return run_async(poll_inbox_for_replies())


# ── Daily Stats Rollup ──────────────────────────────────────

@celery_app.task
def update_daily_stats():
    """Roll up today's stats for all active projects."""
    async def _run():
        projects = await db.fetch("SELECT id FROM projects WHERE status = 'active'")
        today = datetime.utcnow().date()
        for p in projects:
            pid = p['id']
            row = await db.fetchrow(
                """SELECT
                    COUNT(DISTINCT l.id) as leads,
                    COUNT(DISTINCT el.id) as sent,
                    SUM(CASE WHEN el.opened THEN 1 ELSE 0 END) as opens,
                    SUM(CASE WHEN el.clicked THEN 1 ELSE 0 END) as clicks,
                    SUM(CASE WHEN el.replied THEN 1 ELSE 0 END) as replies,
                    SUM(CASE WHEN el.bounced THEN 1 ELSE 0 END) as bounces,
                    SUM(CASE WHEN el.unsubscribed THEN 1 ELSE 0 END) as unsubscribes,
                    SUM(CASE WHEN l.status = 'converted' THEN 1 ELSE 0 END) as conversions
                FROM leads l
                LEFT JOIN email_logs el ON l.id = el.lead_id AND DATE(el.sent_at) = $1
                WHERE l.project_id = $2""",
                today, pid
            )
            if row:
                await db.execute(
                    """INSERT INTO project_daily_stats
                       (project_id, date, leads_scraped, emails_sent, opens, clicks, replies, bounces, unsubscribes, conversions)
                       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                       ON CONFLICT (project_id, date) DO UPDATE SET
                       leads_scraped = EXCLUDED.leads_scraped,
                       emails_sent = EXCLUDED.emails_sent,
                       opens = EXCLUDED.opens,
                       clicks = EXCLUDED.clicks,
                       replies = EXCLUDED.replies,
                       bounces = EXCLUDED.bounces,
                       unsubscribes = EXCLUDED.unsubscribes,
                       conversions = EXCLUDED.conversions""",
                    pid, today, row['leads'] or 0, row['sent'] or 0,
                    row['opens'] or 0, row['clicks'] or 0, row['replies'] or 0,
                    row['bounces'] or 0, row['unsubscribes'] or 0, row['conversions'] or 0
                )
        return {"projects_updated": len(projects)}

    return run_async(_run())


# ── Fan-out tasks ────────────────────────────────────────────

@celery_app.task
def scrape_active_projects():
    async def _run():
        projects = await db.fetch(
            "SELECT id FROM projects WHERE status = 'active' AND project_type IN ('email','hybrid')")
        for p in projects:
            scrape_project.delay(str(p['id']))
        return {"projects_triggered": len(projects)}
    return run_async(_run())


@celery_app.task
def send_email_batches():
    async def _run():
        projects = await db.fetch(
            "SELECT id FROM projects WHERE status = 'active' AND project_type IN ('email','hybrid')")
        for p in projects:
            send_email_batch.delay(str(p['id']))
        return {"projects_triggered": len(projects)}
    return run_async(_run())


@celery_app.task
def check_domain_reputation():
    from app.services.error_service import DomainHealthMonitor
    async def _run():
        result = await DomainHealthMonitor().check_domain_reputation()
        return {"clean": result}
    return run_async(_run())


@celery_app.task
def run_video_pipelines():
    """Nightly: run the faceless-video pipeline for active video/hybrid projects."""
    from video_engine.run_daily import run_daily_pipeline
    async def _run():
        projects = await db.fetch(
            "SELECT id FROM projects WHERE status = 'active' AND project_type IN ('video','hybrid')")
        for p in projects:
            try:
                await run_daily_pipeline(p['id'])
            except Exception as e:
                await _log_error("video_pipeline_failed", str(e), "medium", {"project_id": str(p['id'])})
        return {"projects": len(projects)}
    return run_async(_run())


@celery_app.task
def run_video_feedback():
    from video_engine.run_daily import run_feedback_loop
    return run_async(run_feedback_loop())


async def _log_error(error_type: str, message: str, severity: str, context: dict):
    try:
        await db.execute(
            """INSERT INTO error_logs (error_type, error_message, severity, context)
               VALUES ($1, $2, $3, $4)""",
            error_type, message, severity, context
        )
    except Exception:
        pass


# ── Beat schedule ────────────────────────────────────────────

@celery_app.on_after_configure.connect
def setup_periodic_tasks(sender, **kwargs):
    # Scrape active email projects every 6 hours
    sender.add_periodic_task(6 * 3600, scrape_active_projects.s(), name="scrape-active-projects")
    # Send due sequence emails on a fixed cadence (throttling handled per project)
    sender.add_periodic_task(SEND_INTERVAL_MINUTES * 60, send_email_batches.s(), name="send-email-batches")
    # Poll inbox for replies every 10 minutes
    sender.add_periodic_task(10 * 60, poll_replies.s(), name="poll-replies")
    # Roll up daily stats every 30 minutes so the dashboard stays fresh
    sender.add_periodic_task(30 * 60, update_daily_stats.s(), name="update-daily-stats")
    # Domain reputation check weekly (Sunday 2am)
    sender.add_periodic_task(crontab(hour=2, minute=0, day_of_week=0),
                             check_domain_reputation.s(), name="check-domain-reputation")
    # Video pipeline nightly (2:30am) + feedback loop (4am)
    sender.add_periodic_task(crontab(hour=2, minute=30), run_video_pipelines.s(), name="run-video-pipelines")
    sender.add_periodic_task(crontab(hour=4, minute=0), run_video_feedback.s(), name="run-video-feedback")
