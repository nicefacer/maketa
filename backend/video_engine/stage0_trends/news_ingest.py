"""
Stage 0 - News headline ingester
Wraps existing ScrapeGraphAI scraper for news headlines
"""
from typing import List, Dict


async def ingest_news(urls: List[str] = None) -> List[Dict]:
    """
    Pull latest headlines from configured news sources.
    Uses requests + BeautifulSoup as lightweight fallback.
    """
    if urls is None:
        urls = [
            "https://www.inman.com/category/real-estate-news/",
            "https://www.housingwire.com/",
        ]

    results = []
    try:
        import httpx
        from bs4 import BeautifulSoup

        async with httpx.AsyncClient() as client:
            for url in urls:
                try:
                    resp = await client.get(url, timeout=15, follow_redirects=True)
                    soup = BeautifulSoup(resp.text, "html.parser")

                    for headline in soup.find_all(["h1", "h2", "h3"], limit=10):
                        text = headline.get_text(strip=True)
                        if text and len(text) > 10:
                            results.append({
                                "topic_text": text,
                                "source": f"news/{url.split('/')[2]}",
                                "raw_mentions": 1,
                            })
                except Exception as e:
                    print(f"[news_ingest] Failed to fetch {url}: {e}")

    except ImportError:
        print("[news_ingest] httpx or bs4 not available")
    except Exception as e:
        print(f"[news_ingest] Error: {e}")

    return results
