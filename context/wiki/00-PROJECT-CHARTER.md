# OptionPulse — Project Charter

> **The narrative anchor. Sets what/why/who/scope. The enforceable distillation lives in [`docs/BLUEPRINT.md`](../../docs/BLUEPRINT.md) (vision) and [`docs/BOUNDARIES.md`](../../docs/BOUNDARIES.md) (hard limits). When they conflict, BLUEPRINT and BOUNDARIES govern.**

| Field | Value |
|---|---|
| Project | OptionPulse |
| Type | Financial data product (Indian F&O flow intelligence) |
| Document | Project Charter v2.0 |
| Status | Active |
| Owner | Founder / Product Lead |
| Version | 0.2.0 (India pivot) |
| Iteration | ITER-002 |

---

## Table of Contents

- [What](#what)
- [Why](#why)
- [Who](#who)
- [When](#when)
- [Scope](#scope)
- [Out of Scope](#out-of-scope)
- [Success Criteria](#success-criteria)
- [Constraints and Assumptions](#constraints-and-assumptions)
- [Guiding Principles](#guiding-principles)

---

## What

OptionPulse is a **subscription data product** that ingests Indian NSE/BSE/MCX F&O data (via Zerodha Kite Connect, seven broker APIs, and NSE/BSE/MCX public sources), classifies options order flow, surfaces bulk/block deal signals and OI analytics, enriches each event with market context and a guardrailed AI narrative, and delivers filtered alerts primarily via **email (daily digest and real-time), with Telegram and Discord as secondary channels**.

> **In one sentence:**
> "See what large F&O participants are doing in Indian markets — clearly, daily-first for free users, real-time for paid, always delivered to your inbox."

The company **does not trade**. It carries no market exposure. Revenue is purely subscription.

---

## Why

| Driver | Detail |
|---|---|
| Proven demand | Incumbents (Sensibull ₹499/mo, Opstra free/₹999, Quantsapp ₹999/mo) have paying user bases; Indian retail F&O participation is at all-time highs |
| Incumbent weakness | Dashboard-centric delivery (no email digest), shallow signal quality, poor OI analytics, no bulk/block deal integration |
| No license gate | NSE Bhavcopy is public domain; broker APIs (Kite Connect, Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue) are free with an account — no $1,500/mo vendor agreement, no 3–6 month wait |
| Market timing | NSE weekly options (Bank Nifty, Nifty every Thursday) drive enormous retail volume; no incumbent is built around this expiry cadence |
| New capability | LLMs make plain-language F&O flow narration economically viable; Indian retail traders are underserved by English-language institutional tools |

> **We are taking share with better execution and a stronger free tier**, not creating demand. The market question is answered. Execution and differentiation are the whole game.

---

## Who

### Team (initial)

| Role | Responsibility |
|---|---|
| Founder / Solo Developer | Vision, compliance ownership, all engineering, distribution |

The product is built by one person first. Architecture must support solo operation indefinitely.

### Customers (personas)

| Persona | Tier fit | Description |
|---|---|---|
| Active retail F&O trader | Free → Paid | Trades Nifty/Bank Nifty weekly options; wants OI signals and unusual activity alerts without staring at a dashboard |
| Algo / quant hobbyist | Paid + API | Builds systematic strategies; needs structured data, historical OI snapshots, and API access |

> **Note:** There is no professional/nonprofessional subscriber classification in this product. That was an OPRA (US) regulatory requirement. SEBI regulations do not impose a per-user data fee structure. All subscribers are treated uniformly for compliance purposes.

---

## When

Phases are **capability-gated, not date-locked** and not license-gated. The free tier can launch the moment the ingestion pipeline is stable. See `01-ROADMAP-PHASES.md`.

| Phase | Theme | Gate to exit |
|---|---|---|
| P0 | Foundation and Indian data setup | NSE data abstraction layer operational; Kite Connect adapter live |
| P1 | Ingestion and classifier | F&O flow classified internally; OI deltas computed; bulk/block deals parsed |
| P2 | Enrichment and AI | Descriptive narratives passing the output filter; India VIX context live |
| P3 | Delivery and billing | Listmonk email digest live; Stripe/Razorpay billing live in staging |
| FREE | Free Tier Launch | EOD signals + daily digest email live; open to public |
| PAID | Paid Tier Launch | Real-time alerts live; API access live; first paying subscribers |

Part 2 (frontend: web dashboard, PDF reports, alert management UI) starts only after Part 1 backend is complete.

---

## Scope

**Part 1 — Backend (current focus):**

- NSE/BSE/MCX F&O data ingestion via seven broker APIs (Zerodha Kite Connect, Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue) and NSE/BSE/MCX public sources (real-time WebSocket) and NSE Bhavcopy (EOD).
- Options order flow classification: sweeps, large blocks, OI buildup/unwinding, put/call ratio.
- Bulk deal and block deal signal extraction from NSE/BSE public disclosures.
- Open Interest analytics: OI change by strike, OI PCR, max pain calculation, unusual OI activity.
- MCX commodity F&O monitoring: Gold, Silver, Crude Oil, Natural Gas — OI and price alerts.
- India VIX monitoring and alerts.
- FII/DII flow aggregation (from NSE/BSE public data).
- BSE hidden APIs for real-time bulk/block deal and insider disclosure feeds.
- Insider trading digest (BSE filings, SEBI disclosures).
- Descriptive-only AI narratives — what happened, not what to do.
- Email-first alert delivery via Listmonk (daily digest for free; real-time for paid).
- Telegram and Discord as secondary delivery channels.
- Subscription billing (Razorpay primary, Stripe secondary).
- Append-only compliance audit trail.
- Historical data via NSE Bhavcopy archive, yfinance (.NS/.BO), NSEpy.

**Supported instruments:**

- NSE F&O: Nifty 50, Bank Nifty, Nifty Fin Service, Nifty Midcap Select, stock F&O universe.
- MCX Commodity F&O: Gold, Silver, Crude Oil, Natural Gas (Tier 0 only).
- NSE Bulk/Block Deals (all segments).
- BSE Bulk/Block Deals (all segments).

---

## Out of Scope

- Executing trades or any brokerage function.
- Investment advice, recommendations, or predictions (SEBI regulatory line).
- Portfolio management or position tracking for users.
- Non-Indian markets (separate product, separate decision).
- Equities-only or crypto signals (focus is F&O and deal flow).
- Frontend (web dashboard, PDF reports, alert management UI) until backend Part 1 is complete.
- Professional/nonprofessional subscriber classification (OPRA-specific requirement; not applicable under SEBI).

> "Out of scope" is a discipline, not a limitation. The fastest way to sink this product is feature-sprawl that dilutes the F&O + email wedge or crosses the advice line.

---

## Success Criteria

| Horizon | Criterion |
|---|---|
| P0 complete | Kite Connect WebSocket delivering live F&O ticks internally; Bhavcopy pipeline parsing EOD OI |
| FREE launch | Daily email digest live; 100 subscribers within 90 days of launch |
| Email health | Daily digest open rate > 40%; unsubscribe rate < 2% per send |
| Paid launch | First 50 paying subscribers; real-time alert latency p95 < 5 seconds |
| Retention | Monthly churn < 10% |
| Scale reference | Break-even at approximately 200 paid subscribers (based on self-hosted cost model) |
| Compliance | Monthly compliance report reconciles 100%; no SEBI IA/RA boundary crossings |

---

## Constraints and Assumptions

### Hard Constraints (non-negotiable)

- **SEBI compliance:** OptionPulse is a data product, not an Investment Adviser (SEBI IA Regs 2013) and not a Research Analyst (SEBI RA Regs 2014). AI narratives must be descriptive only — no predictions, no recommendations, no "bullish/bearish/smart money/target/should."
- **NSE/BSE/MCX API ToS compliance:** All seven broker APIs (Kite Connect, Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue) are used per their respective subscriber ToS. Redistribution of raw tick data is not permitted; only derived signals are delivered to subscribers. Shoonya and Alice Blue carry the same derive-only, no-raw-redistribution restriction as Kite Connect.
- **No raw NSE data redistribution:** NSE Bhavcopy is public domain and freely redistributable as processed signals. Raw real-time OHLCV ticks from broker APIs are not redistributed; only classified and enriched output is delivered.
- **Append-only compliance tables:** `status_attestations` and `audit_log` are never UPDATE/DELETE/TRUNCATED. Correct forward only.
- **No standing credentials:** Secrets come from the secret manager, never hardcoded or echoed.
- **Self-hosted zero-cap stack:** One box, `docker compose up`. No managed cloud services that add per-unit cost at early scale.

### Assumptions (validate with real data)

- Zerodha Kite Connect WebSocket (primary) plus six broker failovers (Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue) provide sufficient tick granularity and redundancy for F&O flow classification.
- NSE Bhavcopy is published daily by 18:00 IST consistently.
- Indian retail F&O traders respond to email digests at > 40% open rate when signal quality is demonstrably better than incumbents.
- Break-even at approximately 200 paid subscribers based on self-hosted infrastructure cost model.
- Razorpay is the preferred payment gateway for Indian subscribers; Stripe as fallback for international.

---

## Guiding Principles

| # | Principle |
|---|---|
| 1 | **Signal quality and email delivery are the moat** — not raw data (NSE Bhavcopy is free to everyone). |
| 2 | **Free tier is the primary product** — it must be stronger than incumbents' paid tiers on EOD signals. |
| 3 | **Email-first, dashboard-last** — deliver intelligence where Indian traders already are; dashboards come after backend is complete. |
| 4 | **Descriptive, never directive** — stay on the data-product side of the SEBI IA/RA line. |
| 5 | **Self-hosted, zero-cap dev stack** — one box, `docker compose up`, no cloud cost until revenue justifies it. |
| 6 | **No license gate** — ship immediately; capability gating only, no regulatory waiting period. |
| 7 | **Solo-operable** — every component must be maintainable by one person; complexity is a liability. |

---

*OptionPulse Project Charter v2.0 — India pivot (ITER-002). Supersedes v1.0 (US/OPRA). Amend deliberately.*
