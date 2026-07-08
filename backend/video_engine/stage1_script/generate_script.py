"""
Stage 1 - Script generation
Uses Claude Haiku via Anthropic API to generate video scripts from topics,
steered by per-niche context, hook templates, and CTA from niches.yaml.
"""
import random
from typing import Optional, Dict
from video_engine.config import VideoEngineConfig as cfg


async def generate_script(topic: Dict, product_line: str = "course",
                          voice_id: str = None, niche_cfg: Dict = None) -> Optional[Dict]:
    """
    Generate a short-form video script (hook, 3 value beats, CTA) using Claude Haiku,
    steered by the niche's product context, example hooks, and CTA.
    Falls back to a template script if the Anthropic API is unavailable.
    """
    niche_cfg = niche_cfg or {}
    if cfg.ANTHROPIC_API_KEY:
        try:
            return await _generate_via_claude(topic, product_line, niche_cfg)
        except Exception as e:
            print(f"[generate_script] Claude call failed: {e}")
            return _generate_template(topic, product_line, niche_cfg)
    else:
        print("[generate_script] No Anthropic API key, using template")
        return _generate_template(topic, product_line, niche_cfg)


async def _generate_via_claude(topic: Dict, product_line: str, niche_cfg: Dict) -> Dict:
    import anthropic

    client = anthropic.AsyncAnthropic(api_key=cfg.ANTHROPIC_API_KEY)

    product_context = niche_cfg.get("product_context", f"A {product_line} brand.")
    hooks = niche_cfg.get("hooks", [])
    cta = niche_cfg.get("cta", "Follow for more.")
    hooks_block = "\n".join(f"- {h}" for h in hooks) if hooks else "- (write a strong scroll-stopping hook)"

    prompt = f"""You are a short-form video script writer.

Brand / product context:
{product_context}

Topic to cover: {topic['topic_text']}
Real audience language (from Reddit/social): {topic.get('comments', [])}

Example hook styles for this brand (match this energy, don't copy verbatim):
{hooks_block}

Write a 45-60 second vertical video script with this structure:
1. HOOK (first 3 seconds) — stop the scroll
2. VALUE BEAT 1 — the problem / tension
3. VALUE BEAT 2 — the insight / solution
4. VALUE BEAT 3 — proof or a concrete example (do NOT invent fake numbers or testimonials)
5. CTA — use this call to action: "{cta}"

Return ONLY JSON:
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


def _generate_template(topic: Dict, product_line: str, niche_cfg: Dict) -> Dict:
    """Template-based script when AI is unavailable — uses the niche hook + CTA."""
    topic_text = topic.get("topic_text", "this topic")
    hooks = niche_cfg.get("hooks") or ["Here's something most people miss."]
    cta = niche_cfg.get("cta", "Follow for more.")
    hook = random.choice(hooks).replace("{X}", topic_text)

    return {
        "title": topic_text[:60],
        "script": f"""{hook}

Here's what most people get wrong about {topic_text}.

The truth is simpler than the noise makes it seem — and once you see it, you can't unsee it.

Here's the part that actually matters, broken down step by step.

{cta}""",
        "estimated_duration_seconds": 50,
    }
