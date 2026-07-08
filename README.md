# S8 Outreach Engine

An automated lead generation and email outreach platform using ScrapeGraphAI, designed to run continuously with compliance features and comprehensive metrics.

## Features

- **Prompt-driven lead discovery**: By default the admin only writes a campaign prompt (niche/industry); the engine discovers **US** sources itself (LLM-built queries → self-hosted SearXNG or keyless DuckDuckGo → US-domain filter) and scrapes them with ScrapeGraphAI. Admins can optionally tick a box to supply specific URLs instead.
- **AI Personalization**: Generate personalized emails using Claude or OpenAI GPT-4
- **Email Sequences**: Automated 6-email follow-up sequences with timing
- **Throttled Sending**: 200-390 emails/day over 12 hours with randomized intervals
- **Source Attribution**: Track which sources generate the best leads and conversions
- **Compliance**: CAN-SPAM and GDPR compliant with global unsubscribe
- **Metrics Dashboard**: Comprehensive analytics with source tracking
- **Reply Management**: Inbox view for managing lead replies

## Tech Stack

### Backend
- Python 3.11+
- FastAPI
- PostgreSQL 15+
- Redis
- Celery (task queue)
- ScrapeGraphAI
- Anthropic Claude / OpenAI GPT-4

### Frontend
- React 18+
- Vite
- Tailwind CSS
- Recharts (data visualization)
- Lucide React (icons)

## Prerequisites

- Python 3.11 or higher
- Node.js 18 or higher
- PostgreSQL 15+
- Redis server
- One LLM API key (Anthropic Claude **or** OpenAI) — used by both the open-source
  ScrapeGraphAI extractor and email personalization
- Webmail SMTP + IMAP credentials
- Self-hosted open-source services (all free, run yourself — no SaaS keys):
  - **Reacher** backend for mailbox verification (`REACHER_API_URL`)
  - **Postiz** for video distribution (`POSTIZ_API_URL`, bundled in docker-compose)

> Everything here is open-source and self-hosted. ScrapeGraphAI is the OSS library
> (not the hosted API), Reacher is the OSS backend, and Postiz is self-hosted. There
> is no ScrapeGraphAI or ZeroBounce API key.

## Installation

### Backend Setup

1. Navigate to the backend directory:
```bash
cd backend
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up environment variables:
```bash
cp .env.example .env
```

Edit `.env` with your configuration (see `.env.example` for the full list):
```env
DATABASE_URL=postgresql://user:password@localhost:5432/s8_outreach
REDIS_URL=redis://localhost:6379
ANTHROPIC_API_KEY=your_key_here
# Outbound mail
SMTP_HOST=smtp.yourwebmail.com
SMTP_PORT=587
SMTP_USER=your@email.com
SMTP_PASSWORD=your_password
SMTP_FROM_NAME=Your Name
# Inbound mail — required for reply detection / follow-up handoff
IMAP_HOST=imap.yourwebmail.com
IMAP_PORT=993
IMAP_USER=your@email.com
IMAP_PASSWORD=your_password
# Admin bootstrap — this account is promoted to admin on startup
ADMIN_EMAIL=admin@yourdomain.com
ADMIN_PASSWORD=change-me
```

5. Set up the database:
```bash
psql -U postgres -c "CREATE DATABASE s8_outreach;"
psql -U postgres -d s8_outreach -f schema.sql
# For an existing database created before this rework, also run:
psql -U postgres -d s8_outreach -f migrations/001_rework.sql
```

> **First login:** open the frontend and use **Create account** — the first account
> created (or the `ADMIN_EMAIL`/`ADMIN_PASSWORD` pair) becomes the admin. Only an
> admin can create, start, pause, stop or delete projects. All API routes require a
> bearer token; the frontend handles this automatically after login.

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Create environment file:
```bash
echo "VITE_API_URL=http://localhost:8000" > .env
```

## Running the Application

### Start Backend Services

1. Start Redis server:
```bash
redis-server
```

2. Start the FastAPI backend:
```bash
cd backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

3. Start Celery worker (in a new terminal):
```bash
cd backend
celery -A app.core.celery_app worker --loglevel=info
```

4. Start Celery beat scheduler (in a new terminal):
```bash
cd backend
celery -A app.core.celery_app beat --loglevel=info
```

### Start Frontend

```bash
cd frontend
npm run dev
```

The frontend will be available at `http://localhost:3000`

## API Endpoints

### Projects
- `POST /api/projects` - Create new project
- `GET /api/projects` - List all projects
- `GET /api/projects/{id}` - Get project details
- `PUT /api/projects/{id}` - Update project
- `POST /api/projects/{id}/start` - Start project
- `POST /api/projects/{id}/pause` - Pause project
- `POST /api/projects/{id}/stop` - Stop project
- `DELETE /api/projects/{id}` - Delete project

### Metrics
- `GET /api/projects/{id}/metrics` - Project metrics
- `GET /api/projects/{id}/metrics/by-source` - Source attribution (CRITICAL)
- `GET /api/projects/{id}/metrics/timeline` - Timeline data
- `GET /api/dashboard` - Global dashboard

### Replies
- `GET /api/replies/project/{id}` - List replies for project
- `GET /api/replies/project/{id}/untagged` - Get untagged replies
- `PUT /api/replies/{id}` - Update reply (tag, respond)

## Database Schema

The database includes the following tables:
- `projects` - Marketing campaigns
- `leads` - Scraped leads with source attribution
- `email_logs` - Email tracking with source type (CRITICAL for attribution)
- `replies` - Lead replies
- `suppression_list` - Global unsubscribe list
- `error_logs` - Error tracking

## Compliance Features

- **CAN-SPAM Compliance**:
  - One-click unsubscribe in every email
  - Physical mailing address in footer
  - Clear sender identity

- **GDPR Compliance**:
  - Global suppression list
  - Data deletion capability
  - Consent tracking

- **Email Throttling**:
  - 200-390 emails/day over 12 hours
  - Randomized sending intervals
  - Auto-pause on high bounce rate (>5%)

## Source Attribution

The system tracks where each lead came from and which sources generate the best conversions:

- **Source Types**: LinkedIn, Reddit, BiggerPockets, YouTube, Facebook, Google Maps, etc.
- **Tracking**: Every email click is traceable back to the original source
- **Metrics**: Open rate, click rate, and conversion rate by source

## Email Sequences

The system uses a 6-email sequence, driven automatically by the Celery beat
scheduler (no manual triggering needed once a project is `active`):
1. **Day 0**: Personalized intro with soft CTA
2. **Day 3**: Value email - ROI math
3. **Day 6**: Objection handler - safety concerns
4. **Day 10**: Social proof - student success
5. **Day 14**: Urgency - cohort closing
6. **Day 21**: Breakup email

Timing is measured from each lead's previous send. A lead is removed from the
sequence automatically when they **reply** (moved to the manual follow-up queue),
**unsubscribe**, **bounce**, or **convert** (via the `/webhooks/purchase` webhook).

### How the automation runs

The Celery beat schedule (`app/tasks.py`) drives everything on a loop:
- **Send** — every 15 min, each active project sends only its *due* slice, sized to
  spread `daily_email_volume` evenly across the sending window (respects the daily
  cap, sending window, suppression list, and auto-pauses at the bounce threshold).
- **Scrape** — every 6 hours for active email projects.
- **Replies** — IMAP inbox polled every 10 min; matched replies are recorded and the
  lead is handed to manual follow-up.
- **Stats** — rolled up every 30 min for the dashboards.
- **Video** — the faceless-video pipeline + feedback loop run nightly for video/hybrid projects.

## Development

### Running Tests

```bash
cd backend
pytest
```

### Code Structure

```
backend/
├── app/
│   ├── api/          # API endpoints
│   ├── core/         # Configuration, database, Celery
│   ├── models/       # Pydantic models
│   ├── services/     # Business logic
│   └── tasks/        # Celery tasks
├── schema.sql        # Database schema
├── requirements.txt  # Python dependencies
└── main.py          # FastAPI application

frontend/
├── src/
│   ├── components/   # React components
│   ├── pages/       # Page components
│   ├── services/    # API client
│   └── utils/       # Utilities
├── package.json     # Node dependencies
└── vite.config.js   # Vite configuration
```

## Deployment

### Pre-Deployment Checklist
- [ ] Set up production PostgreSQL database
- [ ] Set up production Redis server
- [ ] Configure production environment variables
- [ ] Set up webmail SMTP credentials
- [ ] Obtain one LLM key (Claude/OpenAI) and stand up self-hosted Reacher + Postiz
- [ ] Configure DNS records (SPF, DKIM, DMARC)
- [ ] Implement email warm-up protocol

### Deployment Steps
1. Deploy backend to VPS (DigitalOcean/Hetzner)
2. Deploy frontend to VPS/CDN
3. Set up Celery worker processes
4. Set up Celery beat scheduler
5. Configure SSL certificates
6. Set up monitoring (Sentry)
7. Configure backup strategy

## Security Considerations

- All API keys in environment variables (never in code)
- Database encryption at rest
- HTTPS only for all endpoints
- Rate limiting on public API endpoints
- Input validation on all user inputs
- SQL injection prevention (parameterized queries)
- Regular security audits

## Monitoring

Monitor these metrics:
- Email delivery rate (>95% target)
- Open rate (>20% target)
- Click rate (>5% target)
- Bounce rate (<5% threshold)
- Conversion rate (>2% target)
- API error rates
- Domain reputation score

## Troubleshooting

### Database Connection Issues
- Verify PostgreSQL is running
- Check DATABASE_URL in .env
- Ensure database exists

### Redis Connection Issues
- Verify Redis is running
- Check REDIS_URL in .env

### Email Sending Issues
- Verify SMTP credentials is correct
- Check email warm-up status
- Review bounce rate metrics

## License

Proprietary - All rights reserved

## Support

For issues or questions, contact the development team.
