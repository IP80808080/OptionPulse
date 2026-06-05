# BLUEPRINT — The Constitution / Vision (Full)

> Owns the vision and rationale. BOUNDARIES is the distilled, enforceable subset.
> When they conflict, BLUEPRINT and BOUNDARIES govern.

## Vision

The most powerful personal Indian F&O intelligence system — built for the founder first, monetized
for the public second. 25 signal types. Zero data cost. Full god-tier for Rs 0 (because you own
the code). The public product is a filtered, delayed, monetized subset of the tool the founder
uses every trading day at full power.

This is not a startup-style "build for users" product. It is a craftsman's tool that happens to
be commercially viable. The founder is user #0. Everything is optimized for the founder's trading
intelligence first. Public subscribers fund the infrastructure.

## Strategy

**Free data through the jugaad stack.** Seven broker accounts (Zerodha + Upstox + Dhan + Fyers +
Angel One + Shoonya + Alice Blue), each with a free API tier, combined = 20+ API calls/second with full redundancy.
NSE hidden JSON APIs (option chain, PCR, FII/DII, allIndices, marketStatus) are publicly
accessible — no auth beyond a session cookie and proper headers. YouTube's transcript API delivers
real-time news intelligence from ET Now / Zee Business / CNBC-TV18 at zero cost. Telegram public
channel monitoring (Telethon) provides operator-pattern detection legally. Alternative macro data
(POSOCO power generation, IMD monsoon, NPCI UPI, government tenders) costs nothing.
Multi-account free-tier stacking on Alpha Vantage / Twelve Data / Finnhub triples effective rate
limits legally (free tier is per account, not per person).

**Public product uses a subset.** The Tier 1 (Paid) product is Kite-only, 15-minute delayed
options data, core signals (OI, PCR, bulk/block, VIX, FII/DII), email + Telegram channel.
Powerful enough to beat Sensibull/Opstra's paid tiers. Restrained enough to stay within broker
ToS for commercial redistribution.

**Tier 2 (Free Trial) is a funnel, not a product.** 7 days. EOD only. Nifty + BankNifty only.
Top 3 signals/day. Email only. Hard paywall at day 8. Purpose: convert traffic to Tier 1.
There is no permanent free tier for the public.

## Tiers

### Tier 0 — FOUNDER (God Mode)

The real product. Built first. Used daily.

- Real-time everything (< 500ms latency via combined jugaad WebSocket stack)
- All 7 broker APIs simultaneously — Kite (primary), Upstox (failover #1), Dhan (failover #2),
  Fyers (failover #3), Angel One (failover #4), Shoonya (failover #5), Alice Blue (failover #6).
  Combined effective throughput: 20+ calls/second.
- NSE hidden JSON APIs for option chain, PCR, FII/DII, India VIX, market status — polled every
  3 minutes per endpoint (rate-polite, avoids IP block)
- YouTube transcript intelligence: ET Now, Zee Business, CNBC-TV18 latest videos parsed for
  ticker mentions, analyst calls, "results better than expected" patterns
- Telegram public channel monitoring (Telethon): Indian financial news channels, pump-and-dump
  pattern detection, operator accumulation signals
- Reddit r/IndianStreetBets (2.2M members) + r/DalalStreetTalks (800K) sentiment via PRAW
- Twitter/X: key Indian FinTwit influencers tracked (1500 tweets/month free tier)
- Alternative macro: POSOCO daily electricity generation (industrial proxy), IMD monsoon data
  (agriculture stocks), MarineTraffic ship movements at Indian ports (Adani Ports, JSW proxy),
  FlightRadar24 traffic (IndiGo, SpiceJet proxy), NPCI UPI volumes (fintech), gem.gov.in
  tenders awarded (infra/defence stocks)
- All 25 signal types running simultaneously
- Delivery: personal WhatsApp bot, live CLI terminal dashboard, personal Telegram bot,
  desktop notifications
- Zero restrictions, zero delays, zero limits
- Cost: Rs 0 (you own the code and the infrastructure)

### Tier 1 — PUBLIC PAID (Rs 499–999/month)

The revenue engine.

- Near-real-time with 15-minute delay on options data (within broker commercial redistribution ToS)
- Single broker feed (Kite — your account provides the data stream)
- Core signals: OI_SPIKE, OI_VELOCITY, OI_DRAIN, PCR_EXTREME, PCR_TREND, SWEEP, BLOCK_DEAL,
  BULK_DEAL, GEX_FLIP, GEX_EXTREME, MAX_PAIN_DIVERGENCE, INDIA_VIX_SPIKE, INDIA_VIX_THRESHOLD,
  IV_PERCENTILE_EXTREME, PUT_WRITING, CALL_WRITING, SHORT_COVER, LONG_UNWIND (signals 1–18)
- FII_CAPITULATION and FII_ACCUMULATION (signals 19–20) — EOD sourced, included
- Delivery: email (Listmonk) + Telegram channel broadcast
- Custom filters: limited set (instrument, signal type, threshold)
- All NSE F&O instruments (not limited to index)
- Billing: Razorpay subscription (monthly recurring)
- Target: beat Sensibull Pro and Opstra Pro on signal quality and delivery speed

### Tier 2 — PUBLIC FREE TRIAL (7 days only)

The conversion funnel.

- EOD signals only (Bhavcopy-sourced, digest delivered at 6pm IST)
- Instruments: Nifty 50 + Bank Nifty only (no stocks, no other indices)
- Top 3 signals per day (curated, highest-magnitude)
- Email digest only — no Telegram, no bot, no real-time
- No custom filters
- Hard paywall at day 8: no access without upgrading to Tier 1
- No permanent free tier for the public — this is not a charity product

## AI

- Runtime: Ollama + Qwen2.5 (self-hosted, non-blocking)
- All narratives are descriptive, never directive — this is the SEBI regulatory line (B-AI-1)
- No "bullish", "bearish", "smart money", "target price", "should buy/sell" — ever
- A deterministic filter enforces this before any narrative leaves the pipeline
- Indian context: reference Indian instruments (Nifty, BankNifty, lot sizes, expiry dates)
- Narratives generated only from real classified events — never speculative
- Non-blocking: signal delivery does not wait for AI enrichment
- Tier 0 gets full narrative. Tier 1 gets abbreviated narrative. Tier 2 gets no AI narrative.

## Architecture principles

- Jugaad stack is resilient by design: 7 WebSocket connections, automatic failover, dead-letter
  queue for any missed ticks
- NSE hidden JSON polling is session-managed: one GET to nseindia.com refreshes the cookie, all
  subsequent calls reuse it. Cookie TTL monitored and refreshed before expiry.
- Schema first: contract changes regenerate code, never hand-edit generated artifacts
- Append-only compliance tables: `status_attestations` and `audit_log` never mutated (B-CMP-2)
- Subscriber gating enforced at the access layer, not application logic (B-CMP-3)
- No standing credentials: secrets via secret manager only (B-SEC-1)
- Every production migration: verified rollback + kill-switch (B-OPS-1)

## Constraints

- SEBI (Investment Advisers) Regulations 2013 + SEBI (Research Analysts) Regulations 2014:
  data/research product only, never investment adviser or research analyst
- NSE Bhavcopy: public domain, no license required
- MCX commodity F&O (Gold, Silver, Crude Oil, Natural Gas): EOD Bhavcopy publicly available at
  mcxindia.com; live data via broker APIs that support MCX (Shoonya, Alice Blue, Angel One); same
  SEBI-framed descriptive-only rule applies (B-AI-1)
- Broker WebSocket data: per-subscriber constraints for commercial redistribution —
  15-minute delay + single-account sourcing maintains compliance with Kite ToS
- NSE hidden JSON APIs: publicly accessible (used by nsepython, nsetools, nsepy OSS projects);
  not to be hammered — 1 request/3 minutes per endpoint, polite session management
- YouTube transcript API: MIT-licensed library, public transcripts only
- Telegram: reading PUBLIC channels only — no auth bypass, no private groups
- Backend Part 1 complete before any frontend (Part 2) work begins (B-PLAN-1)

## Boundaries enforced in BOUNDARIES.md

B-AI-1/2/3, B-CMP-1/2/3, B-SEC-1, B-OPS-1/2, B-SCOPE-1/2/3, B-ARCH-1, B-DATA-1, B-PLAN-1.
