"""
Lead Scraper - AI-powered extraction using existing OpenAI/Claude key
No external API dependencies needed beyond what's already configured.
Built-in source types: biggerpockets, reddit, linkedin, youtube, facebook,
                       google_maps, crypto_jobs, crypto_website, indeed,
                       craigslist, eventbrite, reia, zillow
"""
from typing import List, Dict, Optional, Any
import re
import json
import httpx
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from app.core.config import settings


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


class LeadScraper:
    def __init__(self):
        self.openai_key = settings.OPENAI_API_KEY
        self.anthropic_key = settings.ANTHROPIC_API_KEY

    async def _call_llm(self, prompt: str, text: str) -> List[Dict]:
        """Extract structured data from text using available LLM"""
        messages = [
            {"role": "system", "content": f"You extract structured data from web content. {prompt} Return a JSON array of objects with fields: name, email, context, source_type, company, title, location. If email not found return name/username anyway."},
            {"role": "user", "content": f"Extract all relevant leads from this page content:\n\n{text[:8000]}"}
        ]

        # Try OpenAI first (they already have OPENAI_API_KEY configured)
        if self.openai_key:
            try:
                async with httpx.AsyncClient() as client:
                    resp = await client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers={"Authorization": f"Bearer {self.openai_key}", "Content-Type": "application/json"},
                        json={"model": "gpt-3.5-turbo", "messages": messages, "temperature": 0.1, "max_tokens": 2000},
                        timeout=30
                    )
                    if resp.status_code == 200:
                        content = resp.json()["choices"][0]["message"]["content"]
                        return self._parse_json_response(content)
            except Exception as e:
                print(f"[lead_scraper] OpenAI failed: {e}")

        # Fallback to Anthropic Claude
        if self.anthropic_key:
            try:
                async with httpx.AsyncClient() as client:
                    resp = await client.post(
                        "https://api.anthropic.com/v1/messages",
                        headers={"x-api-key": self.anthropic_key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"},
                        json={"model": "claude-3-haiku-20240307", "max_tokens": 2000, "messages": messages},
                        timeout=30
                    )
                    if resp.status_code == 200:
                        content = resp.json()["content"][0]["text"]
                        return self._parse_json_response(content)
            except Exception as e:
                print(f"[lead_scraper] Claude failed: {e}")

        return []

    def _parse_json_response(self, content: str) -> List[Dict]:
        """Extract JSON array from LLM response"""
        # Try direct parse
        try:
            data = json.loads(content)
            if isinstance(data, list):
                return data
        except json.JSONDecodeError:
            pass
        # Try extracting from markdown code block
        json_match = re.search(r'```(?:json)?\s*([\s\S]*?)```', content)
        if json_match:
            try:
                data = json.loads(json_match.group(1))
                if isinstance(data, list):
                    return data
            except json.JSONDecodeError:
                pass
        # Try extracting array from text
        array_match = re.search(r'\[[\s\S]*\]', content)
        if array_match:
            try:
                data = json.loads(array_match.group())
                if isinstance(data, list):
                    return data
            except json.JSONDecodeError:
                pass
        return []

    async def scrape(self, sources_config: List[Dict[str, Any]],
                     campaign_prompt: str) -> List[Dict]:
        """Scrape all configured sources for leads"""
        all_leads = []
        for source in sources_config:
            source_type = source.get("source_type", "")
            urls = source.get("urls", [])
            prompt = source.get("prompt", campaign_prompt)
            source_prompt = SOURCE_PROMPTS.get(source_type, "Extract relevant contact information.")

            try:
                leads = await self._scrape_with_llm(urls, source_type, prompt, source_prompt)
                all_leads.extend(leads)
            except Exception as e:
                print(f"[lead_scraper] LLM scrape failed {source_type}: {e}")
                leads = self._scrape_fallback(urls, source_type, prompt)
                all_leads.extend(leads)

        return all_leads

    async def _scrape_with_llm(self, urls: List[str], source_type: str,
                                campaign_prompt: str, source_prompt: str) -> List[Dict]:
        """Fetch page content and use LLM to extract leads"""
        leads = []
        combined_prompt = f"Campaign: {campaign_prompt}. Source: {source_type}. {source_prompt}"

        async with httpx.AsyncClient(timeout=20) as client:
            for url in urls:
                try:
                    resp = await client.get(url, follow_redirects=True)
                    soup = BeautifulSoup(resp.text, "html.parser")
                    # Remove scripts and styles
                    for tag in soup(['script', 'style', 'nav', 'footer', 'header']):
                        tag.decompose()
                    text = soup.get_text(separator=' ', strip=True)
                    text = re.sub(r'\s+', ' ', text)[:8000]

                    if len(text) > 200:
                        items = await self._call_llm(combined_prompt, text)
                        for item in items:
                            if isinstance(item, dict):
                                name = item.get('name', '') or item.get('username', '')
                                email = item.get('email', '')
                                if name or email:
                                    leads.append({
                                        "name": name or "Unknown",
                                        "email": email,
                                        "source_url": url,
                                        "source_type": source_type,
                                        "context": item.get('context', campaign_prompt),
                                        "company": item.get('company', ''),
                                        "title": item.get('title', ''),
                                        "location": item.get('location', ''),
                                    })
                except Exception as e:
                    print(f"[lead_scraper] Failed to fetch {url}: {e}")

        return leads

    def _scrape_fallback(self, urls: List[str], source_type: str,
                          campaign_prompt: str) -> List[Dict]:
        """Fallback: basic regex scraping when LLM unavailable"""
        leads = []
        for url in urls:
            try:
                response = httpx.get(url, timeout=15, follow_redirects=True)
                soup = BeautifulSoup(response.text, "html.parser")
                emails = set(re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', response.text))
                names = re.findall(r'[A-Z][a-z]+ [A-Z][a-z]+', response.text)

                skip_domains = {"example.com", "domain.com", "test.com", "sample.com", "noreply", "no-reply", "support", "info", "contact", "admin", "webmaster"}
                for email in emails:
                    local = email.split('@')[0].lower()
                    if local in skip_domains or any(s in local for s in skip_domains):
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
                print(f"[lead_scraper] Fallback failed {url}: {e}")

        return leads

    def _name_from_email(self, email: str) -> str:
        local = email.split('@')[0]
        name = re.sub(r'[._-]', ' ', local).title()
        return name if re.match(r'^[A-Z][a-z]+ [A-Z][a-z]+$', name) else ""

    def validate_email(self, email: str) -> bool:
        return bool(re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email))
