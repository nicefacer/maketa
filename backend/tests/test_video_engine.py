"""
Unit tests for the hardened video pipeline logic (no DB / ffmpeg / network needed).
Run:  cd backend && python -m pytest tests/ -q
"""
import asyncio

from video_engine.quality import check_script
from video_engine.validation import validate_rendered_video
from video_engine.preflight import _has_module
from video_engine.run_daily import _content_hash
from video_engine.stage0_trends.score_and_cluster import score_and_cluster, _keywords


# ── Quality / brand-safety gate ──────────────────────────────

def test_quality_good_script_passes():
    r = check_script(
        "Section 8 works on a simple process. Once a unit is approved, the housing "
        "authority portion is dependable. Here is how to set it up the right way.",
        "How Section 8 rent actually works")
    assert r["ok"], r["issues"]


def test_quality_banned_claim_fails():
    r = check_script(
        "This is a risk-free way to make guaranteed returns with almost no effort at all today.",
        "x")
    assert not r["ok"]
    assert any("banned" in i for i in r["issues"])


def test_quality_placeholder_fails():
    r = check_script(
        "Here is the plan [INSERT VALUE] that anyone can follow to build steady income now.",
        "x")
    assert not r["ok"]


def test_quality_too_short_fails():
    assert not check_script("hi", "x")["ok"]


def test_quality_guaranteed_figure_fails():
    r = check_script(
        "We guarantee you will make $5000 every month with this one simple trick, starting now.",
        "x")
    assert not r["ok"]


# ── Render validation ────────────────────────────────────────

def test_validation_missing_file():
    assert not validate_rendered_video("/no/such/file.mp4")["ok"]


def test_validation_tiny_file(tmp_path):
    p = tmp_path / "x.mp4"
    p.write_bytes(b"0" * 100)
    r = validate_rendered_video(str(p))
    assert not r["ok"] and "too small" in r["reason"]


# ── Content hash (idempotency) ───────────────────────────────

def test_content_hash_normalized_and_distinct():
    assert _content_hash("Hello   World") == _content_hash("hello world")
    assert _content_hash("a") != _content_hash("b")


# ── Preflight helper ─────────────────────────────────────────

def test_has_module():
    assert _has_module("os") is True
    assert _has_module("definitely_not_a_real_module_xyz") is False


# ── Trend scoring (dedup + cluster assignment, no DB) ────────

def test_keywords_extraction():
    kw = _keywords("How to get Section 8 rentals started")
    assert "section" in kw and "rentals" in kw
    assert "how" not in kw  # stopword


def test_scoring_dedups_and_clusters():
    topics = [
        {"topic_text": "Section 8 rentals guide", "raw_mentions": 50, "source": "reddit"},
        {"topic_text": "Section 8 rentals guide", "raw_mentions": 10, "source": "reddit"},  # dup
        {"topic_text": "Crypto treasury dashboard", "raw_mentions": 5, "source": "news"},
    ]
    scored = asyncio.run(score_and_cluster(
        "11111111-1111-1111-1111-111111111111", topics, "section8"))
    texts = [t["topic_text"] for t in scored]
    assert texts.count("Section 8 rentals guide") == 1      # deduplicated
    assert all("cluster_id" in t for t in scored)           # clustered
    assert scored == sorted(scored, key=lambda t: t["score"], reverse=True)  # ordered
