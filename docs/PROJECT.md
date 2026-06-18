# PROJECT — Scope, Goals, Status

> Owns scope/status/stakeholders.

**Current Version:** `0.2.0` · **Last Release:** `0.1.0` · **Iteration:** `ITER-002` · **Phase (Roadmap):** Scale · **Current Phase:** P5 — Scale (entered 2026-06-17; FE3 exit gate passed — phase-gatekeeper ADVANCE; P5 step catalog forged 2026-06-18, money-core-first per ADR-0038; current step P5.H1)

## Goal

Build the most powerful personal Indian F&O intelligence terminal for the founder. Then monetize it
as a subscription product (Rs 499–999/month) while the founder uses the full god-tier version free.
The public product is the commercialization of something built for personal use first — not the
other way around. The founder (solo developer) is the primary user, tester, and beneficiary.

Success means: the founder receives 10+ actionable signals per day on personal WhatsApp/Telegram
before the PAID phase launches. 100 paid subscribers within 60 days of PAID launch.

## In scope

- All 25 signal types (OI_SPIKE through YOUTUBE_SENTIMENT — see CLAUDE.md for full list)
- Jugaad stack: 7 broker APIs simultaneously (Kite + Upstox + Dhan + Fyers + Angel One + Shoonya + Alice Blue), NSE hidden
  JSON APIs, BSE hidden APIs, YouTube transcript intelligence, Telegram public channel monitoring, Reddit/Twitter
  sentiment, alternative macro data (POSOCO, IMD, MarineTraffic, NPCI UPI), MCX commodity F&O data
- Three-tier delivery: Tier 0 (Founder god-mode), Tier 1 (Public Paid, Rs 499–999/month),
  Tier 2 (Public Free Trial, 7 days only then hard paywall)
- Founder CLI terminal — live dashboard, personal WhatsApp bot, personal Telegram bot, desktop
  notifications, zero restrictions, zero delays
- AI narrative enrichment: Ollama + Qwen2.5 (self-hosted, non-blocking, SEBI-safe descriptive only)
- Email delivery: Listmonk (self-hosted), primary channel for Tier 1 and Tier 2
- Subscription billing: Razorpay (Tier 1 only)
- Indian F&O instruments: NSE Nifty 50, Bank Nifty, Nifty Fin Service, Nifty Midcap, stock F&O
- Weekly expiry: Bank Nifty (Thursday), Nifty (Thursday) — same-week expiry = 0DTE equivalent
- Production backtest engine + FnoCostModel (India F&O all-in costs) + paper-trade simulation
- Multi-broker manual-confirm execution hand-off (founder-only, NEVER auto-submits — ADR-0034)
- Confidence calibration engine (internal only, thresholds only, never surfaces — ADR-0037)
- Multi-provider AI narrative backends (stub/ollama/anthropic switchable registry — ADR-0035)
- Backend observability: structlog + Prometheus + OpenTelemetry tracing, OSS self-hosted — ADR-0036
- Founder god-mode cockpit web UI (P5.5–10, ADR-0029)

## Out of scope

Trade execution, investment advice, portfolio management, non-Indian markets at launch,
equities/crypto flow at launch, frontend (Part 2 only after PAID backend complete).

## Status

**Scale (P5)** — all of Part 1 Backend (P0→TRIAL) and Part 2 Frontend (FE1–FE3) are build-complete. Now in the
operational/scale phase (entered 2026-06-17; FE3 exit gate passed, phase-gatekeeper ADVANCE). P5 step catalog
forged 2026-06-18, upgraded to production grade (ADR-0038 — money-core-first execution order). Current step:
**P5.H1** (compliance-critical hardening). Production capabilities added: production backtest + FnoCostModel
(P5.G1), multi-broker manual-confirm hand-off (P5.G2, ADR-0034), god-mode access (P5.G6), confidence calibration
(P5.G5, ADR-0037), multi-provider AI narrative backends (P5.G3, ADR-0035), backend observability (P5.G4, ADR-0036),
caching/perf hardening (P5.G7). Landed: versioned `thresholds.toml` + BUG-24/BUG-25 fixed (commit 38d04b8). See
[FLOW.md](./FLOW.md) for the current position and [PLAYBOOK.md](./PLAYBOOK.md) for the step detail.

## Success criteria

| Milestone | Target |
|---|---|
| Founder receives live WhatsApp signals | By end of FOUNDER phase |
| 10+ actionable signals/day to founder terminal | Before PAID launch |
| EOD email digest running for Tier 2 | By end of TRIAL phase |
| 100 paid subscribers (Tier 1) | Within 60 days of PAID launch |
| Founder terminal latency | < 500ms for real-time signals |
| Alert delivery uptime | > 99.5% |
| Churn (Tier 1) | < 10%/month |
| Break-even revenue | ~100–150 paid subscribers |

## Stakeholders

| Role | Person/System |
|---|---|
| Founder / Solo Developer / Primary User | IP80808080 |
| Primary Data Source | NSE (Bhavcopy, option chain, bulk/block deals, hidden JSON APIs) |
| Live Broker API (primary) | Zerodha Kite Connect (WebSocket + REST) |
| Live Broker APIs (jugaad failover) | Upstox API v2, Dhan API, Fyers API, Angel One SmartAPI, Shoonya API, Alice Blue ANT API |
| Regulator | SEBI |
| Email Delivery | Listmonk (self-hosted) |
| Billing | Razorpay (Tier 1) |
| AI Runtime | Ollama + Qwen2.5 (self-hosted) |

## Data Sources

| Source | Type | Cost | Tier |
|---|---|---|---|
| Zerodha Kite Connect API | Live WebSocket + REST | Free (Zerodha account) | All |
| Upstox / Dhan / Fyers / Angel One / Shoonya / Alice Blue APIs | Live WebSocket + REST | Free (free-tier accounts) | Tier 0 |
| NSE hidden JSON APIs | Real-time (option chain, PCR, FII/DII, VIX, allIndices) | Free (session cookie) | All |
| BSE hidden JSON APIs | Real-time (bulk/block deals, insider data, corporate announcements) | Free (session cookie) | All |
| MCX API / MCX Bhavcopy | Commodity F&O (gold, silver, crude, natural gas) | Free (MCX public data) | Tier 0 |
| NSE Bhavcopy | EOD CSV | Free (public domain) | All |
| NSE/BSE Bulk & Block Deals | Public download | Free | All |
| BSE Insider Trading / SEBI Disclosures | Public download | Free | Tier 0 + 1 |
| RBI DBIE, India VIX, SEBI FPI stats | Macro | Free | Tier 0 + 1 |
| yfinance .NS/.BO, NSEpy | Historical | Free | All |
| NSE Corporate Announcements, MCA | Corporate | Free | Tier 0 + 1 |
| YouTube transcript API (ET Now, Zee Business, CNBC-TV18) | News intelligence | Free (MIT library) | Tier 0 |
| Telegram public channels (Telethon) | News + operator signals | Free (Telegram API credentials) | Tier 0 |
| Reddit r/IndianStreetBets, r/DalalStreetTalks | Sentiment | Free (PRAW 100 req/min) | Tier 0 |
| Twitter/X (key FinTwit accounts) | Sentiment | Free tier (1500 tweets/month) | Tier 0 |
| Alpha Vantage / Twelve Data / Finnhub (multi-key) | Supplemental | Free (multi-account stacking) | Tier 0 |
| POSOCO, IMD, MarineTraffic, FlightRadar24 | Alternative macro | Free | Tier 0 |
| NPCI UPI data, gem.gov.in tenders | Fintech + infra proxies | Free | Tier 0 |
| Screener.in, Trendlyne | Fundamentals | Free tier | Tier 0 |

## Instruments

- NSE F&O: Nifty 50, Bank Nifty, Nifty Fin Service, Nifty Midcap, stock F&O
- MCX Commodity F&O: Gold, Silver, Crude Oil, Natural Gas (Tier 0 only)
- Weekly expiry: Bank Nifty (Thursday), Nifty (Thursday)
- Tier 2 instruments: Nifty 50 + Bank Nifty only (funnel simplicity)

## Compliance (SEBI)

- SEBI (Investment Advisers) Regulations 2013 — data/research product, NOT investment adviser
- SEBI (Research Analysts) Regulations 2014 — data narratives, NOT research reports
- AI narratives: descriptive only, never directive (B-AI-1, SEBI-framed)
- No redistribution license required for NSE Bhavcopy (public domain)
- Broker API (Kite): commercial use allowed per Zerodha ToS for subscribers
- Append-only compliance tables: required for audit trail (B-CMP-2, B-CMP-3)

## Competitive Landscape

| Product | Price | Weakness we exploit |
|---|---|---|
| Sensibull | Rs 499/mo | No EOD-level unusual OI alerts on free tier; no bulk/block |
| Opstra | Free / Rs 999/mo | Cluttered UX; no email digest; no FII/DII signals |
| Quantsapp | Rs 999/mo | No bulk/block deal integration; no YouTube intelligence |
| Chartink | Free / paid | Screener-focused, not flow-focused; no OI signals |

Our edge: Founder uses the tool personally at full power — dogfooding builds the best product.
Public gets a filtered, delayed subset. The best Indian F&O intelligence product in existence.

## Delivery Priority (Founder)

1. Personal WhatsApp bot (Tier 0 primary) — highest urgency signals
2. Live CLI terminal dashboard (Tier 0 always-on) — all 25 signals real-time
3. Personal Telegram bot (Tier 0 secondary)
4. Desktop notifications (Tier 0 backup)

## Delivery Priority (Public)

1. Email digest — Listmonk self-hosted (Tier 1 and Tier 2)
2. Telegram channel (Tier 1 upgrade)
3. Discord (Tier 1 optional)
4. Web/API — frontend Part 2 (after backend complete)

## Three-Tier Signal Matrix

| Signal | Tier 0 (Founder) | Tier 1 (Paid) | Tier 2 (Trial) |
|---|---|---|---|
| All 25 signal types | Yes | Core signals (1–18) | Top 3/day, EOD |
| Real-time (< 500ms) | Yes | 15-min delay | EOD (6pm IST) |
| Instruments | All NSE F&O | All NSE F&O | Nifty + BankNifty only |
| Custom filters | Unlimited | Limited | None |
| WhatsApp | Yes | No | No |
| Telegram bot | Personal | Channel broadcast | No |
| CLI terminal | Yes | No | No |
| Duration | Permanent | Monthly subscription | 7 days, then hard paywall |
