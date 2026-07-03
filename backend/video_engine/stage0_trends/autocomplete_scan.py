"""
Stage 0 - Autocomplete trend scanner
Hits Google/YouTube autocomplete endpoints for seed phrases
"""
from typing import List, Dict
import httpx


async def scan_autocomplete(seed_phrases: List[str]) -> List[Dict]:
    """
    Hit autocomplete endpoints for a rotating list of seed phrases.
    Returns list of suggested topics with source attribution.
    """
    results = []

    async def fetch_google(phrase: str) -> List[str]:
        try:
            url = f"https://suggestqueries.google.com/complete/search?client=firefox&q={phrase}"
            async with httpx.AsyncClient() as client:
                resp = await client.get(url, timeout=10)
                data = resp.json()
                return data[1] if len(data) > 1 and isinstance(data[1], list) else []
        except Exception as e:
            print(f"[autocomplete_scan] Google suggest failed for '{phrase}': {e}")
            return []

    async def fetch_youtube(phrase: str) -> List[str]:
        try:
            url = f"https://suggestqueries.google.com/complete/search?client=youtube&q={phrase}"
            async with httpx.AsyncClient() as client:
                resp = await client.get(url, timeout=10)
                data = resp.json()
                return data[1] if len(data) > 1 and isinstance(data[1], list) else []
        except Exception as e:
            print(f"[autocomplete_scan] YouTube suggest failed for '{phrase}': {e}")
            return []

    for phrase in seed_phrases:
        google_suggestions = await fetch_google(phrase)
        youtube_suggestions = await fetch_youtube(phrase)

        for suggestion in google_suggestions:
            results.append({
                "topic_text": suggestion if isinstance(suggestion, str) else suggestion[0],
                "source": "autocomplete/google",
                "raw_mentions": 1,
            })

        for suggestion in youtube_suggestions:
            results.append({
                "topic_text": suggestion if isinstance(suggestion, str) else suggestion[0],
                "source": "autocomplete/youtube",
                "raw_mentions": 1,
            })

    return results
