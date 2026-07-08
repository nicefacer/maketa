"""
Lead Scraper — open-source ScrapeGraphAI as the extraction engine, with a
homegrown regex pass as the cheap gate / fallback.

Pipeline per source URL:
  1. ScrapeGraphAI (SmartScraperGraph, open-source lib) uses your existing LLM key
     to read the page and extract structured leads guided by the campaign prompt.
  2. If ScrapeGraphAI is unavailable or returns nothing, fall back to a regex
     email/name scrape of the raw HTML.

Downstream, every extracted address still goes through the MailChecker + Reacher
verification pipeline in email_verifier before a lead is marked validated.

Built-in source types: biggerpockets, reddit, linkedin, youtube, facebook,
                       google_maps, crypto_jobs, crypto_website, indeed,
                       craigslist, eventbrite, reia, zillow
"""
import asyncio
import re
from typing import List, Dict, Any
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup
from app.core.config import settings


# Map a URL's domain to a known source_type for attribution. Used for
# discovered or manually-pasted URLs whose source_type is generic.
_DOMAIN_SOURCE_MAP = {
    "reddit.com": "reddit",
    "biggerpockets.com": "biggerpockets",
    "linkedin.com": "linkedin",
    "youtube.com": "youtube",
    "facebook.com": "facebook",
    "google.com/maps": "google_maps",
    "maps.google.com": "google_maps",
    "craigslist.org": "craigslist",
    "eventbrite.com": "eventbrite",
    "zillow.com": "zillow",
    "indeed.com": "indeed",
}

_GENERIC_TYPES = {"", "manual", "custom", "web", "auto", "discovered"}


def infer_source_type(url: str) -> str:
    low = (url or "").lower()
    for domain, st in _DOMAIN_SOURCE_MAP.items():
        if domain in low:
            return st
    if "reia" in low or "realestate" in low:
        return "reia"
    try:
        host = urlparse(url).netloc.lower()
        return host or "web"
    except Exception:
        return "web"


SOURCE_PROMPTS = {
    "biggerpockets": "Extract people interested in real estate investing, Section 8, or passive income.",
    "reddit": "Extract Reddit users discussing real estate investing, Section 8, rental properties, or passive income.",
    "linkedin": "Extract LinkedIn public profile info about real estate investors or property professionals.",
    "youtube": "Extract YouTube commenters on real estate investing videos.",
    "facebook": "Extract members of public Facebook groups focused on real estate or property investing.",
    "google_maps": "Extract property management companies and landlords from Google Maps listings.",
    "crypto_jobs": "Extract job listings from crypto/blockchain job boards with contact info.",
    "crypto_website": "Scan crypto project websites for team/contact information.",
    "indeed": "Extract job listings related to your campaign goal.",
    "craigslist": "Extract property listings with contact emails.",
    "eventbrite": "Extract real estate investing event attendees and hosts.",
    "reia": "Extract member listings from Real Estate Investor Association directories.",
    "zillow": "Extract property listings with owner/agent contact information.",
}

EMAIL_RE = re.compile(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')


class LeadScraper:
    def __init__(self):
        self.openai_key = settings.OPENAI_API_KEY
        self.anthropic_key = settings.ANTHROPIC_API_KEY

    # ── LLM / ScrapeGraphAI config ──────────────────────────────

    def _graph_config(self) -> Dict[str, Any]:
        """Build an open-source ScrapeGraphAI llm config from whichever key is set."""
        model = settings.SCRAPING_MODEL or "gpt-4o-mini"
        if self.openai_key:
            llm_model = model if "/" in model else f"openai/{model}"
            llm = {"api_key": self.openai_key, "model": llm_model}
        elif self.anthropic_key:
            llm_model = model if "/" in model else "anthropic/claude-3-5-haiku-20241022"
            llm = {"api_key": self.anthropic_key, "model": llm_model}
        else:
            return {}
        return {"llm": llm, "verbose": False, "headless": True}

    # ── Public entrypoint ───────────────────────────────────────

    async def scrape(self, sources_config: List[Dict[str, Any]],
                     campaign_prompt: str) -> List[Dict]:
        """Scrape all configured sources, ScrapeGraphAI first then regex fallback."""
        all_leads: List[Dict] = []
        for source in sources_config or []:
            group_type = source.get("source_type", "")
            urls = source.get("urls", []) or []
            prompt = source.get("prompt") or campaign_prompt

            for url in urls:
                # Infer per-URL source_type when the group type is generic, so
                # discovered/manual URLs still attribute to a real source.
                source_type = group_type if group_type not in _GENERIC_TYPES else infer_source_type(url)
                source_prompt = SOURCE_PROMPTS.get(source_type, "Extract relevant contact information.")
                extract_prompt = (
                    f"Campaign goal: {prompt}. {source_prompt} "
                    "Return every relevant person/entity you can find on the page."
                )
                leads = await self._scrape_with_scrapegraph(url, source_type, extract_prompt)
                if not leads:
                    leads = await self._scrape_regex_fallback(url, source_type, prompt)
                all_leads.extend(leads)

        return all_leads

    # ── Primary: open-source ScrapeGraphAI ──────────────────────

    async def _scrape_with_scrapegraph(self, url: str, source_type: str,
                                       extract_prompt: str) -> List[Dict]:
        """Use ScrapeGraphAI's SmartScraperGraph to extract structured leads."""
        config = self._graph_config()
        if not config:
            return []  # no LLM key → skip to regex fallback

        prompt = (
            f"{extract_prompt} "
            "Return a JSON object with a single key 'leads' whose value is a list of "
            "objects, each with these string fields: name, email, context, company, "
            "title, location. If a person has no visible email, still include them with "
            "email set to an empty string. Only include real people or organizations."
        )

        def _run():
            # scrapegraphai is a heavy, synchronous library that manages its own
            # event loop / browser, so it must run in a worker thread.
            from scrapegraphai.graphs import SmartScraperGraph
            graph = SmartScraperGraph(prompt=prompt, source=url, config=config)
            return graph.run()

        try:
            result = await asyncio.to_thread(_run)
        except ImportError:
            print("[lead_scraper] scrapegraphai not installed; using regex fallback. "
                  "Install with: pip install scrapegraphai && playwright install chromium")
            return []
        except Exception as e:
            print(f"[lead_scraper] ScrapeGraphAI failed for {url}: {e}")
            return []

        return self._normalize_items(self._extract_items(result), url, source_type)

    @staticmethod
    def _extract_items(result: Any) -> List[Dict]:
        """Pull the list of lead dicts out of ScrapeGraphAI's response shape."""
        if isinstance(result, list):
            return [x for x in result if isinstance(x, dict)]
        if isinstance(result, dict):
            for key in ("leads", "results", "data", "items"):
                val = result.get(key)
                if isinstance(val, list):
                    return [x for x in val if isinstance(x, dict)]
            # Single-object result
            if result.get("email") or result.get("name"):
                return [result]
        return []

    def _normalize_items(self, items: List[Dict], url: str, source_type: str) -> List[Dict]:
        leads = []
        for item in items:
            name = (item.get("name") or item.get("username") or "").strip()
            email = (item.get("email") or "").strip()
            if not (name or email):
                continue
            leads.append({
                "name": name or "Unknown",
                "email": email,
                "source_url": url,
                "source_type": source_type,
                "context": item.get("context") or "",
                "company": item.get("company", ""),
                "title": item.get("title", ""),
                "location": item.get("location", ""),
            })
        return leads

    # ── Fallback: homegrown regex scrape ────────────────────────

    async def _scrape_regex_fallback(self, url: str, source_type: str,
                                     campaign_prompt: str) -> List[Dict]:
        """Cheap regex email/name scrape of the raw HTML when ScrapeGraphAI yields nothing."""
        leads = []
        skip = {"example.com", "domain.com", "test.com", "sample.com", "noreply",
                "no-reply", "support", "info", "contact", "admin", "webmaster"}
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
                response = await client.get(url)
            soup = BeautifulSoup(response.text, "html.parser")
            names = re.findall(r'[A-Z][a-z]+ [A-Z][a-z]+', soup.get_text(" "))
            emails = set(EMAIL_RE.findall(response.text))
            for email in emails:
                local = email.split('@')[0].lower()
                if local in skip or any(s in local for s in skip):
                    continue
                leads.append({
                    "name": names[len(leads)] if len(leads) < len(names) else self._name_from_email(email),
                    "email": email,
                    "source_url": url,
                    "source_type": source_type,
                    "context": campaign_prompt,
                    "company": "",
                    "title": "",
                    "location": "",
                })
        except Exception as e:
            print(f"[lead_scraper] Regex fallback failed {url}: {e}")
        return leads

    def _name_from_email(self, email: str) -> str:
        local = email.split('@')[0]
        name = re.sub(r'[._-]', ' ', local).title()
        return name if re.match(r'^[A-Z][a-z]+ [A-Z][a-z]+$', name) else ""

    # ── Cheap format gate (used before create_lead) ─────────────

    def validate_email(self, email: str) -> bool:
        return bool(re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email or ""))
