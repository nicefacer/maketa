"""Rank opportunities against the search focus (keyword-overlap; no heavy deps).

The README suggests embeddings + LLM re-rank; that requires a vector store and
per-run token spend. For a dependency-light standalone tool we use TF-style
keyword overlap against the focus areas, which is deterministic, fast, and free.
An optional LLM rationale pass can be layered on the top N later.
"""
import math
import re
from collections import Counter
from typing import List

_STOP = {
    "the", "a", "an", "of", "to", "in", "on", "for", "and", "or", "is", "are",
    "with", "your", "you", "this", "that", "it", "we", "our", "grants", "grant",
    "funding", "fund", "program", "programs",
}


def _tokens(text: str) -> List[str]:
    return [w for w in re.findall(r"[a-z0-9]+", (text or "").lower())
            if len(w) > 2 and w not in _STOP]


def rank(opportunities: List[dict], focus_areas: List[str], query: str = "") -> List[dict]:
    focus_tokens = Counter(_tokens(" ".join(focus_areas) + " " + query))
    if not focus_tokens:
        for o in opportunities:
            o["match_score"] = 0.0
        return opportunities

    focus_norm = math.sqrt(sum(v * v for v in focus_tokens.values()))
    for o in opportunities:
        text = " ".join([o.get("title", ""), o.get("description_raw") or "",
                         " ".join(o.get("tags", []))])
        toks = Counter(_tokens(text))
        if not toks:
            o["match_score"] = 0.0
            continue
        dot = sum(focus_tokens[w] * toks.get(w, 0) for w in focus_tokens)
        norm = focus_norm * math.sqrt(sum(v * v for v in toks.values()))
        o["match_score"] = round(dot / norm, 4) if norm else 0.0

    opportunities.sort(key=lambda o: o["match_score"], reverse=True)
    return opportunities
