# Architecture Notes

## Why a shared Postgres record instead of five separate databases
Every stage reads and writes the same `opportunities` row (schema in
`schemas/opportunity.schema.json`) as it moves through
`discovered → pending_human_review → approved_for_application →
application_in_progress → application_submitted → awaiting_response →
awarded/declined/next_round_watch`. This is what lets a human sit in the
middle of an otherwise-automated pipeline without the system losing track of
state, and it gives you one place to look when debugging "why didn't this
opportunity get followed up on."

## Why n8n as the orchestrator instead of Airflow/Temporal/Prefect
- You already run Docker-based self-hosted services (Postiz) — same ops
  profile.
- Built-in IMAP trigger, AI Agent node, Qdrant/Postgres nodes, and a visual
  human-approval pattern cover four of the five stages without custom glue
  code.
- Airflow/Temporal are better suited to pure-batch/data-engineering pipelines
  with no human-in-the-loop step; this pipeline's whole point is the human
  gate in the middle, which n8n is built around.

## Why two-stage matching (vector filter, then LLM re-rank) instead of an LLM
## call per opportunity
Grants.gov alone returns thousands of active opportunities. Sending every
description to an LLM to check "does this fit us" is slow and unnecessarily
expensive. Embed once, cosine-similarity rank cheaply, and only spend LLM
tokens writing the rationale for the ~20 opportunities that already cleared
the eligibility filter and the similarity threshold.

## Why the Application Agent stops before the final submit click
Two reasons, both non-negotiable:
1. Grants.gov and most foundation applications include certifications
   (federal debarment, lobbying disclosures, financial attestations) that are
   legally binding — a mis-filled or auto-submitted certification is a real
   liability, not just an inconvenience.
2. Most of these applications are one-shot: once submitted, you often can't
   edit or resubmit for that cycle. A bug in the fill logic caught *before*
   submission costs nothing; caught after, it costs the whole application
   cycle (often a year).

## Why the follow-up agent defaults to draft-only
Same logic as Stage 4 — an auto-sent reply that concedes a point, promises a
timeline, or answers a program officer's question incorrectly can affect
whether you get funded. Acknowledgment-only replies ("thanks, we received it")
are the one category safe to fully automate; everything else is draft +
human-send until you've built enough track record to trust specific templates.

## Suggested Postgres schema (see `schemas/*.schema.json` for full field lists)
```sql
CREATE TABLE company_profile (
  id SERIAL PRIMARY KEY,
  profile_json JSONB NOT NULL,
  generated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE opportunities (
  opportunity_id TEXT PRIMARY KEY,
  source TEXT NOT NULL,
  title TEXT,
  agency_or_funder TEXT,
  url TEXT,
  description_raw TEXT,
  posted_date DATE,
  close_date DATE,
  eligible_for_for_profit BOOLEAN,
  match_score NUMERIC,
  match_rationale TEXT,
  status TEXT NOT NULL DEFAULT 'discovered',
  human_notes TEXT,
  submitted_at TIMESTAMPTZ,
  typical_reopen_cadence TEXT,
  first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE application_answers (
  id SERIAL PRIMARY KEY,
  question_hash TEXT NOT NULL,
  opportunity_id TEXT REFERENCES opportunities(opportunity_id),
  question_text TEXT,
  answer_text TEXT,
  provided_by TEXT NOT NULL DEFAULT 'human',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_application_answers_question_hash ON application_answers(question_hash);
```
