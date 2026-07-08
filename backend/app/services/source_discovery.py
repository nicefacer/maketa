"""
Source discovery — turn an admin's plain-language niche/industry prompt into a set
of US-oriented source URLs to scrape, with no URLs supplied by the admin.

Flow:
  1. An LLM expands the campaign prompt into targeted, US-biased search queries.
  2. A search backend runs them: a self-hosted open-source SearXNG instance
     (SEARXNG_URL, JSON API, no key) if configured, else a keyless DuckDuckGo
     HTML query as a fallback.
  3. Results are de-duplicated and filtered to US-oriented domains.

The resulting URLs are then fed to the ScrapeGraphAI extractor exactly as if an
admin had supplied them.
"""
import json
import re
from typing import Dict, List
from urllib.parse import urlparse

import httpx

from app.core.config import settings

# Clear foreign country-code TLDs to drop when US-only is on. Generic TLDs
# (.com/.org/.net/.io/.co/.gov/.edu/.info/.biz) and .us are kept.
_NON_US_TLDS = {
    "uk", "ca", "au", "de", "fr", "in", "nz", "ie", "za", "nl", "es", "it",
    "br", "mx", "jp", "cn", "ru", "pl", "se", "no", "fi", "dk", "ch", "at",
    "be", "pt", "gr", "tr", "kr", "sg", "hk", "ph", "id", "my", "th", "vn",
    "ae", "sa", "il", "ng", "ke", "pk", "ua", "ro", "cz", "hu", "cl", "ar",
}

# US-affiliated TLDs get preference (ranked above generic gTLDs).
_US_TLDS = {"us", "gov", "mil", "edu"}

# Curated US-oriented lead sources — always allowed, ranked first.
# NOTE: crypto job boards / analytics sites are intentionally NOT here — they are
# global, so with DISCOVERY_US_ONLY on they are subject to the US filter like any
# other domain. To include them for the crypto niche, add them to US_DOMAIN_ALLOWLIST
# in .env (the crypto_data playbook lists exactly which ones).
_US_ALLOWLIST = {
    # Real estate / Section 8 / general US directories
    "reddit.com", "biggerpockets.com", "eventbrite.com", "meetup.com",
    "yelp.com", "craigslist.org", "zillow.com", "realtor.com", "trulia.com",
    "redfin.com", "nextdoor.com", "loopnet.com", "manta.com", "yellowpages.com",
    "bbb.org", "indeed.com", "angi.com", "thumbtack.com", "apartments.com",
}

# Never treat these as lead sources (search engines, help pages, mega-retail).
_BLOCK_DOMAINS = {
    "google.com", "bing.com", "duckduckgo.com", "youtube.com/results",
    "wikipedia.org", "facebook.com/help", "amazon.com", "pinterest.com",
}

# Simple in-process cache for GeoIP lookups (host -> country code or "").
_geo_cache: Dict[str, str] = {}


def _extra_domains(raw: str) -> set:
    return {d.strip().lower() for d in (raw or "").split(",") if d.strip()}


def _host(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().split(":")[0]
    except Exception:
        return ""


def _matches_domain(host: str, domains: set) -> bool:
    """True if host is, or is a subdomain of, any domain in the set."""
    return any(host == d or host.endswith("." + d) for d in domains)


def _geoip_country(host: str) -> str:
    """Resolve a host to a 2-letter country via MaxMind GeoLite2 (if configured).

    Returns "" when GeoIP is unavailable/unknown so callers fall back to heuristics.
    """
    if not settings.GEOIP_DB_PATH:
        return ""
    if host in _geo_cache:
        return _geo_cache[host]
    country = ""
    try:
        import socket
        import geoip2.database
        ip = socket.gethostbyname(host)
        with geoip2.database.Reader(settings.GEOIP_DB_PATH) as reader:
            country = (reader.country(ip).country.iso_code or "").upper()
    except Exception as e:
        print(f"[discovery] geoip lookup failed for {host}: {e}")
        country = ""
    _geo_cache[host] = country
    return country


async def discover_source_urls(prompt: str, max_urls: int = None) -> List[str]:
    """Return up to max_urls US-oriented source URLs for the given campaign prompt."""
    max_urls = max_urls or settings.DISCOVERY_MAX_URLS
    if not (prompt or "").strip():
        return []

    queries = await _build_queries(prompt)
    seen = set()
    ranked: List[tuple] = []  # (rank, url) — lower rank = stronger US preference

    # Gather candidate URLs from the web-search backend plus (optionally) the
    # Google Places official API for real US business websites.
    candidates: List[str] = []
    for q in queries:
        candidates.extend(await _search(q))
    if settings.GOOGLE_PLACES_API_KEY:
        for q in queries[:3]:  # bound API cost
            candidates.extend(await _search_places(q))

    for url in candidates:
        key = _normalize(url)
        if not key or key in seen:
            continue
        seen.add(key)
        if _is_blocked(url):
            continue
        rank = _us_rank(url)
        if rank is None:  # rejected as non-US
            continue
        ranked.append((rank, url))

    # Allowlist / .us / GeoIP-confirmed US first, then generic US-plausible domains.
    ranked.sort(key=lambda t: t[0])
    return [url for _, url in ranked[:max_urls]]


# ── Query generation ─────────────────────────────────────────

async def _build_queries(prompt: str) -> List[str]:
    """Ask the LLM for US-targeted search queries; fall back to heuristics."""
    llm = await _llm_queries(prompt)
    if llm:
        return llm
    # Heuristic fallback when no LLM key is configured
    base = prompt.strip().rstrip(".")
    return [
        f"{base} United States forum",
        f"{base} USA directory contact email",
        f"site:reddit.com {base}",
        f"site:biggerpockets.com {base}",
        f"{base} association members US",
    ]


async def _llm_queries(prompt: str) -> List[str]:
    api_key = settings.OPENAI_API_KEY or settings.ANTHROPIC_API_KEY
    if not api_key:
        return []

    instruction = (
        "You generate web search queries to find US-based public web pages that list "
        "potential leads (people or businesses) for an outreach campaign. "
        f"Campaign target: {prompt}\n\n"
        "Return ONLY a JSON array of 6-8 concise search query strings. Bias every query "
        "to the United States (use 'USA', 'United States', US city/state names, or "
        "site: filters for US forums/directories like reddit.com, biggerpockets.com, "
        "eventbrite.com, yelp.com). Target pages likely to expose public contact info."
    )

    try:
        if settings.OPENAI_API_KEY:
            text = await _openai(instruction)
        else:
            text = await _anthropic(instruction)
    except Exception as e:
        print(f"[discovery] LLM query generation failed: {e}")
        return []

    match = re.search(r"\[.*\]", text, re.DOTALL)
    if not match:
        return []
    try:
        arr = json.loads(match.group())
        return [str(q).strip() for q in arr if str(q).strip()][:8]
    except Exception:
        return []


async def _openai(instruction: str) -> str:
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={"model": settings.SCRAPING_MODEL.split("/")[-1] or "gpt-4o-mini",
                  "messages": [{"role": "user", "content": instruction}],
                  "temperature": 0.3},
            timeout=30,
        )
        return resp.json()["choices"][0]["message"]["content"]


async def _anthropic(instruction: str) -> str:
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.ANTHROPIC_API_KEY,
                     "anthropic-version": "2023-06-01"},
            json={"model": "claude-3-5-haiku-20241022", "max_tokens": 400,
                  "messages": [{"role": "user", "content": instruction}]},
            timeout=30,
        )
        return resp.json()["content"][0]["text"]


# ── Search backends ──────────────────────────────────────────

async def _search(query: str) -> List[str]:
    """SearXNG-first, then the fixed DDG lite/html-POST fallback (shared helper)."""
    from app.services.websearch import web_search_urls
    return await web_search_urls(query)


async def _search_places(query: str) -> List[str]:
    """Google Places (New) Text Search, US region-biased.

    Returns the websiteUri of matching US businesses so they can be scraped for
    contact info. Official API; requires GOOGLE_PLACES_API_KEY. Emails are never
    returned by Places — we surface the website and let the scraper extract contacts.
    """
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://places.googleapis.com/v1/places:searchText",
                headers={
                    "Content-Type": "application/json",
                    "X-Goog-Api-Key": settings.GOOGLE_PLACES_API_KEY,
                    "X-Goog-FieldMask": "places.websiteUri,places.displayName",
                },
                json={"textQuery": query, "regionCode": "US", "languageCode": "en"},
                timeout=20,
            )
        if resp.status_code != 200:
            print(f"[discovery] Places HTTP {resp.status_code}: {resp.text[:200]}")
            return []
        data = resp.json()
    except Exception as e:
        print(f"[discovery] Places search failed for '{query}': {e}")
        return []

    return [p["websiteUri"] for p in data.get("places", []) if p.get("websiteUri")]


# ── Filtering ────────────────────────────────────────────────

def _normalize(url: str) -> str:
    try:
        p = urlparse(url)
        return (p.netloc + p.path).rstrip("/").lower()
    except Exception:
        return ""


def _us_rank(url: str):
    """Return a US-preference rank (0 best) or None if the domain is rejected.

      0 = curated US allowlist
      1 = US-affiliated TLD (.us/.gov/.mil/.edu) or GeoIP-confirmed US
      2 = generic gTLD, US-plausible (kept only when DISCOVERY_US_ONLY passes)

    When GEOIP_DB_PATH is set, a domain that resolves to a non-US country is
    rejected outright even if its TLD looks generic.
    """
    host = _host(url)
    if not host:
        return None

    allowlist = _US_ALLOWLIST | _extra_domains(settings.US_DOMAIN_ALLOWLIST)
    denylist = _extra_domains(settings.US_DOMAIN_DENYLIST)

    if _matches_domain(host, denylist):
        return None
    if _matches_domain(host, allowlist):
        return 0

    tld = host.rsplit(".", 1)[-1]

    # Reject clear foreign ccTLDs first
    if settings.DISCOVERY_US_ONLY and tld in _NON_US_TLDS:
        return None

    if tld in _US_TLDS:
        return 1

    # Optional real geolocation of generic gTLDs
    country = _geoip_country(host)
    if country == "US":
        return 1
    if country and country != "US":
        return None  # confidently non-US

    # Unknown geo (or GeoIP disabled): keep US-plausible generic domains
    return 2


def _is_blocked(url: str) -> bool:
    low = url.lower()
    return any(b in low for b in _BLOCK_DOMAINS)
