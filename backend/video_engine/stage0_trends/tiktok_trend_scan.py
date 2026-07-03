"""
Stage 0 - TikTok Creative Center trend scanner
Uses Playwright to scrape public trending hashtags
"""
from typing import List, Dict


async def scan_tiktok_trends(category: str = "business") -> List[Dict]:
    """
    Scrape TikTok Creative Center's public trending page for hashtags.
    Falls back gracefully if Playwright or the page is unavailable.
    """
    results = []

    try:
        from playwright.async_api import async_playwright

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(
                f"https://ads.tiktok.com/business/creativecenter/inspiration/popular/hashtag/pc/en?category={category}",
                timeout=30000,
                wait_until="networkidle",
            )
            await page.wait_for_timeout(3000)

            hashtags = await page.evaluate("""
                () => {
                    const items = document.querySelectorAll('[class*="hashtag"]');
                    return Array.from(items).slice(0, 30).map(el => ({
                        text: el.innerText.trim(),
                        score: parseInt(el.getAttribute('data-popularity') || '0')
                    }));
                }
            """)

            await browser.close()

            for tag in hashtags:
                results.append({
                    "topic_text": tag.get("text", ""),
                    "source": "tiktok/creative_center",
                    "raw_mentions": tag.get("score", 1),
                })

    except Exception as e:
        print(f"[tiktok_trend_scan] TikTok scan failed (non-critical): {e}")

    return results
