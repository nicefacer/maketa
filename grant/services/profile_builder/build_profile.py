"""
Stage 1: Profile Builder (stub)

Reads COMPANY_REPO_PATHS + COMPANY_WEBSITE_URLS from .env, extracts text,
and asks an LLM to fill out company_profile.schema.json via structured output.

This is a skeleton -- fill in the TODOs. It is intentionally not wired to a
specific vector DB write yet; add that once Stage 2's matcher is being built,
so you don't design the embedding schema twice.
"""
import json
import os
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv()

REPO_PATHS = [p for p in os.getenv("COMPANY_REPO_PATHS", "").split(",") if p]
WEBSITE_URLS = [u for u in os.getenv("COMPANY_WEBSITE_URLS", "").split(",") if u]

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "schemas", "company_profile.schema.json")


def load_repo_text(paths: list[str]) -> str:
    """TODO: replace with llama_index.core.SimpleDirectoryReader or a GitLoader.
    Keep it to README/docs/package manifests first -- don't ingest the whole
    source tree, it's expensive and mostly noise for this use case."""
    raise NotImplementedError


def load_website_text(urls: list[str]) -> str:
    """TODO: use crawl4ai.AsyncWebCrawler to pull clean markdown for each URL."""
    raise NotImplementedError


def extract_profile(raw_text: str) -> dict:
    """TODO: call Claude/OpenAI with response_format / tool-use forcing the
    output to match schemas/company_profile.schema.json. Validate with
    jsonschema before returning."""
    raise NotImplementedError


def main():
    repo_text = load_repo_text(REPO_PATHS) if REPO_PATHS else ""
    website_text = load_website_text(WEBSITE_URLS) if WEBSITE_URLS else ""
    combined = f"{repo_text}\n\n{website_text}"

    profile = extract_profile(combined)
    profile["generated_at"] = datetime.now(timezone.utc).isoformat()

    out_path = os.path.join(os.path.dirname(__file__), "company_profile.json")
    with open(out_path, "w") as f:
        json.dump(profile, f, indent=2)

    print(f"Wrote {out_path}")
    # TODO: also upsert into Postgres `company_profile` table so Stage 2 can read it.


if __name__ == "__main__":
    main()
