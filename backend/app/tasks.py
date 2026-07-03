"""
Background tasks for scraping, email sending, and daily stats.
Run worker: celery -A app.celery_app worker --loglevel=info
Run beat:   celery -A app.celery_app beat --loglevel=info
"""
import asyncio
import uuid
from datetime import datetime, timedelta
from typing import Optional

from app.celery_app import celery_app
from app.core.database import db
from app.core.config import settings


def run_async(coro):
    """Run async function in sync context"""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ── Scrape Task ──────────────────────────────────────────────

@celery_app.task(bind=True, max_retries=3, default_retry_delay=300)
def scrape_project(self, project_id: str):
    """Scrape leads for a project"""
    from app.services.lead_scraper import LeadScraper
    from app.services.lead_service import LeadService

    async def _run():
        project = await db.fetchrow("SELECT * FROM projects WHERE id = $1", uuid.UUID(project_id))
        if not project:
            return {"error": "Project not found"}

        config = project['sources_config'] or []
        prompt = project['campaign_prompt'] or ""

        scraper = LeadScraper()
        leads = await scraper.scrape(config, prompt)
        count = 0
        for lead_data in leads:
            if scraper.validate_email(lead_data.get('email', '')):
                try:
                    await LeadService.create_lead(project['id'], lead_data)
                    count += 1
                except Exception:
                    pass
        return {"project_id": project_id, "leads_found": len(leads), "leads_added": count}

    return run_async(_run())


# ── Email Send Task ──────────────────────────────────────────

@celery_app.task(bind=True, max_retries=5, default_retry_delay=60)
def send_email_batch(self, project_id: str, batch_size: int = 20):
    """Send a batch of emails for a project"""
    from app.services.email_service import EmailSender
    from app.services.email_personalizer import EmailPersonalizer

    async def _run():
        project = await db.fetchrow("SELECT * FROM projects WHERE id = $1", uuid.UUID(project_id))
        if not project or project['status'] != 'active':
            return {"error": "Project not active"}

        # Get leads ready for contact
        leads = await db.fetch(
            """SELECT * FROM leads
               WHERE project_id = $1 AND status = 'new' AND validated = true
               AND next_email_number <= 6
               ORDER BY score DESC, created_at ASC
               LIMIT $2""",
            uuid.UUID(project_id), batch_size
        )

        sender = EmailSender()
        personalizer = EmailPersonalizer(api_key=settings.ANTHROPIC_API_KEY)

        sent = 0
        for lead in leads:
            email = personalizer.generate_email(dict(lead), dict(project), lead['next_email_number'])
            success = await sender.send_email(
                lead['email'], email['subject'], email['body'],
                lead['id'], dict(project)
            )
            if success:
                await db.execute(
                    "UPDATE leads SET status = 'contacted', next_email_number = next_email_number + 1, last_email_sent = NOW() WHERE id = $1",
                    lead['id']
                )
                sent += 1

        return {"project_id": project_id, "batch_size": batch_size, "sent": sent}

    return run_async(_run())


# ── Daily Stats Rollup ──────────────────────────────────────

@celery_app.task
def update_daily_stats():
    """Roll up daily stats for all active projects"""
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


# ── Scheduled Tasks ──────────────────────────────────────────

from celery.schedules import crontab

@celery_app.on_after_configure.connect
def setup_periodic_tasks(sender, **kwargs):
    # Scrape active projects every 6 hours
    sender.add_periodic_task(
        6 * 3600, scrape_active_projects.s(),
        name="scrape-active-projects"
    )
    # Send emails in batches every 15 minutes
    sender.add_periodic_task(
        15 * 60, send_email_batches.s(),
        name="send-email-batches"
    )
    # Roll up daily stats at midnight
    sender.add_periodic_task(
        crontab(hour=0, minute=0), update_daily_stats.s(),
        name="update-daily-stats"
    )
    # Check domain reputation weekly (Sunday at 2am)
    sender.add_periodic_task(
        crontab(hour=2, minute=0, day_of_week=0),
        check_domain_reputation.s(),
        name="check-domain-reputation"
    )


@celery_app.task
def scrape_active_projects():
    """Scrape all active projects"""
    async def _run():
        projects = await db.fetch("SELECT id FROM projects WHERE status = 'active'")
        for p in projects:
            scrape_project.delay(str(p['id']))
        return {"projects_triggered": len(projects)}
    return run_async(_run())


@celery_app.task
def send_email_batches():
    """Send email batches for all active projects"""
    async def _run():
        projects = await db.fetch("SELECT id FROM projects WHERE status = 'active'")
        for p in projects:
            send_email_batch.delay(str(p['id']))
        return {"projects_triggered": len(projects)}
    return run_async(_run())


@celery_app.task
def check_domain_reputation():
    """Check domain blacklist status"""
    from app.services.error_service import DomainHealthMonitor
    async def _run():
        monitor = DomainHealthMonitor()
        result = await monitor.check_domain_reputation()
        return {"clean": result}
    return run_async(_run())
