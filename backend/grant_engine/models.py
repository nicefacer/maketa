"""Normalized opportunity representation shared by every source."""
import hashlib
import html
import re
from datetime import date
from typing import List, Optional


def make_opportunity_id(source: str, url: str = "", title: str = "") -> str:
    """Stable id from source + url (preferred) or source + title."""
    basis = (url or title or "").strip().lower()
    return f"{source}:" + hashlib.sha1(f"{source}|{basis}".encode()).hexdigest()[:16]


def normalize_opportunity(
    source: str,
    title: str,
    url: str = "",
    funder: str = "",
    description: str = "",
    source_kind: str = "other",
    eligibility_text: str = "",
    posted_date: Optional[str] = None,
    close_date: Optional[str] = None,
    award_floor: Optional[float] = None,
    award_ceiling: Optional[float] = None,
    tags: Optional[List[str]] = None,
    eligible_for_for_profit: Optional[bool] = None,
) -> dict:
    """Coerce a source-specific record into the canonical opportunity dict."""
    title = _clean(title)
    return {
        "opportunity_id": make_opportunity_id(source, url, title),
        "source": source,
        "source_kind": source_kind,
        "title": title[:500] or "Untitled opportunity",
        "funder": _clean(funder)[:255] or None,
        "url": (url or "").strip()[:1000] or None,
        "description_raw": _clean(description)[:5000] or None,
        "posted_date": _parse_date(posted_date),
        "close_date": _parse_date(close_date),
        "award_floor": award_floor,
        "award_ceiling": award_ceiling,
        "eligibility_text_raw": _clean(eligibility_text)[:5000] or None,
        "eligible_for_for_profit": eligible_for_for_profit,
        "tags": tags or [],
    }


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(text or "").strip())


def _parse_date(value) -> Optional[date]:
    if not value:
        return None
    if isinstance(value, date):
        return value
    s = str(value).strip()
    # Grants.gov style MMDDYYYY
    m = re.fullmatch(r"(\d{2})(\d{2})(\d{4})", s)
    if m:
        mm, dd, yyyy = m.groups()
        try:
            return date(int(yyyy), int(mm), int(dd))
        except ValueError:
            return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d"):
        try:
            from datetime import datetime
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            continue
    return None
