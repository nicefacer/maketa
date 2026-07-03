from typing import Dict, List, Optional, Any
from app.core.config import settings

DEFAULT_TEMPLATES = {
    1: {
        "subject": "Quick question about {context}",
        "body": """Hi {name},

I came across your interest in {context} and wanted to reach out.

I'm helping professionals like you achieve their goals in this space.

If you're curious about how this works, I'd love to share more.{booking_line}

Best regards,
{from_name}"""
    },
    2: {
        "subject": "Following up on {context}",
        "body": """Hi {name},

Following up on my previous email - I wanted to share the numbers that make this so attractive.

{value_proposition}

It's not get-rich-quick, but it is reliable.{booking_line}

{from_name}"""
    },
    3: {
        "subject": "Common questions about {context}",
        "body": """Hi {name},

I hear this question a lot: "Isn't this risky?"

Actually, it's often safer than people think because:
- Point 1
- Point 2
- Point 3

The key is knowing how to set it up properly.

I teach a complete system for this.{booking_line}

Interested in learning more?

{from_name}"""
    },
    4: {
        "subject": "Success stories in {context}",
        "body": """Hi {name},

I wanted to share what some recent clients have accomplished:

- Client A: achieved X in Y months
- Client B: reached Z goal
- Client C: transformed their approach

These are regular people who started exactly where you are now.

My program walks you through everything step-by-step.{booking_line}

Curious about the program?

{from_name}"""
    },
    5: {
        "subject": "Program closing soon",
        "body": """Hi {name},

Just a quick note - my next cohort is closing soon.

This is a small group where I work with you personally to:
- Achieve goal 1
- Set up correctly
- Build your success

The program includes:
- Live coaching
- Templates and resources
- Direct access to me
- Community access

If you're serious about achieving your goals, this is the fastest path.{booking_line}

{from_name}"""
    },
    6: {
        "subject": "Last chance - or I'll stop reaching out",
        "body": """Hi {name},

This is my last email to you about {context}.

I've shared the strategy, the numbers, the success stories, and my program.

If you're interested, this is your best option.

If not, no worries - I'll take you off my list.

Either way, let me know: [LINK]{booking_line}

Best,
{from_name}"""
    }
}


class EmailPersonalizer:
    def __init__(self, api_key: str, model: str = "claude-3-sonnet-20240229"):
        self.api_key = api_key
        self.model = model

    def generate_email(self, lead: dict, project: dict, email_number: int = 1) -> Dict:
        try:
            return self._get_template_email(lead, project, email_number)
        except Exception as e:
            print(f"Email generation failed: {str(e)}")
            return self._get_fallback_email(lead, email_number)

    def _get_template_email(self, lead: dict, project: dict, email_number: int) -> Dict:
        calcom_link = settings.CALCOM_LINK if project.get('enable_calcom') and settings.CALCOM_LINK else ''
        booking_line = f"\n\nBook a one-on-one call here: {calcom_link}" if calcom_link else ""

        # Try project-specific templates first
        project_templates = project.get('email_templates') or []
        template = None
        for t in project_templates:
            if t.get('email_number') == email_number:
                template = t
                break

        if not template:
            template = DEFAULT_TEMPLATES.get(email_number, DEFAULT_TEMPLATES[1])

        context = lead.get('context', project.get('campaign_prompt', 'this opportunity'))
        name = lead.get('name', 'there')
        from_name = project.get('created_by', 'Your Name')

        subject = template['subject'].format(context=context, name=name, from_name=from_name)
        body = template['body'].format(
            name=name, context=context, from_name=from_name,
            booking_line=booking_line, value_proposition="[INSERT VALUE PROPOSITION]"
        )

        return {"subject": subject, "body": body}

    def _get_fallback_email(self, lead: dict, email_number: int) -> Dict:
        return {
            "subject": "About your interest",
            "body": f"Hi {lead.get('name', 'there')},\n\nI wanted to reach out.\n\nBest regards"
        }
