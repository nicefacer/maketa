"""
Script quality + brand-safety gate (Tier 3, item 9).

Runs before a script is voiced/rendered/posted. Deterministic checks (banned
claims, length, structure) so nothing embarrassing or non-compliant goes public.
"""
import re
from typing import Dict, List

from app.core.config import settings

_URL_RE = re.compile(r"https?://\S+")
_PLACEHOLDER_RE = re.compile(r"\[[A-Z ]{2,}\]|\{[a-z_]+\}")


def _banned_words() -> List[str]:
    return [w.strip().lower() for w in (settings.SCRIPT_BANNED_WORDS or "").split(",") if w.strip()]


def check_script(script_text: str, title: str = "") -> Dict:
    """Return {ok, issues[]} for a generated script/title."""
    issues: List[str] = []
    text = (script_text or "").strip()
    combined = f"{title}\n{text}".lower()

    if len(text) < 40:
        issues.append("script too short (<40 chars)")
    # ~ hard cap so a runaway generation can't produce a 5-minute wall of text
    if len(text) > 2000:
        issues.append("script too long (>2000 chars)")

    for w in _banned_words():
        if w and w in combined:
            issues.append(f"banned claim: '{w}'")

    if _PLACEHOLDER_RE.search(text) or _PLACEHOLDER_RE.search(title or ""):
        issues.append("unfilled placeholder token present")

    # Fabricated-precision guard: specific dollar/percent guarantees read as claims
    if re.search(r"\bguarantee(d|s)?\b", combined) and re.search(r"\$\d|\d+\s*%", combined):
        issues.append("specific guaranteed figure (earnings-claim risk)")

    return {"ok": not issues, "issues": issues}
