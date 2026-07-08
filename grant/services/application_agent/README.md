# Stage 4 — Application Agent

Takes an `approved_for_application` opportunity plus its `required_answers`
and either (a) fills a PDF/XFA form package for Grants.gov-style submissions,
or (b) drives a browser to fill a web-form application, **stopping before the
final submit click** for a human to confirm.

## Libraries
| Path | Library |
|---|---|
| PDF/XFA form filling (Grants.gov SF-424 family) | `pypdf`, `pdfrw`, or `pdftk` (CLI, wrapped via subprocess) |
| Web-form filling, deterministic | `playwright` (Python) |
| Web-form filling, layout unpredictable / heavy JS | `browser-use` (open source, LLM decides what to click — wraps Playwright) |
| Document generation (proposal narratives, budget tables) | Reuse your existing `docx`/`pdf` generation tooling |

## Run
```bash
pip install -r requirements.txt
playwright install chromium
python apply_agent.py --opportunity-id <id>
```

## Guardrail — read before wiring this into anything automatic
This service must **never** click a final "Submit"/"Sign and Submit" control on
its own. Grant applications are frequently legally binding (certifications,
signatures, personally identifiable information) and often can't be
un-submitted. The agent's job ends at "form is filled, screenshot attached,
awaiting human go-ahead" — wire the final send through the same
explicit-confirmation pattern used elsewhere in this stack (Section 8 outreach
app, invoice-chase, etc.): draft → human reviews the filled form/screenshot →
human clicks confirm in the review dashboard → *then* the agent submits.

## Notes for the dev team
- Store a screenshot + the exact filled values for every submission attempt
  in Postgres (`application_submissions` table) — this is your audit trail
  and also what Stage 5 uses to answer follow-up questions accurately.
- For Grants.gov specifically: true system-to-system submission requires a
  SOAP/XML client + a digital certificate + an EBiz POC account. Unless your
  team is regularly submitting dozens of Grants.gov applications a month, it's
  usually cheaper to pre-fill the downloadable PDF forms and have a human
  upload the finished package through the Grants.gov Workspace UI than to
  build and maintain a full S2S integration.
