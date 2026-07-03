"""
Stage 1 - Script generation
Uses Claude Haiku via Anthropic API to generate video scripts from topics
"""
from typing import Optional, Dict
from video_engine.config import VideoEngineConfig as cfg


async def generate_script(topic: Dict, product_line: str = "course",
                          voice_id: str = None) -> Optional[Dict]:
    """
    Generate a short-form video script (hook, 3 value beats, CTA) using Claude Haiku.
    Returns dict with script_text and suggested on-screen title.

    Falls back to template-based script if Anthropic API is unavailable.
    """
    if cfg.ANTHROPIC_API_KEY:
        try:
            return await _generate_via_claude(topic, product_line)
        except Exception as e:
            print(f"[generate_script] Claude call failed: {e}")
            return _generate_template(topic, product_line)
    else:
        print("[generate_script] No Anthropic API key, using template")
        return _generate_template(topic, product_line)


async def _generate_via_claude(topic: Dict, product_line: str) -> Dict:
    import anthropic

    client = anthropic.AsyncAnthropic(api_key=cfg.ANTHROPIC_API_KEY)

    prompt = f"""You are a short-form video script writer for a real estate investing brand.
Product/niche: {product_line}
Topic: {topic['topic_text']}
Customer language (from Reddit/social): {topic.get('comments', [])}

Write a 45-60 second video script with this structure:
1. HOOK (first 3 seconds) - grabs attention
2. VALUE BEAT 1 - the problem awareness
3. VALUE BEAT 2 - the solution insight  
4. VALUE BEAT 3 - proof/social proof
5. CTA - one clear call to action

Return as JSON:
{{
    "title": "On-screen title (<60 chars)",
    "script": "Full script text with natural pauses...",
    "estimated_duration_seconds": 50
}}
"""

    response = await client.messages.create(
        model="claude-3-5-haiku-20241022",
        max_tokens=1024,
        temperature=0.7,
        messages=[{"role": "user", "content": prompt}],
    )

    # Parse JSON from response
    import json
    import re

    text = response.content[0].text
    json_match = re.search(r'\{.*\}', text, re.DOTALL)
    if json_match:
        return json.loads(json_match.group())

    return {
        "title": topic["topic_text"][:60],
        "script": text,
        "estimated_duration_seconds": 50,
    }


def _generate_template(topic: Dict, product_line: str) -> Dict:
    """Template-based script when AI is unavailable"""
    topic_text = topic.get("topic_text", "real estate investing")
    return {
        "title": topic_text[:60],
        "script": f"""Did you know most people overlook the #1 strategy for building passive income in real estate?

It's Section 8 rentals.

Here's what the top investors won't tell you:

The government guarantees the rent - even if the tenant doesn't pay.

You get consistent monthly cash flow without the headache of chasing payments.

And the best part? You can start with just one property.

Most of my students are generating $500-$1500 per month per property within 90 days.

If you're serious about building real wealth through real estate, this is the fastest path.

Comment "INFO" below and I'll send you the exact blueprint I use to help W-2 earners build their Section 8 portfolio.""",
        "estimated_duration_seconds": 50,
    }
