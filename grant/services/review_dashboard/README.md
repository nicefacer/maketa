# Stage 3 — Human Review Queue

A minimal Streamlit app over the Postgres `opportunities` table. This is
deliberately the least "AI" part of the pipeline — it exists so a human can:

1. See every `pending_human_review` opportunity with its `match_score` and
   `match_rationale`.
2. Approve or reject with one click.
3. Fill in the `required_answers` a human has to supply (mission-statement
   variants, EIN/UEI, financial figures, board member bios) that Stage 4 can't
   invent on its own.

## Libraries
- `streamlit`
- `psycopg2` / `sqlalchemy` for the Postgres connection

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

Or via `docker compose up review-dashboard` (see the repo-root
`docker-compose.yml`) — served on `http://localhost:8501`.

## Notes for the dev team
- Keep `application_answers` keyed by a stable `question_hash` (e.g. a hash of
  the normalized question text) rather than by opportunity — that's what lets
  Stage 4 auto-suggest an answer from a *previous* application when a new
  opportunity asks a near-identical question, cutting down repeat human effort
  over time.
- Send a notification (n8n → email/Slack/WhatsApp) whenever a new opportunity
  lands in the queue, rather than making the human poll the dashboard.
