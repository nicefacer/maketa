"""
Stage 0 - Score and cluster topics
Normalizes raw topics, calls LLM to cluster into content angles,
weights by recency + mention count + past performance correlation
"""
from typing import List, Dict
from app.core.database import db


async def score_and_cluster(project_id: str, raw_topics: List[Dict],
                            product_line: str = "course") -> List[Dict]:
    """
    Takes raw topics from all scanners, runs LLM clustering,
    writes scored topics to video_topics table.
    """
    if not raw_topics:
        return []

    # Deduplicate by topic text (simple normalize)
    seen = set()
    unique_topics = []
    for t in raw_topics:
        key = t["topic_text"].lower().strip()
        if key and key not in seen:
            seen.add(key)
            unique_topics.append(t)

    # Pull past performance for weighting
    try:
        perf_rows = await db.fetch("""
            SELECT vp.views, vp.likes, vt.topic_text
            FROM video_performance vp
            JOIN videos v ON vp.video_id = v.id
            JOIN video_topics vt ON v.topic_id = vt.id
            WHERE vt.project_id = $1::uuid
        """, project_id)
    except Exception:
        perf_rows = []

    high_perf_keywords = set()
    for row in perf_rows:
        if row["views"] and row["views"] > 100:
            high_perf_keywords.update(row["topic_text"].lower().split())

    # Score: base weight + performance bonus
    scored = []
    for t in unique_topics:
        base = t.get("raw_mentions", 1)
        bonus = 0
        for word in t["topic_text"].lower().split():
            if word in high_perf_keywords:
                bonus += 0.5
        scored.append({
            "topic_text": t["topic_text"],
            "source": t.get("source", "unknown"),
            "raw_mentions": base,
            "score": base + bonus,
        })

    # Sort by score descending, return top 20
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:20]
