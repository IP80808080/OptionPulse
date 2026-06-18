# CLAUDE.md — OptionPulse Agent Operating Manual

> The operating manual for any AI agent (or developer) working in this repo. Read this first.

OptionPulse is an **Indian F&O intelligence product built primarily for the solo developer/founder.**
The public product is secondary. It ingests NSE/BSE options and futures data (Nifty 50, Bank Nifty,
Nifty Fin Service, Nifty Midcap, stock F&O), classifies order flow across 25 signal types, enriches
it with context and a **descriptive-only** AI narrative, and delivers alerts via WhatsApp, Telegram,
Discord, email, and a live CLI terminal. Bulk/Block deal alerts replace dark-pool prints. Weekly
expiry options (Bank Nifty / Nifty every Thursday) replace 0DTE. We **do not trade**.
Revenue is subscription from the public. The founder uses the full system at zero cost (he owns
the code).

## The Four Brains (don't conflate them)

| Brain | File | Axis |
|---|---|---|
| **FLOW** | `docs/FLOW.md` | *when / sequence* — the one file you talk to |
| **CONTROLLER** | `docs/CONTROLLER.md` | *consistency* — keeps all docs in sync |
| **BOUNDARIES** | `docs/BOUNDARIES.md` | *limits* — the enforceable constitution |
| **PLAYBOOK** | `docs/PLAYBOOK.md` | *concrete steps* — drives `/flow next` |

You talk to **FLOW**. FLOW checks **BOUNDARIES**, does the work, triggers **CONTROLLER** to sync docs.

## Hard guardrails (never break)

1. **Descriptive, never directive (B-AI-1).** AI narratives describe what happened — never predict,
   never advise. No "bullish/bearish/smart money/target/should." A deterministic filter enforces this.
   SEBI (Research Analysts) Regulations 2014 and SEBI (Investment Advisers) Regulations 2013 require
   we remain a data/research product, not an adviser. This rule is legal, not optional.
2. **Verify ToS before redistributing data (B-DATA-1).** Confirm Zerodha Kite Connect ToS, NSE
   data-usage terms, and Upstox/Dhan/Fyers/Angel One/Shoonya/Alice Blue API terms before any redistribution or
   commercial delivery of live data. NSE Bhavcopy is public domain; broker WebSocket data has
   per-subscriber constraints. When in doubt, use EOD/Bhavcopy only until confirmed.
3. **Append-only compliance tables (B-CMP-2).** Never UPDATE/DELETE/TRUNCATE `status_attestations`
   or `audit_log`. Correct forward.
4. **Subscriber-status gating (B-CMP-3).** Classify every user (Tier 0 / Tier 1 / Tier 2); gate
   real-time data and custom filters at the access layer. Tier 2 (Free Trial) receives EOD signals
   only and expires after 7 days with a hard paywall.
5. **No standing credentials (B-SEC-1).** Secrets (broker API keys, DB passwords, SMTP credentials)
   come from a secret manager, never hardcoded or echoed.
6. **ADRs are immutable.** Supersede an Accepted ADR; never edit its body.
7. **No `--no-verify`, no force-push, no `git add .`** — stage specific files only.
8. **No frontend work until PAID phase exit gate (B-PLAN-1).** Part 2 (FE1/FE2/FE3) starts ONLY
   after the PAID phase backend is complete and the exit gate is passed. Do not scaffold, stub, or
   commit any frontend code before that gate.

## Tier system (build for all three, founder first)

| Tier | Who | Data | Delay | Duration |
|---|---|---|---|---|
| **Tier 0 — FOUNDER** | Solo developer (you) | All 25 signals, all 7 broker APIs, NSE/BSE hidden JSON, MCX commodity F&O, YouTube, Telegram, alt data | < 500ms real-time | Permanent, free (you own the code) |
| **Tier 1 — PUBLIC PAID** | Paying subscribers | Core signals, Kite only, email + Telegram channel | 15-minute delay on options data | ₹499–999/month |
| **Tier 2 — PUBLIC FREE TRIAL** | Funnel traffic | EOD signals only (Bhavcopy 6pm IST), Nifty 50 + BankNifty only, top 3 signals/day, email digest only | EOD only | 7 days, then hard paywall |

## Plan structure (for orientation)

**PART 1 — BACKEND** (current focus):

| Phase | Description |
|---|---|
| P0 | Foundation & Jugaad Stack — 7-broker APIs, NSE/BSE hidden JSON, MCX commodity F&O, YouTube, Telegram, alt data sources |
| P1 | Ingestion & Classifier — all 25 signal types, Indian F&O, OI, GEX, Bulk/Block |
| P2 | Enrichment & AI — India VIX, FII/DII flow, IV percentile, SEBI-framed narrative (Ollama + Qwen2.5) |
| P3 | Delivery & Billing — 3-tier alert routing, WhatsApp, Telegram bot, email, CLI terminal |
| FOUNDER | Founder terminal — personal god-mode CLI, WhatsApp bot, all 25 signals live, zero restrictions |
| PAID | Public Paid Tier launch — Tier 1 routing, billing (Razorpay), 15-min delay gate |
| TRIAL | Public Free Trial launch — Tier 2 routing, 7-day hard paywall, conversion funnel |

**PART 2 — FRONTEND** (B-PLAN-1 gate UNLOCKED 2026-06-16; backend P0→TRIAL build-complete):
FE1 Web Dashboard (Next.js App Router, `web/`, Node toolchain, BFF SSO, SSE signal feed — ADR-0025) · FE2 PDF Report Generation · FE3 Alert Management UI

Frontend CI: `.gitea/workflows/frontend.yml` (landed FE1.3) — `npm ci` → lint → typecheck → `next build` → unit tests. Scoped to `web/` via path filters. Runs independently from Python/Rust jobs. Gitea Actions only — never `.github/workflows`. **Node toolchain:** the act-runner image is `node:20-bullseye` (Node 20, no bootstrap); the `web/` app is Next.js **16** (App Router) + React 19 + TypeScript 5 + **ESLint 9 flat config** (`web/eslint.config.mjs` — eslint-config-next@16 ships native flat entrypoints; no `.eslintrc`) + **vitest** (the B-AI-1 frontend copy gate runs here). `web/lib/advice_copy_check.ts` is the browser-side descriptive-only gate; no client-side secrets (B-SEC-1).

## Data sources (jugaad stack — all free)

| Source | Use | Tier |
|---|---|---|
| Zerodha Kite Connect (WebSocket + REST) | Primary live F&O feed, 3000 instruments | All |
| Upstox API v2 | Failover #1, 200 instruments/connection | Tier 0 |
| Dhan API | Failover #2, 24h JWT (headless TOTP refresh; static IP from Jan 2026) | Tier 0 |
| Fyers API | Failover #3 | Tier 0 |
| Angel One SmartAPI | Failover #4 | Tier 0 |
| Shoonya (Finvasia) | Failover #5, zero brokerage on F&O, unlimited WebSocket instruments | Tier 0 |
| Alice Blue ANT API | Failover #6, unlimited WebSocket instruments, reliable backup | Tier 0 |
| MCX Commodity F&O (via broker APIs) | Crude oil, gold, silver, natural gas futures — via Kite/Shoonya MCX segment | Tier 0 |
| BSE Hidden JSON APIs | BSE equivalent of NSE hidden APIs — bulk deals, insider data, corporate announcements | Tier 0 |
| NSE hidden JSON APIs (option chain, PCR, FII/DII, VIX, allIndices, marketStatus) | Real-time index data, no auth (session cookie + User-Agent), 1 req/3 min per endpoint | All |
| NSE Bhavcopy (daily CSV) | EOD price, OI, volume, delivery % | All |
| NSE / BSE Bulk & Block Deals | Public download, free | All |
| BSE insider reports, SEBI disclosures | Insider trading digest | Tier 0 + 1 |
| RBI DBIE, India VIX (NSE), SEBI FPI stats | Macro context | Tier 0 + 1 |
| yfinance .NS / .BO, NSEpy, NsePython | Historical data | All |
| NSE corporate announcements, MCA master data | Corporate events | Tier 0 + 1 |
| YouTube transcript API (ET Now, Zee Business, CNBC-TV18) | News intelligence, ticker mentions, analyst calls | Tier 0 |
| Telegram public channel monitoring (Telethon) | Operator pattern detection, news | Tier 0 |
| Reddit r/IndianStreetBets (2.2M), r/DalalStreetTalks (800K) | Sentiment | Tier 0 |
| Twitter/X free API — key Indian FinTwit influencers | Sentiment | Tier 0 |
| Alpha Vantage / Twelve Data / Finnhub (multi-key stacking) | Supplemental data, 3 keys each = 3× rate limit | Tier 0 |
| POSOCO (power.gov.in), IMD monsoon, MarineTraffic, FlightRadar24 | Alternative macro proxies | Tier 0 |
| NPCI UPI data, gem.gov.in tenders | Fintech + infra signals | Tier 0 |
| Screener.in, Trendlyne (free tier) | Fundamentals | Tier 0 |

No paid vendor required. Seven broker accounts (Zerodha, Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue) are the only ongoing dependencies.

## All 25 signal types

| # | Signal | Description |
|---|---|---|
| 1 | OI_SPIKE | OI addition > 5x 5-day average for specific strike |
| 2 | OI_VELOCITY | OI adding at > 1L contracts/minute (urgent) |
| 3 | OI_DRAIN | OI falling rapidly — position unwinding = reversal signal |
| 4 | PCR_EXTREME | Put/Call Ratio < 0.5 (extreme call-heavy) or > 1.5 (extreme put-heavy) |
| 5 | PCR_TREND | PCR moving from neutral to extreme in < 30 minutes |
| 6 | SWEEP | Rapid consecutive fills across multiple strikes in same expiry (aggressive buyer) |
| 7 | BLOCK_DEAL | Large trade in block window (8:45–9:00 AM), lot-normalized |
| 8 | BULK_DEAL | > 0.5% of shares traded in single transaction (NSE/BSE published) |
| 9 | GEX_FLIP | Gamma Exposure crosses zero — market regime change |
| 10 | GEX_EXTREME | GEX at 52-week extreme (positive = suppressed vol, negative = explosive) |
| 11 | MAX_PAIN_DIVERGENCE | Nifty/BankNifty > 200 pts from max pain (gravitational pull expected) |
| 12 | INDIA_VIX_SPIKE | VIX rises > 10% in 15 minutes |
| 13 | INDIA_VIX_THRESHOLD | VIX crosses 15/20/25 (regime thresholds) |
| 14 | IV_PERCENTILE_EXTREME | IV rank > 80% or < 20% for index options |
| 15 | PUT_WRITING | PE OI adding + PE premium rising = strong support being written |
| 16 | CALL_WRITING | CE OI adding + CE premium rising = strong resistance being sold |
| 17 | SHORT_COVER | OI falling + price rising = shorts covering (bullish) |
| 18 | LONG_UNWIND | OI falling + price falling = longs exiting (bearish) |
| 19 | FII_CAPITULATION | FII net sell > Rs 3000Cr in a single day |
| 20 | FII_ACCUMULATION | FII net buy > Rs 2000Cr on a down day |
| 21 | INSIDER_BUY | Director/promoter buys own stock (from BSE disclosures) |
| 22 | DELIVERY_SPIKE | Delivery % > 2x 30-day average (institutional accumulation) |
| 23 | SECTOR_ROTATION | FII selling one sector while buying another |
| 24 | EXPIRY_SETUP | Wednesday night BankNifty / Thursday Nifty pre-expiry positioning signal |
| 25 | YOUTUBE_SENTIMENT | ET Now / Zee Business analyst mentioning specific stock + catalysts |

Signals 1–18 are delivered to Tier 1 (core subset). All 25 to Tier 0. Tier 2 gets top 3 EOD only.

## Conventions

- **Contracts/schema first.** Change the schema or proto, regenerate; never hand-edit generated code.
- **One commit per PLAYBOOK step.** Use the step's commit template. Co-author trailer allowed.
- **Docs are operational.** A change that alters scope/decision/feature/release MUST sync the docs
  the CONTROLLER matrix names. Run `/doctor` (INV-1..INV-12) before pushing — `push-preflight` will
  block you otherwise.
- **When unsure about a boundary,** invoke `boundary-guardian`. **Before a migration,** invoke
  `migration-reviewer`. **Before launch / monthly,** run `/compliance`.
- **Definition of Done = ships a user manual (ADR-0033).** A project/phase is not "done" until
  `docs/USER_MANUAL.md` exists and is current — the how-to-use reference for every surface (web UI,
  `op` CLI, `op term`, `op jugaad`), distinct from setup (`TUTORIAL.md`) and ops (`RUNBOOK.md`).
  Generate/refresh it with the portable `/usage-manual` skill; keep it descriptive-only (B-AI-1).

## Daily commands

`FLOW: status` · `FLOW: next` · `/doctor` · `/sync` · `/adr <title>` · `/problem <Sev> <desc>` · `/compliance`

## Power commands

| Command | When to use |
|---|---|
| `/flow-begin <new plan>` | Complete plan overhaul — new direction, rewrite PLAYBOOK, write ADR, reset position |
| `/flow-check [problem]` | Something is broken — self-healing loop that runs until green, logs to PROBLEM_LOG if stuck |
| `/flow-sweep [focus]` | 6-dimension parallel health audit: security · compliance · docs · arch · CI · quality |
| `/flow-forge <feature desc>` | Plain-English → ADR + PLAYBOOK steps + migration stubs + test skeletons, ready for `/flow next` |
| `/jugaad` | Check jugaad stack status — which broker APIs are live, NSE cookie freshness, YouTube/Telegram feed health |
