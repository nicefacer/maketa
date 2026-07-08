# Niche Playbooks

Ready-to-run config + go-to-market plans for the three launch niches. Each `*.json`
preloads a project with its **discovery prompt** and its **tailored 6-email sequence**;
the video **hooks** are also mirrored in `video_engine/config/niches.yaml` so the
script generator uses them automatically.

## Load them

```bash
cd backend
python scripts/seed_playbooks.py --created-by you@email.com \
    --physical-address "123 Main St, Suite 100, City, ST 12345"
# or a single one:
python scripts/seed_playbooks.py --created-by you@email.com --only crypto_data
```

Sources default to **prompt-driven US discovery** (no URLs). To bias discovery toward
each niche's best sources, copy the playbook's `us_domain_allowlist` into
`backend/.env` as `US_DOMAIN_ALLOWLIST=...`.

> **US-only note:** `DISCOVERY_US_ONLY` is on by default, and the built-in allowlist is
> US-only. Crypto job boards / analytics sites are **global**, so they are *not* built in
> — to include them for the crypto niche, add `crypto_data.json`'s `us_domain_allowlist`
> to `US_DOMAIN_ALLOWLIST`. If you also set `GOOGLE_PLACES_API_KEY`, discovery adds real
> US business websites via the Google Places official API.

---

## 1. `crypto_data.json` — Blockchain data-analysis contracts (fastest to cash)

**Buyer:** funded token projects, DeFi protocols, funds, and any team hiring data/
analytics roles (hiring == budget + need).

**Where discovery looks:** crypto job boards (cryptocurrencyjobs.co, web3.career,
cryptojobslist.com, remote3.co, wellfound), funding/analytics sources (defillama,
cryptorank, messari, dune). *Pitch: "augment/outsource this instead."*

**Video angle:** on-chain stories — "This wallet moved $2M before the dump," "Where
protocol X's treasury actually sits." Founder pain: *"Your investors keep asking for
metrics you can't produce."* CTA: free mini-audit.

**30-day sprint to a contract:**
- **Wk 1:** Pick ONE sub-niche (e.g. "on-chain treasury & token analytics for post-raise projects"). Build 2 public Dune dashboards. One-page offer + Calendly.
- **Wk 2:** Ship 5–7 short on-chain-breakdown videos → X, Farcaster, LinkedIn, Shorts/TikTok.
- **Wk 2–3:** 20–30 hyper-personalized outreaches — reference a **real on-chain insight about their project** (the app scrapes + personalizes; the substance is your data, not fluff). Email + Twitter DM.
- **Wk 4:** Don't sell a big contract — sell a **$1–3k paid pilot** ("2-week analytics sprint"). Land 1–2 pilots → convert to retainer.

---

## 2. `section8.json` — Section 8 landlord cohort (first 10 students)

Perfect fit for the faceless video engine; getting the first 10 is a funnel problem,
not a traffic problem.

**Where they are (US, high intent):**
- Reddit: r/realestateinvesting, r/Landlord, r/Section8, r/realestate
- Facebook Groups: "Section 8 Landlords," "Real Estate Investing for Beginners" — active + warm
- BiggerPockets forums; Meetup.com / local REIA groups
- TikTok/IG/YouTube Shorts: #section8 #passiveincome

**Video → funnel:** myth-busting ("Section 8 pays slow? Here's the real timeline"),
guaranteed-rent math, tenant screening, the 3 rookie mistakes. Every CTA → free
**"Section 8 Starter Kit"** (lead magnet) → email capture → the 6-email sequence.

**Get the first 10 proactively:**
1. **Pre-sell before you build** — founding-cohort price ($497 vs $997) for the first 10, in exchange for testimonials + feedback. Sell the outcome, not the curriculum.
2. **Run a free live workshop / 5-day challenge** — videos drive signups → run it live → pitch the cohort at the end. Converts 10–20× better than cold email.
3. **Be genuinely helpful in 3–5 communities daily** — answer questions in FB groups/Reddit/BP → DM the engaged ones → invite to the workshop. Warm > cold.
4. **1:1 the warm hand-raisers** — anyone who comments/DMs gets a personal reply, not a blast.

**30-day plan:** Wk1 lead magnet + landing + email sequence + queue 10 shorts. Wk2–3 post daily + engage in communities + collect emails. Wk3 run the free workshop. Wk4 open founding cohort at the discount to the warm list. 10 students out of a few hundred engaged leads is very achievable.

> Keep earnings claims truthful (no guarantees) — FTC rules on training-program income claims are real.

---

## 3. `news.json` — AI × Crypto × Blockchain × TradFi news (users + funding)

The video engine's home turf and the long-term asset that makes fundraising possible.

**Growth loop:** daily faceless shorts on breaking news → **newsletter** (owned audience)
→ platform DAU. The newsletter is what investors value — a retention layer you own.

**Execution:**
- **Format + speed win.** "3 things in crypto today, in 30 seconds." Be first on stories, explain the jargon, own a recognizable format. Faceless + AI lets you out-publish every human competitor — that's the moat.
- **Distribute everywhere:** TikTok, YT Shorts, IG Reels, X, Farcaster, LinkedIn. Trend discovery already sources this.
- **Convergence angle** (AI × crypto × TradFi) is timely and underserved — that's the differentiator vs generic crypto news.

**Raising:** investors fund traction, not decks. 30 days = nail a daily cadence across
4 platforms + launch the newsletter. 90 days = a clean growth curve to pitch pre-seed,
ecosystem grants, or audience crowdfunding (Wefunder/Republic). Keep any token angle
on ice until you have counsel.

---

## Sequencing (solo operator)

1. **Crypto data (services) = cash flow now** — funds everything within 30–45 days. Start here.
2. **News = build in parallel, low daily effort** — the video engine runs semi-autonomously; the audience compounds and later feeds the cohort and the raise.
3. **Section 8 cohort = once you have video reps + an email list** — the workshop funnel needs that audience to feed it.

The through-line for all three: **discover audience → faceless video to attract →
capture email → nurture → convert.** The app runs that loop; the human wins come from
proof (dashboards, workshops) + warm outreach, with cold-scrape as support, not the star.
