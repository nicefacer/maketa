"""
Shared campaign logic used by both the Celery beat tasks and the manual
API trigger buttons, so they always behave identically.
"""
import uuid
from datetime import time

from app.core.database import db
from app.core.config import settings
from app.services.email_service import EmailSender, EmailThrottler, BounceMonitor
from app.services.email_personalizer import EmailPersonalizer


async def send_due_batch(project_id: uuid.UUID, interval_minutes: int = 15,
                         respect_window: bool = True) -> dict:
    """Send the currently-due slice of the email sequence for one project."""
    project = await db.fetchrow("SELECT * FROM projects WHERE id = $1", project_id)
    if not project:
        return {"error": "Project not found"}
    if project['status'] != 'active':
        return {"skipped": "project not active"}
    if project['project_type'] == 'video':
        return {"skipped": "video project"}

    if not await BounceMonitor().check_bounce_rate(project['id']):
        return {"skipped": "paused: bounce rate exceeded"}

    daily_volume = project['daily_email_volume'] or 200
    w_start = project['sending_window_start'] or time(9, 0)
    w_end = project['sending_window_end'] or time(21, 0)
    throttler = EmailThrottler(daily_volume, w_start, w_end)

    if respect_window and not throttler.is_in_sending_window():
        return {"skipped": "outside sending window"}

    sent_today = await db.fetchval(
        "SELECT COUNT(*) FROM email_logs WHERE project_id = $1 AND DATE(sent_at) = CURRENT_DATE",
        project['id']
    ) or 0
    remaining = daily_volume - sent_today
    if remaining <= 0:
        return {"skipped": "daily volume reached", "sent_today": sent_today}

    batch_size = min(remaining, throttler.batch_size_for_interval(interval_minutes))

    leads = await db.fetch(
        """SELECT * FROM leads
           WHERE project_id = $1
             AND validated = true
             AND status IN ('new', 'contacted')
             AND next_email_number <= 6
             AND (
                last_email_sent IS NULL
                OR last_email_sent <= NOW() - (CASE next_email_number
                    WHEN 2 THEN INTERVAL '3 days'
                    WHEN 3 THEN INTERVAL '6 days'
                    WHEN 4 THEN INTERVAL '10 days'
                    WHEN 5 THEN INTERVAL '14 days'
                    WHEN 6 THEN INTERVAL '21 days'
                    ELSE INTERVAL '0 days' END)
             )
           ORDER BY next_email_number ASC, score DESC, created_at ASC
           LIMIT $2""",
        project['id'], batch_size
    )

    sender = EmailSender()
    personalizer = EmailPersonalizer(api_key=settings.ANTHROPIC_API_KEY)

    sent = 0
    for lead in leads:
        number = lead['next_email_number']
        try:
            email = await personalizer.generate_email(dict(lead), dict(project), number)
            ok = await sender.send_email(
                lead['email'], email['subject'], email['body'],
                lead['id'], dict(project), email_number=number
            )
        except Exception as e:
            print(f"[sending] send failed for {lead['email']}: {e}")
            continue
        if ok:
            await db.execute(
                """UPDATE leads
                   SET status = 'contacted', next_email_number = next_email_number + 1, last_email_sent = NOW()
                   WHERE id = $1""",
                lead['id']
            )
            sent += 1

    return {"project_id": str(project_id), "attempted": len(leads), "sent": sent,
            "sent_today": sent_today + sent, "daily_volume": daily_volume}


async def scrape_and_store(project_id: uuid.UUID) -> dict:
    """Scrape a project's sources and store verified leads.

    Default: no URLs supplied → the engine discovers US sources from the campaign
    prompt. If the admin supplied explicit URLs (sources_config with urls), those
    are used instead.
    """
    from app.services.lead_scraper import LeadScraper
    from app.services.lead_service import LeadService
    from app.services.source_discovery import discover_source_urls

    project = await db.fetchrow("SELECT * FROM projects WHERE id = $1", project_id)
    if not project:
        return {"error": "Project not found"}

    campaign_prompt = project['campaign_prompt'] or ""
    sources_config = project['sources_config'] or []
    has_manual_urls = any((s.get("urls") for s in sources_config))

    discovered = 0
    if not has_manual_urls:
        # Prompt-driven discovery of US sources
        urls = await discover_source_urls(campaign_prompt)
        discovered = len(urls)
        if not urls:
            return {"project_id": str(project_id), "mode": "discovery",
                    "discovered_urls": 0, "leads_found": 0, "leads_added": 0,
                    "note": "No sources discovered — refine the prompt or configure SEARXNG_URL."}
        sources_config = [{"source_type": "discovered", "urls": urls, "prompt": campaign_prompt}]

    scraper = LeadScraper()
    leads = await scraper.scrape(sources_config, campaign_prompt)
    added = 0
    for lead_data in leads:
        if scraper.validate_email(lead_data.get('email', '')):
            try:
                lead = await LeadService.create_lead(project_id, lead_data)
                if lead:
                    added += 1
            except Exception:
                pass
    return {"project_id": str(project_id),
            "mode": "manual_urls" if has_manual_urls else "discovery",
            "discovered_urls": discovered,
            "leads_found": len(leads), "leads_added": added}
