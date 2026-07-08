"""
Unit tests for the standalone grant engine (no DB / network).
Run:  cd backend && python -m pytest tests/test_grant_engine.py -q
"""
from datetime import date

from grant_engine.models import make_opportunity_id, normalize_opportunity
from grant_engine.eligibility import classify_eligibility, filter_eligible
from grant_engine.ranking import rank
from grant_engine.sources.awesome_grants import parse_markdown
from grant_engine.sources.base import extract_program_links


# ── ids + normalization ──────────────────────────────────────

def test_opportunity_id_stable_and_distinct():
    a = make_opportunity_id("grants_gov", "https://x.gov/1")
    b = make_opportunity_id("grants_gov", "https://x.gov/1")
    c = make_opportunity_id("grants_gov", "https://x.gov/2")
    assert a == b and a != c and a.startswith("grants_gov:")


def test_normalize_parses_dates_and_trims():
    o = normalize_opportunity("sbir_gov", "  Cool   Grant ", url="https://x",
                              close_date="12312025", posted_date="2025-01-05")
    assert o["title"] == "Cool Grant"
    assert o["close_date"] == date(2025, 12, 31)
    assert o["posted_date"] == date(2025, 1, 5)


# ── eligibility ──────────────────────────────────────────────

def test_eligibility_nonprofit_only_marked_false():
    o = normalize_opportunity("grants_gov", "X", description="Open to 501(c)(3) only applicants")
    classify_eligibility(o)
    assert o["eligible_for_for_profit"] is False


def test_eligibility_forprofit_hint_true():
    o = normalize_opportunity("foundation", "X", description="Open to startups and small business")
    classify_eligibility(o)
    assert o["eligible_for_for_profit"] is True


def test_filter_keeps_true_and_unknown_drops_false():
    opps = [
        normalize_opportunity("a", "nonprofit", description="nonprofit only"),
        normalize_opportunity("b", "startup", description="open to startups"),
        normalize_opportunity("c", "vague", description="a funding program"),
    ]
    kept = filter_eligible(opps)
    titles = {o["title"] for o in kept}
    assert "startup" in titles and "vague" in titles and "nonprofit" not in titles


# ── ranking ──────────────────────────────────────────────────

def test_ranking_orders_by_focus_overlap():
    opps = [
        normalize_opportunity("x", "Blockchain analytics grant for web3 builders", tags=["crypto"]),
        normalize_opportunity("y", "Rural farming equipment subsidy"),
    ]
    ranked = rank(opps, focus_areas=["blockchain", "web3", "analytics"])
    assert ranked[0]["title"].startswith("Blockchain")
    assert ranked[0]["match_score"] > ranked[1]["match_score"]


# ── awesome-grants markdown parsing ──────────────────────────

def test_parse_markdown_extracts_programs_with_section_tags():
    md = """# Awesome Grants
## Web3 & Crypto
- [Ethereum ESP](https://esp.ethereum.foundation) - Grants for Ethereum ecosystem
- [Gitcoin Grants](https://gitcoin.co/grants) — Quadratic funding for OSS
## Contributing
- [Guidelines](https://example.com/contributing) how to contribute
"""
    opps = parse_markdown(md)
    urls = [o["url"] for o in opps]
    assert "https://esp.ethereum.foundation" in urls
    assert "https://gitcoin.co/grants" in urls
    # Contributing section is skipped
    assert "https://example.com/contributing" not in urls
    esp = next(o for o in opps if "ethereum" in o["url"])
    assert "crypto" in esp["tags"] and esp["eligible_for_for_profit"] is True


# ── generic HTML link extraction ─────────────────────────────

def test_request_analyzer_detects_signals_heuristic():
    from grant_engine.request_analyzer import _heuristic, _detect_signals
    sigs = _detect_signals("private grants for women entrepreneurs and motherless homes")
    assert "women-owned" in sigs and "single-parent" in sigs and "small-business" in sigs
    r = _heuristic("grants for women entrepreneurs and motherless homes")
    assert len(r["search_queries"]) >= 4
    assert "women-owned" in r["eligibility_signals"]


def test_web_search_hint_and_href_decoding():
    from grant_engine.sources.web_search import GRANT_HINT, _SKIP
    from app.services.websearch import _decode_ddg_href
    assert GRANT_HINT.search("Foundation grant for women founders")
    assert not GRANT_HINT.search("Best coffee shops in Austin")
    assert _decode_ddg_href("//duckduckgo.com/l/?uddg=https%3A%2F%2Fx.org%2Fgrant") == "https://x.org/grant"
    assert _decode_ddg_href("https://direct.org/apply") == "https://direct.org/apply"
    assert _SKIP.search("www.google.com") and not _SKIP.search("fordfoundation.org")


def test_llm_provider_agnostic_resolution():
    from app.services import llm
    from app.core.config import settings
    orig = (settings.LLM_PROVIDER, settings.LLM_BASE_URL, settings.LLM_API_KEY, settings.LLM_MODEL,
            settings.ANTHROPIC_API_KEY, settings.OPENAI_API_KEY)
    try:
        # OpenAI-compatible custom endpoint (e.g. OpenRouter/Groq/Ollama)
        settings.LLM_PROVIDER = "openai"; settings.LLM_BASE_URL = "https://openrouter.ai/api/v1"
        settings.LLM_API_KEY = "sk-x"; settings.LLM_MODEL = "meta-llama/llama-3.3-70b-instruct"
        c = llm._resolve()
        assert c["provider"] == "openai" and c["base_url"].endswith("openrouter.ai/api/v1")
        assert c["model"] == "meta-llama/llama-3.3-70b-instruct" and llm.is_configured()
        # Anthropic native
        settings.LLM_PROVIDER = "anthropic"; settings.LLM_BASE_URL = ""; settings.LLM_API_KEY = "sk-ant"
        assert llm._resolve()["provider"] == "anthropic" and llm.is_configured()
        # Nothing configured
        settings.LLM_PROVIDER = "auto"; settings.LLM_API_KEY = ""; settings.ANTHROPIC_API_KEY = ""
        settings.OPENAI_API_KEY = ""; settings.LLM_BASE_URL = ""
        assert llm._resolve()["provider"] == "none" and not llm.is_configured()
    finally:
        (settings.LLM_PROVIDER, settings.LLM_BASE_URL, settings.LLM_API_KEY, settings.LLM_MODEL,
         settings.ANTHROPIC_API_KEY, settings.OPENAI_API_KEY) = orig


def test_extract_program_links_filters_noise():
    html = """
    <html><body>
      <nav><a href="/home">Home</a></nav>
      <ul>
        <li><a href="/grants/climate">Climate Innovation Grant</a> — up to $50k for startups</li>
        <li><a href="/about">About</a></li>
        <li><a href="https://ext.org/fellowship">Open Source Fellowship</a></li>
      </ul>
    </body></html>
    """
    links = extract_program_links(html, "https://funder.org")
    urls = [l["url"] for l in links]
    assert "https://funder.org/grants/climate" in urls
    assert "https://ext.org/fellowship" in urls
    assert "https://funder.org/about" not in urls  # noise filtered
