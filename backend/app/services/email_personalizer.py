from typing import Dict, List, Optional, Any
import re
import httpx
from app.core.config import settings

# Current Claude model id (the previous claude-3-sonnet-20240229 is retired).
CLAUDE_MODEL = "claude-3-5-haiku-20241022"

# Purpose of each email in the 6-step sequence, fed to the model as guidance.
SEQUENCE_INTENT = {
    1: "A short, personalized intro. Reference their interest. Soft CTA. No hype.",
    2: "Follow-up with the concrete value/ROI. Be specific, not salesy.",
    3: "Handle the most common objection (risk/safety). Reassure with reasoning.",
    4: "Share social proof — a realistic student/customer result. Keep it grounded.",
    5: "Gentle urgency — the cohort/program is filling. One clear CTA.",
    6: "Polite breakup email. Offer to stop reaching out. Leave the door open.",
}

# Clean fallback templates — fully formed, no placeholder tokens that could ship to a prospect.
DEFAULT_TEMPLATES = {
    1: {
        "subject": "Quick question about {context}",
        "body": """Hi {name},

I came across your interest in {context} and wanted to reach out directly.

I work with people who are exploring this space and want a clear, realistic path rather than hype. If it's helpful, I'm happy to share how others have approached it.

Would a short overview be useful?{booking_line}

Best regards,
{from_name}""",
    },
    2: {
        "subject": "The numbers behind {context}",
        "body": """Hi {name},

Following up on my last note. The reason this gets attention is the math: consistent, predictable monthly cash flow rather than a one-off win.

It isn't get-rich-quick — it's a repeatable system that works when it's set up correctly.

Happy to walk you through a realistic example.{booking_line}

{from_name}""",
    },
    3: {
        "subject": "\"Isn't this risky?\" — about {context}",
        "body": """Hi {name},

The question I hear most is whether this is risky. It's a fair one.

In practice it tends to be more predictable than people expect, because the income is stable and the process is well understood once you know the steps. The risk comes from doing it without a system — which is exactly what I help people avoid.

Want me to send over how that works?{booking_line}

{from_name}""",
    },
    4: {
        "subject": "A real result with {context}",
        "body": """Hi {name},

I wanted to share a grounded example. Someone who started where you are now — day job, limited time — built a reliable monthly return within a few months by following the process step by step.

No shortcuts, just a clear plan applied consistently.

If you'd like, I can show you the same framework.{booking_line}

{from_name}""",
    },
    5: {
        "subject": "Closing soon — {context}",
        "body": """Hi {name},

A quick heads up: the current cohort is filling up, and I keep it small so I can work with people directly.

If you've been considering this, now is a good time to talk. If the timing isn't right, no pressure at all.{booking_line}

{from_name}""",
    },
    6: {
        "subject": "Should I stop reaching out?",
        "body": """Hi {name},

This is my last email about {context}.

I've shared the approach, the numbers, and a real example. If it's interesting, I'd love to help. If not, no worries — I won't keep emailing.

Either way, I appreciate your time.{booking_line}

Best,
{from_name}""",
    },
}


class EmailPersonalizer:
    def __init__(self, api_key: str = "", model: str = CLAUDE_MODEL):
        self.api_key = api_key or settings.ANTHROPIC_API_KEY
        self.model = model

    async def generate_email(self, lead: dict, project: dict, email_number: int = 1) -> Dict:
        """Generate a personalized email. Uses Claude when available, else a clean template."""
        if self.api_key:
            try:
                ai = await self._generate_via_claude(lead, project, email_number)
                if ai:
                    return ai
            except Exception as e:
                print(f"[personalizer] Claude failed, using template: {e}")
        return self._get_template_email(lead, project, email_number)

    async def _generate_via_claude(self, lead: dict, project: dict, email_number: int) -> Optional[Dict]:
        name = lead.get('name', 'there')
        context = lead.get('context') or project.get('campaign_prompt', 'this opportunity')
        from_name = project.get('created_by', 'the team')
        booking = self._booking_line(project)
        intent = SEQUENCE_INTENT.get(email_number, SEQUENCE_INTENT[1])

        prompt = f"""You are writing a cold outreach email (#{email_number} of 6) for a marketing campaign.

Recipient: {name}
Why they're a fit / context: {context}
Campaign goal: {project.get('campaign_prompt', '')}
Sender name: {from_name}
This email's job: {intent}

Rules:
- Under 130 words, plain and conversational, no hype, no emojis.
- Do NOT invent specific dollar figures, guarantees, or fake testimonials.
- Do NOT include a signature block, unsubscribe text, or a physical address (added automatically).
{"- End with this exact booking line on its own paragraph: " + booking.strip() if booking else "- End with one soft call to action."}

Return ONLY valid JSON: {{"subject": "...", "body": "..."}}"""

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "max_tokens": 600,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30,
            )
        if resp.status_code != 200:
            print(f"[personalizer] Claude HTTP {resp.status_code}: {resp.text[:200]}")
            return None

        text = resp.json()["content"][0]["text"]
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if not match:
            return None
        import json
        data = json.loads(match.group())
        subject = (data.get("subject") or "").strip()
        body = (data.get("body") or "").strip()
        if not subject or not body:
            return None
        # Never let a leftover placeholder token escape to a prospect.
        if re.search(r'\[[A-Z ]+\]|\{[a-z_]+\}|Point \d', subject + body):
            return None
        return {"subject": subject, "body": self._html_body(body)}

    def _booking_line(self, project: dict) -> str:
        if project.get('enable_calcom') and settings.CALCOM_LINK:
            return f"\n\nBook a quick call here: {settings.CALCOM_LINK}"
        return ""

    def _get_template_email(self, lead: dict, project: dict, email_number: int) -> Dict:
        booking_line = self._booking_line(project)

        # Project-specific override templates take precedence
        template = None
        for t in (project.get('email_templates') or []):
            if t.get('email_number') == email_number:
                template = t
                break
        if not template:
            template = DEFAULT_TEMPLATES.get(email_number, DEFAULT_TEMPLATES[1])

        context = lead.get('context') or project.get('campaign_prompt', 'this opportunity')
        name = lead.get('name', 'there')
        from_name = project.get('created_by', 'the team')

        subject = template['subject'].format(context=context, name=name, from_name=from_name)
        body = template['body'].format(
            name=name, context=context, from_name=from_name, booking_line=booking_line,
        )
        return {"subject": subject, "body": self._html_body(body)}

    @staticmethod
    def _html_body(text: str) -> str:
        """Templates/Claude return plain text; convert newlines to HTML for the email."""
        if "<" in text and ">" in text:
            return text  # already HTML
        return text.replace("\n", "<br>\n")
