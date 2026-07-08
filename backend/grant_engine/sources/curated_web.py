"""Curated web sources — the specific funding sites to scrape.

Each entry is a config row driving the generic program-link extractor. SPA-heavy
sites (their content is rendered client-side) may yield little from a static fetch;
those are flagged `spa: True` and are the candidates for a Playwright upgrade later.
Everything degrades gracefully (returns [] on failure) so one dead site never
breaks a discovery run.
"""
from typing import Callable, Dict, List

from grant_engine.models import normalize_opportunity
from grant_engine.sources.base import fetch_html, extract_program_links

CURATED_SOURCES: Dict[str, dict] = {
    "opentech_fund": {
        "label": "Open Technology Fund",
        "kind": "foundation",
        "urls": ["https://www.opentech.fund/funds/", "https://www.opentech.fund/"],
        "eligible": True,   # OTF funds companies/independents on internet-freedom tech
    },
    "sequoia_oss": {
        "label": "Sequoia Open Source",
        "kind": "oss",
        "urls": ["https://www.sequoiacap.com/oss/"],
        "eligible": True,
    },
    "mozilla_grants": {
        "label": "Mozilla Foundation Grantmaking",
        "kind": "foundation",
        "urls": ["https://www.mozillafoundation.org/en/what-we-do/grantmaking/"],
        "eligible": None,
    },
    "fund_1517": {
        "label": "1517 Fund",
        "kind": "foundation",
        "urls": ["https://www.1517fund.com/", "https://www.1517fund.com/grants/"],
        "eligible": True,   # 1517 backs pre-idea/dropout founders (for-profit)
    },
    "numfocus": {
        "label": "NumFOCUS",
        "kind": "oss",
        "urls": ["https://numfocus.org/programs/small-development-grants",
                 "https://numfocus.org/projects-overview"],
        "eligible": True,
    },
    "ethereum_esp": {
        "label": "Ethereum Foundation ESP",
        "kind": "crypto",
        "urls": ["https://esp.ethereum.foundation/funded-projects",
                 "https://esp.ethereum.foundation/"],
        "eligible": True,
        "spa": True,
    },
    "karmahq": {
        "label": "Karma GAP Funding Map",
        "kind": "crypto",
        "urls": ["https://www.karmahq.xyz/funding-map"],
        "eligible": True,
        "spa": True,
    },
    "cryptoneur": {
        "label": "Cryptoneur Web3 Grants",
        "kind": "crypto",
        "urls": ["https://cryptoneur.xyz/en/web3-grants"],
        "eligible": True,
        "spa": True,
    },
    "coinlaunch": {
        "label": "CoinLaunch Grants",
        "kind": "crypto",
        "urls": ["https://coinlaunch.space/events-contests/grant/"],
        "eligible": True,
    },
    "alphagrowth": {
        "label": "AlphaGrowth Crypto/Web3 Grants",
        "kind": "crypto",
        "urls": ["https://alphagrowth.io/crypto-web3-grants-list"],
        "eligible": True,
        "spa": True,   # Cloudflare-protected; static fetch often blocked
    },
}


def make_fetch(key: str) -> Callable:
    cfg = CURATED_SOURCES[key]

    async def fetch(ctx: dict) -> List[dict]:
        seen = set()
        out = []
        for url in cfg["urls"]:
            html = await fetch_html(url)
            if not html:
                continue
            for item in extract_program_links(html, url):
                if item["url"].lower() in seen:
                    continue
                seen.add(item["url"].lower())
                out.append(normalize_opportunity(
                    source=key,
                    source_kind=cfg["kind"],
                    title=item["title"],
                    funder=cfg["label"],
                    url=item["url"],
                    description=item.get("context") or item["title"],
                    eligibility_text=item.get("context", ""),
                    eligible_for_for_profit=cfg.get("eligible"),
                    tags=[cfg["kind"], key],
                ))
            if out:
                break  # first URL that yields results wins
        return out

    return fetch
