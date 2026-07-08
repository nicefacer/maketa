# Stage 5 — Follow-up / Correspondence Agent

This stage is built almost entirely as an **n8n workflow** (imported from
`workflows/followup_agent.json`) rather than a standalone Python service,
because the moving parts — IMAP polling, LLM classification, conditional
send-vs-draft, scheduling — map directly onto n8n's built-in nodes and you
already run n8n in this stack.

## What the workflow does
1. **Email Trigger (IMAP)** node polls the shared inbox for new mail.
2. **AI Agent / Text Classifier node** labels each message against a fixed set:
   `question`, `document_request`, `rejection`, `award_notice`,
   `next_round_announcement`, `other`.
3. **RAG lookup** (Qdrant node, querying the specific application's stored
   Q&A + `company_profile.json`) retrieves grounding context before drafting.
4. **Branch on confidence + category:**
   - Low-stakes acknowledgments (e.g. "we received your application") →
     auto-reply.
   - Anything involving a commitment, additional documents, or a rejection
     appeal → **draft only**, saved to a Gmail/IMAP draft folder or posted to
     the review dashboard for a human to send.
5. **Award / rejection detected** → update `opportunities.status` in Postgres.
6. **`next_round_announcement` detected, or `close_date` + `typical_reopen_cadence`
   reached** → re-trigger Stage 2's search for that specific funder a set
   number of weeks ahead of the historical reopen date, and notify the human.

## Libraries / nodes
- n8n **Email Trigger (IMAP)**, **AI Agent**, **Qdrant**, **Postgres**,
  **Schedule Trigger**, **Slack/Email** notification nodes — all built in
- If you'd rather run this outside n8n: `imap-tools` (Python) for inbox
  access + LangChain/LlamaIndex for the RAG-grounded draft, same logic.

## Setup
1. Import `workflows/followup_agent.json` into your n8n instance (n8n UI →
   Workflows → Import from File).
2. Set the IMAP/SMTP credentials in n8n's credential store (do **not** hardcode
   them in the workflow JSON).
3. Point the Qdrant node at the same collection Stage 1/2 write to.

## Guardrail
Auto-send is opt-in per category and starts **off** for every category except
plain acknowledgments. Anything that reads as a commitment, a legal
certification, or a substantive answer to a funder's question should land as a
draft for a human to review and send — matching the same
explicit-confirmation pattern as Stage 4.
