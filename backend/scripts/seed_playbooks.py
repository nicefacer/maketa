"""
Seed the three niche playbooks as ready-to-run projects.

Each playbook creates a project with its campaign/discovery prompt and its tailored
6-email sequence pre-loaded. Sources default to prompt-driven US discovery (no URLs).

Usage (from the backend/ directory, with the DB reachable):
    python scripts/seed_playbooks.py --created-by you@email.com \
        --physical-address "123 Main St, Suite 100, City, ST 12345"

    # only one niche:
    python scripts/seed_playbooks.py --created-by you@email.com --only crypto_data
"""
import argparse
import asyncio
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import db  # noqa: E402
from app.models.project import ProjectCreate  # noqa: E402
from app.services.project_service import ProjectService  # noqa: E402

PLAYBOOK_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "playbooks")


async def seed(files, created_by, physical_address):
    await db.connect()
    created = []
    try:
        for path in files:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)

            payload = {
                "name": data["name"],
                "project_type": data.get("project_type", "email"),
                "campaign_prompt": data.get("campaign_prompt"),
                "daily_email_volume": data.get("daily_email_volume"),
                "sending_window_start": data.get("sending_window_start"),
                "sending_window_end": data.get("sending_window_end"),
                "video_niche": data.get("video_niche"),
                "target_platforms": data.get("target_platforms"),
                "voice_id": data.get("voice_id", "en-US-JennyNeural"),
                "daily_video_target": data.get("daily_video_target", 1),
                "sources_config": [],  # default: prompt-driven US discovery
                "email_templates": data.get("email_templates", []),
                "created_by": created_by,
                "physical_address": physical_address or data.get("physical_address") or None,
            }
            payload = {k: v for k, v in payload.items() if v is not None}

            project = await ProjectService.create(ProjectCreate(**payload))
            created.append(project)
            print(f"  created {project.id}  {project.name}  ({project.project_type})")

            if project.project_type in ("email", "hybrid") and not payload.get("physical_address"):
                print("    ! no physical_address set — email sending will be blocked until you add one")
            allow = data.get("us_domain_allowlist")
            if allow:
                print(f"    tip: add to backend/.env  US_DOMAIN_ALLOWLIST={allow}")
    finally:
        await db.disconnect()
    return created


def main():
    ap = argparse.ArgumentParser(description="Seed niche playbook projects")
    ap.add_argument("--created-by", required=True, help="Admin email that owns the projects")
    ap.add_argument("--physical-address", default="", help="CAN-SPAM postal address for email footers")
    ap.add_argument("--only", default="", help="Seed a single playbook (e.g. crypto_data, section8, news)")
    args = ap.parse_args()

    if args.only:
        files = [os.path.join(PLAYBOOK_DIR, f"{args.only}.json")]
    else:
        files = sorted(glob.glob(os.path.join(PLAYBOOK_DIR, "*.json")))

    files = [f for f in files if os.path.exists(f)]
    if not files:
        print("No playbook files found.")
        return

    print(f"Seeding {len(files)} playbook(s)...")
    asyncio.run(seed(files, args.created_by, args.physical_address))
    print("Done.")


if __name__ == "__main__":
    main()
