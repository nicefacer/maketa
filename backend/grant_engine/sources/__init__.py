"""Discovery sources. Each source exposes `async def fetch(ctx) -> list[dict]`
returning normalized opportunities (grant_engine.models.normalize_opportunity)."""
from typing import Callable, Dict, List

from . import grants_gov, sbir_gov, awesome_grants, curated_web, web_search

# Registry: source key -> (kind, coroutine fetch(ctx))
REGISTRY: Dict[str, dict] = {
    "web_search": {"kind": "web", "fetch": web_search.fetch,
                   "label": "Open web search (whole internet)"},
    "grants_gov": {"kind": "api", "fetch": grants_gov.fetch, "label": "Grants.gov"},
    "sbir_gov": {"kind": "api", "fetch": sbir_gov.fetch, "label": "SBIR.gov"},
    "awesome_grants": {"kind": "curated", "fetch": awesome_grants.fetch,
                       "label": "awesome-grants (OSS/web3 list)"},
}

# Curated web sources (one entry per configured site)
for key, meta in curated_web.CURATED_SOURCES.items():
    REGISTRY[key] = {
        "kind": meta["kind"],
        "label": meta["label"],
        "fetch": curated_web.make_fetch(key),
    }


def all_source_keys() -> List[str]:
    return list(REGISTRY.keys())


def default_source_keys() -> List[str]:
    # Keyless, reliable-first ordering; curated web sources included.
    return all_source_keys()
