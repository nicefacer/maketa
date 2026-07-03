import re
from MailChecker import MailChecker
import httpx
from typing import Dict
from app.core.config import settings


def is_disposable(email: str) -> bool:
    return not MailChecker.is_valid(email)


async def verify_email(email: str) -> Dict:
    if not email or not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email.strip()):
        return {"valid": False, "reason": "invalid_format", "score": 0}

    if is_disposable(email):
        return {"valid": False, "reason": "disposable_domain", "score": 0}

    reacher_url = getattr(settings, "REACHER_API_URL", None)
    if not reacher_url:
        return {"valid": False, "reason": "reacher_not_configured", "score": 0}

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{reacher_url}/v0/check_email",
                json={"to_email": email},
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
        return {"valid": True, "warning": "unverified_catch_all", "score": 50}
    if reachable == "unknown":
        return {"valid": True, "warning": "unable_to_verify", "score": 70}

    return {"valid": True, "score": 100}
