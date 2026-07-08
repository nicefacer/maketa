# Grant/Funding Discovery & Application Pipeline — Developer Template

**Purpose:** Given a codebase and/or website, automatically (1) build a structured
company profile, (2) search US funding sources and rank matches, (3) hand ranked
matches to a human for approve/reject, (4) auto-fill and submit the application for
approved opportunities using the human-supplied answers/documents, and (5) monitor
inboxes for related correspondence, understand what's being asked, and draft
replies — including next-round / recurring funding cycles.

This doc is the handoff spec: architecture, the open source libraries to use at
each stage, a runnable repo scaffold, data contracts between stages, and a build
order. Everything here is open source or free-tier; the only paid line item is
LLM API usage (Claude/OpenAI/etc.) or a local model via Ollama if you want $0
inference.

---

## 0. Read this before writing code — eligibility reality check

Most opportunities on **Grants.gov** are restricted to nonprofits, tribal
governments, state/local governments, and universities. A for-profit LLC (like a
Section 8 education business or a media company) is usually **not** eligible for
the bulk of Grants.gov postings. The pipeline should still search Grants.gov
(cheap, no auth, good training data for the matcher) but the matcher/filter needs
an explicit "for-profit eligible" flag driven mostly by these other sources:

| Source | Why it fits a for-profit business |
|---|---|
| **SBIR.gov / SBIR.gov API** | Small Business Innovation Research — for-profit only, R&D-heavy tech projects (your automated content/data-pipeline work could qualify under DOD/NSF/DOE topics) |
| **SAM.gov Assistance Listings API** | Federal financial-assistance catalog (successor to CFDA) — some listings are open to for-profits (economic development, minority business programs) |
| **USDA REAP / state Economic Development Agencies** | Rural/energy/small-business grants, often for-profit eligible |
| **State & city economic development portals** | State-specific grant/loan programs for small business, minority-owned business, media/journalism, ed-tech |
| **Private foundations & corporate CSR programs** (Candid/Foundation Directory, corporate grant pages) | Not in Grants.gov at all — usually the best fit for a media/education business, but no unified API, so this leg is mostly **scraping + human curation**, not a government API |
| **Nonprofit fiscal sponsorship route** | If the news platform has a public-interest/journalism angle, partnering with a fiscal sponsor (e.g. a 501(c)(3) umbrella) opens nonprofit-only grants — a business decision, not a coding one, but worth flagging to the human reviewer |

Bake this eligibility logic into the matcher (Stage 2) as a hard filter, not just a
ranking signal, or the human reviewer will spend their time rejecting 90% of what
surfaces.

---

## 1. Architecture

```
┌──────────────────┐     ┌───────────────────┐     ┌──────────────────────┐
│ 1. PROFILE BUILDER│ →  │ 2. GRANT DISCOVERY │ →  │ 3. HUMAN REVIEW QUEUE│
│  (reads repo +     │     │  (search + score +│     │  (approve / reject / │
│   website → JSON    │     │   eligibility     │     │   answer required    │
│   company profile)  │     │   filter)         │     │   fields)            │
└──────────────────┘     └───────────────────┘     └──────────┬───────────┘
                                                                │ approved
                                                                ▼
                                                    ┌──────────────────────┐
                                                    │ 4. APPLICATION AGENT │
                                                    │  (fills + submits     │
                                                    │   forms w/ human-     │
                                                    │   provided answers)   │
                                                    └──────────┬───────────┘
                                                                │
                                                                ▼
                                                    ┌──────────────────────┐
                                                    │ 5. FOLLOW-UP AGENT   │
                                                    │  (reads replies,      │
                                                    │   classifies intent,  │
                                                    │   drafts responses,   │
                                                    │   tracks next-round   │
                                                    │   deadlines)          │
                                                    └──────────────────────┘
```

All five stages communicate through one shared, versioned JSON record per
opportunity (`schemas/opportunity.schema.json`) stored in Postgres — this is what
lets a human review step sit in the middle without breaking automation on either
side.

**Orchestration:** run the whole thing as **n8n** workflows (you already
self-host Postiz, so you have the Docker ops muscle for this) — n8n gives you a
visual pipeline with a human-approval node built in, native IMAP trigger,
built-in AI Agent nodes, and Qdrant/Postgres nodes out of the box. Use
Python microservices (below) as n8n "Execute Command" / HTTP nodes for the
heavier lifting (embeddings, Playwright automation, document parsing).

---

## 2. Library matrix by stage

### Stage 1 — Profile Builder (codebase + website → structured profile)

| Task | Library | Notes |
|---|---|---|
| Repo ingestion & chunking | **LlamaIndex** (`llama-index-readers-file`, `SimpleDirectoryReader`) or **LangChain** `GitLoader` | Walks the repo, respects `.gitignore` |
| Website ingestion | **Crawl4AI** (open source, LLM-friendly markdown output) or **trafilatura** | Pulls clean text from your news platform + course site |
| Embeddings + vector store | **Chroma** (embedded, zero-ops) or **Qdrant** (if you want it shared with n8n's built-in node) | Chroma is simplest for a single-team internal tool |
| Structured extraction (turn text → the JSON profile below) | Claude/OpenAI **structured outputs** (JSON schema mode) via LangChain `with_structured_output` or raw API call | This is the step that produces `company_profile.json` |
| Repo static facts (languages, deps, size) | **GitHub REST API** (`api.github.com`) or local `git log`/`cloc` | Cheap signal for tech-grant eligibility (e.g., SBIR wants R&D language) |

Output contract: `schemas/company_profile.schema.json` (see file in this repo).

### Stage 2 — Grant / Funding Discovery

| Task | Library / API | Notes |
|---|---|---|
| Federal grants (nonprofit/gov, but cheap signal) | **Grants.gov REST Search API** (`api.grants.gov/v1/api/search2`, `fetchOpportunity`) — **no auth required** for search | Free, unauthenticated, JSON |
| Federal assistance listings (successor to CFDA) | **SAM.gov Assistance Listings Public API** | Requires a free SAM.gov account + public API key |
| SBIR/STTR (for-profit R&D) | **SBIR.gov API** (`api.www.sbir.gov/public/api/solicitations`) | No key required |
| Ingestion/ETL glue | **dlt (data load tool)**, open source Python ETL | Has a ready-made Grants.gov source (`dlthub.com/context/source/grantsgov`) that handles pagination/auth/schema — saves you writing the client from scratch |
| State/foundation sources with no API | **Playwright** or **Crawl4AI** scrapers, one per source (Sofascore-style approach you already use for sports data) | Treat like the SportyBet scraping work — same pattern, different site |
| Matching / ranking | Embed the `company_profile.json` and each opportunity's description with the same embedding model, cosine-similarity rank in **Chroma/Qdrant**, then an LLM pass to write a 2–3 sentence "why this fits" + eligibility flag | Two-stage: cheap vector filter → LLM re-rank on the top N only, to control token cost |
| Storage / scheduling | **PostgreSQL** + a cron job (or n8n schedule trigger) running daily/weekly | Keep a `first_seen_at` / `last_seen_at` per opportunity so you can detect *new* postings without re-reviewing old ones |

### Stage 3 — Human Review Queue

| Task | Library | Notes |
|---|---|---|
| Review UI | **Streamlit** or **Appsmith** (open source Retool alternative) or a simple **Next.js** page hitting the Postgres table | Streamlit is fastest to ship: a table of ranked opportunities, approve/reject buttons, a text box for "answers only a human can supply" (mission statement variants, EIN/UEI, financials) |
| Notifications for new matches | n8n → Slack/Email/WhatsApp node | You already route ICT trading alerts to WhatsApp — same webhook pattern works here |
| Storing human-supplied answers | Postgres table `application_answers` keyed by a stable `question_hash` (see schema) | Lets Stage 4 look up "have we answered a question like this before" across applications |

### Stage 4 — Application Agent (fill + submit)

This is the highest-variance stage — how you submit depends entirely on the
opportunity source:

| Submission channel | Approach | Library |
|---|---|---|
| **Grants.gov Workspace (SF-424 family forms)** | Grants.gov's true submission path is **System-to-System (S2S)**, which is SOAP/XML and needs a digital certificate + EBiz POC account — not a simple REST call. For a small team, it is usually more practical to have the Application Agent **pre-fill the PDF/XFA forms** and hand a completed package to a human to upload via the Grants.gov Workspace UI, rather than building a full S2S client. | **pypdf** / **pdfrw** / **PDFtk** to fill AcroForm/XFA fields programmatically |
| **Private foundation / state portal web forms** (the common case for a media/education business) | Full browser automation: navigate, fill fields with the human-approved answers, attach documents, stop **before** the final submit click for a second human confirmation click (Explicit-permission pattern) | **Playwright** (deterministic, scriptable) as the base layer, optionally wrapped by **browser-use** (open source, LLM decides what to click when the form layout is unpredictable/JS-heavy) |
| **Email-only applications** (some small/local grants ask you to just email a proposal) | Generate the proposal doc from the profile + human answers, attach, send via your existing SMTP setup | Reuses the outreach-app SMTP stack you already spec'd |

Guardrail to build in from day one: the agent **fills but does not click final
submit** without an explicit human confirmation step, mirroring how your Section 8
outreach app requires human review before send. Grant applications are
one-shot and often legally binding (certifications, signatures) — this is not a
place to fully remove the human.

### Stage 5 — Follow-up / Correspondence Agent

| Task | Library | Notes |
|---|---|---|
| Inbox monitoring | n8n **Email Trigger (IMAP)** node, or `imap-tools` (Python) if you want it outside n8n | Same IMAP pattern as the n8n email-automation templates |
| Intent classification (question vs. rejection vs. request for more docs vs. award notice vs. next-round announcement) | Small classifier prompt against Claude/GPT with a fixed label set, or a local Ollama model (Llama 3.2 3B is enough for classification) for near-zero marginal cost | LangChain `with_structured_output` or a raw prompt returning `{"intent": "...", "confidence": ...}` |
| Reply drafting grounded in your actual application content | RAG over the specific application's stored Q&A + the `company_profile.json` in Chroma/Qdrant, so the reply references what you actually submitted rather than hallucinating | LlamaIndex or LangChain RAG chain |
| Draft vs. auto-send | High-confidence, low-stakes replies (e.g. "we received your application, no action needed") → auto-acknowledge. Anything involving a commitment, a document request, or a rejection appeal → **draft only**, human sends | Matches the Explicit-permission rule for sending messages on someone's behalf |
| Next-round tracking | A `funding_cycles` table: opportunity → typical reopen cadence (annual, quarterly) → n8n schedule trigger that re-runs Stage 2's search a set number of weeks before the historical reopen date | This is what makes "follow up next round" actually happen instead of being a one-off |

---

## 3. Suggested build order (MVP → V2)

1. **Profile Builder** — get `company_profile.json` production quality first;
   every other stage depends on it being accurate.
2. **Grant Discovery**, Grants.gov + SBIR.gov only (both are keyless/free) — prove
   the matching/ranking loop end-to-end before adding scrapers.
3. **Review Queue** — even a bare Streamlit table with two buttons is enough to
   unblock stage 4/5 development in parallel.
4. **Application Agent**, PDF-fill path first (Grants.gov forms), browser
   automation path second (it's the more fragile, higher-maintenance piece).
5. **Follow-up Agent** last — it depends on there being real applications in
   flight to test against.
6. **V2**: add SAM.gov Assistance Listings, state/foundation scrapers, and the
   next-round scheduler once the core loop is proven on a handful of real
   applications.

---

## 4. Repo layout in this template

```
grant-pipeline-template/
├── README.md                      ← this file
├── docker-compose.yml             ← Postgres + Chroma/Qdrant + n8n, one command up
├── .env.example
├── schemas/
│   ├── company_profile.schema.json
│   └── opportunity.schema.json
├── services/
│   ├── profile_builder/           ← Stage 1
│   ├── grant_discovery/           ← Stage 2
│   ├── review_dashboard/          ← Stage 3
│   ├── application_agent/         ← Stage 4
│   └── followup_agent/            ← Stage 5 (n8n workflow export lives here)
└── docs/
    └── ARCHITECTURE.md
```

Each `services/*` folder has its own README with the specific setup steps and a
stub script to start from — the stubs are intentionally thin; treat them as the
skeleton to fill in, not finished code.

## 5. Quick start

```bash
cp .env.example .env          # add your LLM API key + Grants.gov/SAM.gov keys
docker compose up -d          # brings up Postgres, Qdrant, and n8n
# then:
cd services/profile_builder && pip install -r requirements.txt && python build_profile.py
```
