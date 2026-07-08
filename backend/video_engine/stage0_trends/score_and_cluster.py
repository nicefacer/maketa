"""
Stage 0 - Score and cluster topics (Tier 3, item 10).

Normalizes raw topics, weights them by how well semantically-similar past videos
performed (real feedback loop), and clusters near-duplicate angles. Scoring is
deterministic; clustering uses an optional LLM call with a safe fallback.
"""
import math
import re
from collections import defaultdict
from typing import List, Dict

from app.core.database import db

_STOP = {
    "the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "is", "are",
    "how", "what", "why", "with", "your", "you", "this", "that", "it", "my",
    "i", "do", "does", "can", "get", "best", "new", "top",
}


def _keywords(text: str) -> List[str]:
    return [w for w in re.findall(r"[a-z0-9]+", (text or "").lower())
            if len(w) > 2 and w not in _STOP]


async def _performance_weights(project_id: str) -> Dict[str, float]:
    """Map keyword -> average engagement of past videos containing it (0..1 scaled)."""
    try:
        rows = await db.fetch(
            """SELECT vt.topic_text,
                      COALESCE(SUM(vp.views),0) AS views,
                      COALESCE(SUM(vp.likes),0) AS likes,
                      COALESCE(SUM(vp.comments),0) AS comments
               FROM video_topics vt
               JOIN videos v ON v.topic_id = vt.id
               JOIN video_performance vp ON vp.video_id = v.id
               WHERE vt.project_id = $1::uuid
               GROUP BY vt.id, vt.topic_text""",
            project_id,
        )
    except Exception:
        rows = []

    word_eng = defaultdict(list)
    for r in rows:
        engagement = r["views"] + 2 * r["likes"] + 3 * r["comments"]
        for w in set(_keywords(r["topic_text"])):
            word_eng[w].append(engagement)

    if not word_eng:
        return {}

    avg = {w: (sum(v) / len(v)) for w, v in word_eng.items()}
    top = max(avg.values()) or 1.0
    # Scale to 0..1 so the perf bonus is bounded regardless of absolute view counts
    return {w: (e / top) for w, e in avg.items()}


async def score_and_cluster(project_id: str, raw_topics: List[Dict],
                            product_line: str = "course") -> List[Dict]:
    if not raw_topics:
        return []

    # Deduplicate by normalized topic text
    seen, unique = set(), []
    for t in raw_topics:
        key = re.sub(r"\s+", " ", (t.get("topic_text") or "").lower().strip())
        if key and key not in seen:
            seen.add(key)
            unique.append(t)

    perf = await _performance_weights(project_id)

    scored = []
    for t in unique:
        mentions = max(1, int(t.get("raw_mentions", 1) or 1))
        base = math.log1p(mentions)  # dampen huge reddit scores
        words = _keywords(t["topic_text"])
        # Performance bonus: how much this topic overlaps with past winners
        bonus = sum(perf.get(w, 0.0) for w in words)
        score = round(base + bonus * 3.0, 3)
        scored.append({
            "topic_text": t["topic_text"],
            "source": t.get("source", "unknown"),
            "raw_mentions": mentions,
            "score": score,
            "comments": t.get("comments", []),
        })

    scored.sort(key=lambda x: x["score"], reverse=True)
    top = scored[:20]
    return await _assign_clusters(top)


async def _assign_clusters(topics: List[Dict]) -> List[Dict]:
    """Group near-duplicate angles. LLM clustering if available, else keyword overlap."""
    from app.core.config import settings
    if settings.ANTHROPIC_API_KEY and len(topics) > 3:
        try:
            return await _cluster_via_llm(topics)
        except Exception as e:
            print(f"[score_and_cluster] LLM clustering failed, using fallback: {e}")

    # Fallback: assign a cluster id by dominant keyword
    clusters, next_id = {}, 1
    for t in topics:
        kws = _keywords(t["topic_text"])
        head = kws[0] if kws else "misc"
        if head not in clusters:
            clusters[head] = next_id
            next_id += 1
        t["cluster_id"] = clusters[head]
    return topics


async def _cluster_via_llm(topics: List[Dict]) -> List[Dict]:
    import json
    import httpx
    from app.core.config import settings

    listing = "\n".join(f"{i}: {t['topic_text']}" for i, t in enumerate(topics))
    prompt = (
        "Group these video topic ideas into distinct content angles (max 10). "
        "Return ONLY a JSON object mapping each topic index (as a string) to an "
        f"integer cluster id starting at 1.\n\n{listing}"
    )
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": settings.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01"},
            json={"model": "claude-3-5-haiku-20241022", "max_tokens": 400,
                  "messages": [{"role": "user", "content": prompt}]},
            timeout=30,
        )
    text = resp.json()["content"][0]["text"]
    m = re.search(r"\{.*\}", text, re.DOTALL)
    mapping = json.loads(m.group()) if m else {}
    for i, t in enumerate(topics):
        t["cluster_id"] = int(mapping.get(str(i), 1))
    return topics
