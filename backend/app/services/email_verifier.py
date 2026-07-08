"""
Email verification pipeline (all open-source, no paid SaaS):

  1. Format check         — regex
  2. MailChecker          — offline disposable/syntax blocklist (open source)
  3. Reacher              — self-hosted open-source backend, real SMTP mailbox check

In STRICT_VERIFICATION mode (default) Reacher is a hard-required stage: if it is
not configured or is unreachable, the address is NOT validated (fails closed).
Set STRICT_VERIFICATION=false to allow a MailChecker-only soft-pass when Reacher
is unavailable.
"""
import re
from MailChecker import MailChecker
import httpx
from typing import Dict
from app.core.config import settings


def is_disposable(email: str) -> bool:
    return not MailChecker.is_valid(email)


async def verify_email(email: str) -> Dict:
    # Stage 1 — format
    if not email or not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email.strip()):
        return {"valid": False, "reason": "invalid_format", "score": 0}

    # Stage 2 — MailChecker (offline, open source)
    if is_disposable(email):
        return {"valid": False, "reason": "disposable_domain", "score": 0}

    reacher_url = (getattr(settings, "REACHER_API_URL", "") or "").rstrip("/")
    strict = getattr(settings, "STRICT_VERIFICATION", True)

    # Stage 3 — Reacher (self-hosted, open source)
    if not reacher_url:
        if strict:
            # Hard-required stage: no Reacher, no validation.
            return {"valid": False, "reason": "reacher_required", "score": 0}
        # Soft-pass only when strict mode is explicitly disabled
        return {"valid": True, "warning": "unverified_no_service", "score": 60}

    headers = {}
    if getattr(settings, "REACHER_HEADER_SECRET", ""):
        headers["Authorization"] = settings.REACHER_HEADER_SECRET

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{reacher_url}/v0/check_email",
                json={"to_email": email},
                headers=headers,
                timeout=60.0,
            )
            result = resp.json()
    except httpx.TimeoutException:
        return {"valid": False, "reason": "reacher_timeout", "score": 0}
    except httpx.ConnectError:
        return {"valid": False, "reason": "reacher_unreachable", "score": 0}
    except Exception as e:
        return {"valid": False, "reason": f"reacher_error: {type(e).__name__}: {e}", "score": 0}

    reachable = result.get("is_reachable")

    if reachable == "invalid":
        return {"valid": False, "reason": "mailbox_not_found", "score": 0}
    if reachable == "risky":
        # Catch-all / accept-all domain — can't be confirmed.
        return {"valid": True, "warning": "unverified_catch_all", "score": 50}
    if reachable == "unknown":
        # Mail server wouldn't confirm or deny.
        return {"valid": True, "warning": "unable_to_verify", "score": 70}

    return {"valid": True, "score": 100}
