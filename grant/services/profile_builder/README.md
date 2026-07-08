# Stage 1 — Profile Builder

Reads the codebase(s) + website(s) listed in `.env` and produces
`company_profile.json`, validated against `schemas/company_profile.schema.json`.

## Libraries
- `llama-index` (repo/document ingestion + chunking)
- `crawl4ai` (website → clean markdown; handles JS-rendered pages)
- `chromadb` (local embedding store, used later by Stage 2's matcher)
- `anthropic` or `openai` SDK for the structured-extraction call

## Run
```bash
pip install -r requirements.txt
python build_profile.py
```

Outputs `company_profile.json` in this folder and upserts it into the shared
Postgres `company_profile` table (single row, versioned by `generated_at`) so
Stage 2 always reads the latest one.

## Notes for the dev team
- Keep this idempotent — re-running it should overwrite, not duplicate.
- The "traction_metrics" and "eligibility_flags" fields in the schema are
  free-form; don't over-engineer extraction here, a single well-crafted
  structured-output prompt against the concatenated repo READMEs + website text
  will get you 90% of the way.
- If multiple repos/products exist (course platform, news site, sports-data
  tooling), extract each into `products[]` rather than trying to merge them
  into one blurry summary — the funding matcher in Stage 2 works better with
  distinct products it can match against distinct grant categories.
