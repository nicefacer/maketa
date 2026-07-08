"""
Stage 4: Application Agent (stub)

Fills (does NOT submit) an application for an approved opportunity, using the
company_profile.json and the human-supplied application_answers.

Two paths:
  - fill_pdf_form():   Grants.gov-style downloadable PDF/XFA forms
  - fill_web_form():   private foundation / state-portal web applications

Both stop short of clicking final submit -- see README.md guardrail section.
"""
import argparse
import json
import os

from dotenv import load_dotenv

load_dotenv()


def load_opportunity(opportunity_id: str) -> dict:
    """TODO: SELECT * FROM opportunities WHERE opportunity_id = ...
    Must be in status='approved_for_application'."""
    raise NotImplementedError


def load_answers(opportunity_id: str) -> list[dict]:
    """TODO: SELECT * FROM application_answers WHERE opportunity_id = ...
    joined against the question_hash table for reuse across applications."""
    raise NotImplementedError


def fill_pdf_form(opportunity: dict, answers: list[dict]) -> str:
    """TODO: use pypdf/pdfrw to fill the downloaded SF-424 (or program-specific)
    AcroForm/XFA fields. Return the path to the filled PDF package.
    Does NOT touch Grants.gov Workspace directly -- hand the filled PDF to a
    human to upload via the Workspace UI, per the S2S cost/benefit note in
    README.md."""
    raise NotImplementedError


async def fill_web_form(opportunity: dict, answers: list[dict]) -> str:
    """TODO: use Playwright (deterministic) or browser-use (LLM-driven, for
    unpredictable layouts) to navigate to opportunity['url'], fill each field
    from `answers`, take a full-page screenshot, and STOP before any submit
    button. Return the path to the screenshot for human review."""
    raise NotImplementedError


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--opportunity-id", required=True)
    args = parser.parse_args()

    opportunity = load_opportunity(args.opportunity_id)
    answers = load_answers(args.opportunity_id)

    if opportunity["source"] in ("grants_gov",):
        result_path = fill_pdf_form(opportunity, answers)
    else:
        import asyncio
        result_path = asyncio.run(fill_web_form(opportunity, answers))

    print(f"Filled application ready for human confirmation: {result_path}")
    # TODO: UPDATE opportunities SET status='application_in_progress' WHERE opportunity_id=...
    # TODO: notify the human reviewer (n8n webhook) that a filled application is ready to confirm


if __name__ == "__main__":
    main()
