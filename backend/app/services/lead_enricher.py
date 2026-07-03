"""
Lead Enrichment Service
- B2B enrichment: company lookup from email domain
- Domain reputation scoring
- Title/role extraction
- Company size estimation
"""
import re
import json
import dns.resolver
from typing import Dict, Optional, List
from datetime import datetime


class LeadEnricher:
    def __init__(self, api_key: str = ""):
        self.api_key = api_key

    async def enrich(self, lead: dict) -> dict:
        """Enrich a lead with company info, title, and reputation scores"""
        email = lead.get('email', '')
        if not email:
            return lead

        domain = email.split('@')[-1].lower()

        # Get company info from domain
        company_info = await self._lookup_company(domain)

        # Score domain reputation
        domain_score = await self._score_domain(domain)

        # Extract possible title from context
        title = self._extract_title(lead.get('context', ''))

        lead['company'] = company_info.get('name', lead.get('company', ''))
        lead['company_domain'] = domain
        lead['company_size'] = company_info.get('size', 'unknown')
        lead['company_industry'] = company_info.get('industry', '')
        lead['domain_reputation'] = domain_score
        lead['enriched_title'] = title

        return lead

    async def _lookup_company(self, domain: str) -> Dict:
        """Lookup company info from email domain"""
        # Personal email providers -> no company
        personal_domains = {
            'gmail.com': 'Google', 'yahoo.com': 'Yahoo', 'outlook.com': 'Microsoft',
            'hotmail.com': 'Microsoft', 'icloud.com': 'Apple', 'aol.com': 'AOL',
            'protonmail.com': 'Proton', 'proton.me': 'Proton', 'mail.com': 'Mail.com',
            'zoho.com': 'Zoho', 'yandex.com': 'Yandex', 'gmx.com': 'GMX',
        }
        if domain in personal_domains:
            return {"name": "", "size": "personal", "industry": ""}

        # Known corporate domains with estimated size
        corporate_info = {
            'amazon.com': {'name': 'Amazon', 'size': '10000+', 'industry': 'e-commerce'},
            'google.com': {'name': 'Google', 'size': '10000+', 'industry': 'technology'},
            'microsoft.com': {'name': 'Microsoft', 'size': '10000+', 'industry': 'technology'},
            'apple.com': {'name': 'Apple', 'size': '10000+', 'industry': 'technology'},
            'meta.com': {'name': 'Meta', 'size': '10000+', 'industry': 'social media'},
            'fb.com': {'name': 'Meta (Facebook)', 'size': '10000+', 'industry': 'social media'},
            'netflix.com': {'name': 'Netflix', 'size': '10000+', 'industry': 'entertainment'},
            'uber.com': {'name': 'Uber', 'size': '10000+', 'industry': 'transportation'},
            'airbnb.com': {'name': 'Airbnb', 'size': '5000-10000', 'industry': 'hospitality'},
            'salesforce.com': {'name': 'Salesforce', 'size': '10000+', 'industry': 'CRM'},
            'oracle.com': {'name': 'Oracle', 'size': '10000+', 'industry': 'enterprise software'},
            'ibm.com': {'name': 'IBM', 'size': '10000+', 'industry': 'technology'},
            'linkedin.com': {'name': 'LinkedIn', 'size': '10000+', 'industry': 'professional network'},
        }

        if domain in corporate_info:
            return corporate_info[domain]

        # Extract company name from domain
        company_name = domain.replace('www.', '').split('.')[0]
        company_name = company_name.replace('-', ' ').replace('_', ' ').title()

        return {"name": company_name, "size": "unknown", "industry": ""}

    async def _score_domain(self, domain: str) -> int:
        """Score domain reputation 0-100"""
        score = 50  # Default

        # Check MX records
        try:
            mx_records = dns.resolver.resolve(domain, 'MX')
            if mx_records:
                score += 20
        except Exception:
            score -= 30  # No MX = likely invalid

        # Personal email providers - lower score
        personal = ['gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com',
                     'icloud.com', 'aol.com', 'protonmail.com', 'proton.me',
                     'mail.com', 'zoho.com', 'yandex.com', 'gmx.com']
        if domain in personal:
            score -= 10
        else:
            score += 15  # Corporate domain = better

        # Suspicious patterns
        suspicious_patterns = [r'temp', r'disposable', r'mailinator', r'guerrilla',
                               r'10minute', r'throwaway', r'fake']
        if any(re.search(p, domain) for p in suspicious_patterns):
            score -= 50

        # Well-known reputable corporate domains
        reputable = ['amazon.com', 'google.com', 'microsoft.com', 'apple.com',
                      'ibm.com', 'oracle.com', 'salesforce.com']
        if domain in reputable:
            score += 20

        return max(0, min(100, score))

    def _extract_title(self, context: str) -> str:
        """Try to extract job title from context"""
        if not context:
            return ""

        title_patterns = [
            r'(?:^|\s)([A-Z][a-z]+ (?:Manager|Director|VP|VP of|Head of|Lead|CEO|CTO|CFO|COO|Founder|Owner|Partner|President|Engineer|Developer|Analyst|Consultant|Specialist|Coordinator|Executive|Officer))(?:\s|$|,)',
            r'(?:^|\s)([A-Z][a-z]+ [A-Z][a-z]+ (?:Manager|Director|VP|Head))(?:\s|$|,)',
        ]

        for pattern in title_patterns:
            match = re.search(pattern, context)
            if match:
                return match.group(1).strip()

        return ""

    async def batch_enrich(self, leads: List[dict]) -> List[dict]:
        """Enrich multiple leads"""
        enriched = []
        for lead in leads:
            enriched_lead = await self.enrich(lead)
            enriched.append(enriched_lead)
        return enriched
