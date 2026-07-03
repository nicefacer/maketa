from typing import List, Optional, Dict
import uuid
from datetime import datetime
from app.core.database import db
from app.models.lead import Lead, LeadCreate, LeadUpdate, LeadStatus, LeadScore
from app.services.lead_enricher import LeadEnricher


class LeadService:
    @staticmethod
    async def create_lead(project_id: uuid.UUID, lead_data: dict, enrich: bool = True) -> Optional[Lead]:
        """Create a new lead with optional enrichment"""
        # Enrich lead with company info and domain reputation
        if enrich:
            enricher = LeadEnricher()
            lead_data = await enricher.enrich(lead_data)

        score = await score_lead(lead_data, project_id)
        query = """
            INSERT INTO leads (project_id, name, email, source_url, source_type,
                              context, score, status, company, company_domain,
                              company_size, company_industry, domain_reputation,
                              enriched_title)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
            RETURNING *
        """
        try:
            row = await db.fetchrow(
                query,
                project_id,
                lead_data.get('name'),
                lead_data.get('email'),
                lead_data.get('source_url', ''),
                lead_data.get('source_type', ''),
                lead_data.get('context'),
                score,
                LeadStatus.new.value,
                lead_data.get('company', ''),
                lead_data.get('company_domain', ''),
                lead_data.get('company_size', 'unknown'),
                lead_data.get('company_industry', ''),
                lead_data.get('domain_reputation', 50),
                lead_data.get('enriched_title', ''),
            )
            return Lead(**dict(row))
        except Exception as e:
            print(f"[lead_service] Failed to create lead: {e}")
            return None

    @staticmethod
    async def create_lead_with_verification(project_id: uuid.UUID, lead_data: dict) -> Lead:
        from app.services.email_verifier import verify_email
        enricher = LeadEnricher()
        lead_data = await enricher.enrich(lead_data)

        email = lead_data.get('email', '')
        verification = await verify_email(email)
        score = await score_lead(lead_data, project_id)
        validated = verification.get("valid", True)
        validation_score = verification.get("score", 0)
        verification_detail = verification.get("reason") or verification.get("warning")

        query = """
            INSERT INTO leads (project_id, name, email, source_url, source_type,
                              context, score, status, validated, validation_score,
                              verification_detail, company, company_domain,
                              company_size, company_industry, domain_reputation,
                              enriched_title)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17)
            RETURNING *
        """
        row = await db.fetchrow(
            query,
            project_id,
            lead_data.get('name'),
            email,
            lead_data.get('source_url', ''),
            lead_data.get('source_type', ''),
            lead_data.get('context'),
            score,
            LeadStatus.new.value,
            validated,
            validation_score,
            verification_detail,
            lead_data.get('company', ''),
            lead_data.get('company_domain', ''),
            lead_data.get('company_size', 'unknown'),
            lead_data.get('company_industry', ''),
            lead_data.get('domain_reputation', 50),
            lead_data.get('enriched_title', ''),
        )
        return Lead(**dict(row))

    @staticmethod
    async def get_by_project(project_id: uuid.UUID) -> List[Lead]:
        rows = await db.fetch(
            "SELECT * FROM leads WHERE project_id = $1 ORDER BY score DESC, created_at DESC",
            project_id
        )
        return [Lead(**dict(row)) for row in rows]

    @staticmethod
    async def get(lead_id: uuid.UUID) -> Optional[Lead]:
        row = await db.fetchrow("SELECT * FROM leads WHERE id = $1", lead_id)
        return Lead(**dict(row)) if row else None

    @staticmethod
    async def update(lead_id: uuid.UUID, lead_update: LeadUpdate) -> Optional[Lead]:
        update_fields = []
        values = []
        param_count = 1

        for field, value in lead_update.model_dump(exclude_none=True).items():
            allowed = ["name", "status", "score", "validated", "validation_score",
                       "verification_detail", "next_email_number",
                       "company", "company_domain", "company_size",
                       "company_industry", "domain_reputation", "enriched_title"]
            if field in allowed:
                if field == "status":
                    value = value.value
                if field == "score":
                    value = value.value
                update_fields.append(f"{field} = ${param_count}")
                values.append(value)
                param_count += 1

        if not update_fields:
            return await LeadService.get(lead_id)

        values.append(lead_id)
        query = f"UPDATE leads SET {', '.join(update_fields)} WHERE id = ${param_count} RETURNING *"
        row = await db.fetchrow(query, *values)
        return Lead(**dict(row)) if row else None

    @staticmethod
    async def unsubscribe(lead_id: uuid.UUID) -> Optional[Lead]:
        row = await db.fetchrow(
            "UPDATE leads SET status = $1 WHERE id = $2 RETURNING *",
            LeadStatus.unsubscribed.value, lead_id
        )
        return Lead(**dict(row)) if row else None


async def score_lead(lead_data: dict, project_id: uuid.UUID = None) -> str:
    """Score a lead based on enriched data"""
    score = 0

    email = lead_data.get('email', '').lower()
    domain = lead_data.get('company_domain', email.split('@')[-1] if '@' in email else '')
    domain_reputation = lead_data.get('domain_reputation', 50)

    # Domain reputation (0-100)
    score += int(domain_reputation * 0.3)

    # Corporate domain = better lead
    personal_domains = ['gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com',
                        'icloud.com', 'aol.com', 'protonmail.com']
    if domain not in personal_domains and '.' in domain:
        score += 20

    # Company size
    company_size = lead_data.get('company_size', '')
    if company_size == '10000+':
        score += 25
    elif company_size == '5000-10000':
        score += 20
    elif company_size == '1000-5000':
        score += 15
    elif company_size == '100-1000':
        score += 10
    elif company_size == 'personal':
        score += 0

    # Title/role signals
    title = lead_data.get('title', lead_data.get('enriched_title', '')).lower()
    high_value_titles = ['ceo', 'cto', 'cfo', 'coo', 'founder', 'owner', 'partner',
                         'director', 'vp', 'head', 'manager', 'lead']
    if any(t in title for t in high_value_titles):
        score += 20

    # Context signals
    context = lead_data.get('context', '').lower()
    strong_signals = ['hiring', 'investing', 'buying', 'looking for', 'interested in',
                      'section 8', 'passive income', 'real estate']
    for signal in strong_signals:
        if signal in context:
            score += 10

    # Source quality
    source_quality = {
        'linkedin': 15, 'biggerpockets': 12, 'reia': 12,
        'reddit': 10, 'youtube': 8, 'facebook': 7,
        'google_maps': 5, 'eventbrite': 8, 'crypto_jobs': 10,
        'crypto_website': 8, 'indeed': 10, 'craigslist': 6,
        'zillow': 6
    }
    source_type = lead_data.get('source_type', '').lower()
    score += source_quality.get(source_type, 5)

    if score >= 60:
        return LeadScore.high.value
    elif score >= 35:
        return LeadScore.medium.value
    else:
        return LeadScore.low.value
