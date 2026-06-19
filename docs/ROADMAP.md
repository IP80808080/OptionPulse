<div align="center">

# ROADMAP — OptionPulse God-Tier Plan

> The canonical phase map. You advance when each phase exit gate is met, not when the calendar says so.
> **The founder is the primary product.** Public subscribers are the revenue engine that funds the founder's system.
> Version: `0.2.0` · Iteration: `ITER-002` · Phase: `Scale (P5)`

</div>

---

## The North Star

> "Build the best personal options intelligence system on the planet first. Then charge others for a filtered, delayed slice of it."

**TIER 0 (FOUNDER)** is not a "free tier" — it is the actual product. It runs every signal, every data source, zero restrictions. The public tiers are revenue extraction from a limited view of what you already have.

The Jugaad insight: Indian exchange data is largely free. Five to seven broker accounts (all free with trading accounts) give institutional-grade real-time data. NSE/BSE publish Bhavcopy, bulk/block deals, FII/DII data publicly. MCX publishes commodity Bhavcopy. YouTube provides TV transcripts. Telegram publishes public channels. Reddit is an open API. Government portals publish power generation, monsoon data, port traffic, UPI volumes, tender awards. **The entire commercial data stack costs ₹0/month.**

---

## Phase Map (Quick View)

| Phase | Name | Status | Founder Unlocks After |
|---|---|---|---|
| **P0** | Foundation & Jugaad Stack | ✅ Complete | Personal alerts, Bhavcopy digest, live broker feeds |
| **P1** | Ingestion & All 25 Signals | ✅ Complete (2026-06-13) | All 25 signal classifiers firing on live data |
| **P2** | Enrichment & AI Intelligence | ✅ Complete (2026-06-13) | Full enrichment, SEBI-safe narratives, YouTube/Telegram |
| **P3** | Delivery & Billing | ✅ Complete (2026-06-14) | 3-tier routing, Razorpay, API keys, complete pipeline |
| **FOUNDER** | Personal Command Center | ✅ Complete (2026-06-15) | Rich CLI terminal, backtest engine, pre-market brief automation, alerts |
| **PAID** | Public Paid Tier | ✅ Built (2026-06-15) | Pipeline + filters + validation shipped; go-live (paying subs) tracked in LAUNCH_CHECKLIST |
| **TRIAL** | Free Trial | ✅ Built (2026-06-16) | 7-day onboarding, conversion engine, trial→paid funnel analytics; go-live tracked in LAUNCH_CHECKLIST |
| **FE1** | Web Dashboard | ✅ Built (2026-06-16) | FE1.1–FE1.6 all Done (PRs #59–#64, CI green) — API + BFF SSO, SSE feed, Next.js dashboard, tier-locked UI, a11y |
| **FE2** | PDF Reports | ✅ Built (2026-06-16) | Weekly F&O intelligence PDF (WeasyPrint, ADR-0026) — FE2.1 generator (PR #65) + FE2.2 delivery/Sunday-19:00-IST cron (PR #66) + FE2.3 e2e validation, all Done, CI green. Descriptive-only (B-AI-1), source-cleared (B-DATA-1), send-time paid gating (B-CMP-3), INSERT-only audit (B-CMP-2). PDF binary attachment to Listmonk deferred |
| **FE3** | Alert Management UI | ✅ Built (FE3.1–FE3.4 Done 2026-06-17, ADR-0027) | Alert-management web interface — filter builder over the PAID.2 backend (FE3.1 backend mount + owner-scoped `PUT`, FE3.2 UI + BFF routes), tier-gated signal-history browse (FE3.3), read-only delivery-preferences + dashboard nav (FE3.4). Frontend CI green, docs synced. Exit gate PASSED (phase-gatekeeper ADVANCE 2026-06-17) |
| **P5** | Scale | 🔵 In Progress (entered 2026-06-17) | Operational/scale phase. Step catalog forged 2026-06-18 and upgraded to production grade (ADR-0038 — money-core-first). Current step: **P5.H1** (compliance-critical hardening). Full execution order in [`PLAYBOOK.md`](./PLAYBOOK.md) §"P5 — Money-Core Production Execution Order". Break-even (~100 paid subscribers) is the exit gate. |

**Hard sequencing rule:** P0 → P1 → P2 → P3 → FOUNDER → PAID → TRIAL → FE1 → FE2 → FE3 → P5. No phase skipping. Backend complete before any frontend.

---

## The 7-Broker Jugaad Stack

Seven Indian broker accounts, all free with funded trading accounts, running simultaneously. This is the data foundation.

| # | Broker | Role | WebSocket Cap | Key Advantage | Session |
|---|---|---|---|---|---|
| 1 | **Zerodha Kite Connect** | Primary | 3,000 instruments | Widest cap, deepest ecosystem, 3 parallel WS connections | Daily OAuth (automate via Playwright) |
| 2 | **Upstox API v2** | Failover #1 | 200/connection | OAuth2 refresh token (automated, no browser) | Refresh token (automated) |
| 3 | **Dhan API** | Failover #2 | 100× N connections | Persistent token — zero maintenance for unattended servers | 30-day persistent |
| 4 | **Fyers API v3** | Failover #3 | 200/connection | 20-level depth of market, options greeks in feed | Daily OAuth |
| 5 | **Angel One SmartAPI** | Failover #4 | 25× N connections | MCX segment, broad historical data | TOTP scriptable |
| 6 | **Shoonya (Finvasia)** | Failover #5 | 500+ (no cap) | **Zero brokerage on F&O** — test trades cost nothing; MCX support | 30-day persistent |
| 7 | **Alice Blue ANT API** | Failover #6 | Unlimited | Maximum instrument breadth; MCX support | Daily scriptable |

**Combined capacity:** 5,000+ simultaneous instruments across 7 feeds. 25+ REST calls/second. Zero single point of failure. Cost: ₹0.

### MCX Commodity F&O (via Kite + Shoonya)

MCX is India's largest commodity derivatives exchange. Key instruments:

| Instrument | Lot Size | Trading Hours | Equity Correlation |
|---|---|---|---|
| CRUDEOIL | 100 BBL | 9 AM – 11:55 PM | ONGC, BPCL, RELIANCE, HPCL |
| GOLD | 1 KG | 9 AM – 11:55 PM | Muthoot Finance, Manappuram, TITAN |
| GOLDM (mini) | 100 g | 9 AM – 11:55 PM | Same as GOLD |
| SILVER | 30 KG | 9 AM – 11:55 PM | Solar energy stocks (panel inputs) |
| NATURALGAS | 1250 MMBTU | 9 AM – 11:55 PM | GAIL, Gujarat Gas, IGL |
| COPPER | 250 KG | 9 AM – 11:55 PM | Hindalco, Sterlite Industries |

**MCX Edge:** Commodity markets close at 11:55 PM. A crude oil OI_SPIKE at 10 PM forecasts next-day options flow in ONGC/BPCL. No Indian retail platform monitors this.

---

## Part 1 — Backend Phases

---

### P0 — Foundation & Jugaad Stack

**Objective:** Wire all seven broker APIs, NSE/BSE hidden JSON endpoints, MCX commodity F&O, and EOD Bhavcopy into a single resilient data pipeline. The founder receives a personal daily email digest with real F&O data before P0 is complete. No signal classifiers yet — pure data plumbing.

---

#### Workstream 1 — 7-Broker MultiProviderRegistry

| Task | Files | Detail |
|---|---|---|
| `BaseMarketDataAdapter` ABC | `services/ingestion/market_data/base.py` | Abstract: `connect()`, `get_instruments()`, `tick_count`, `name` property |
| `KiteAdapter` | `adapters/kite.py` | 3 parallel KiteTicker WebSocket connections; 3000 instruments partitioned; dedup via Valkey 100ms window; daily token refresh at 07:00 IST via APScheduler; Playwright automation fallback |
| `UpstoxAdapter` | `adapters/upstox.py` | MarketDataStreamer WebSocket; 200 instruments; OAuth2 refresh token automation |
| `DhanAdapter` | `adapters/dhan.py` | Persistent token (30-day); 500 instruments; best for unattended deployment |
| `FyersAdapter` | `adapters/fyers.py` | FyersDataSocket; 200 instruments; 20-level depth; options greeks in feed |
| `AngelOneAdapter` | `adapters/angel.py` | SmartWebSocketV2; TOTP via pyotp; 500 instruments; MCX segment |
| `ShoonyaAdapter` | `adapters/shoonya.py` | NorenApi WebSocket; 500+ instruments (no stated cap); **zero brokerage**; MCX segment; 30-day persistent token |
| `AliceBlueAdapter` | `adapters/alice.py` | ANT API; unlimited instruments; MCX segment |
| `MCXCommodityAdapter` | `adapters/mcx.py` | Kite/Shoonya MCX segment; instruments: CRUDEOIL, GOLD, GOLDM, SILVER, NATURALGAS, COPPER; extended hours 9 AM–11:55 PM IST |
| `MultiProviderRegistry` | `registry.py` | Priority chain: kite→upstox→dhan→fyers→angel→shoonya→alice; health check every 30s; auto-failover; Prometheus metrics; Pushover founder alert on primary failure |

#### Workstream 2 — NSE + BSE Hidden JSON APIs

| Endpoint | URL | Data | Cadence |
|---|---|---|---|
| NSE Option Chain (index) | `/api/option-chain-indices?symbol=NIFTY` | All strikes/expiries: CE/PE OI, IV, LTP, greeks | 3 min |
| NSE Option Chain (equity) | `/api/option-chain-equities?symbol=RELIANCE` | Per-stock option chain | 5 min |
| NSE FII/DII | `/api/fiidiiTradeReact` | Daily FII/DII net buy/sell in ₹Cr | On update |
| NSE PCR All | `/api/liveanalysis-pcr-allcombined` | PCR for all indices | 3 min |
| NSE All Indices | `/api/allIndices` | India VIX + all index LTPs | 1 min |
| NSE Market Status | `/api/marketStatus` | Open/closed/holiday status | 5 min |
| NSE OI Spurts | `/api/live-analysis-oi-spurts-underlyings` | NSE's own OI spike detection | 5 min |
| NSE Volume Spurts | `/api/live-analysis-volume-spurts` | NSE's own volume surge detection | 5 min |
| BSE Bulk Deals | `api.bseindia.com/BseIndiaAPI/api/BulkDeal/w` | Bulk deals with buyer/seller names | Post-market |
| BSE Block Deals | `api.bseindia.com/BseIndiaAPI/api/BlockDeal/w` | Block deal window trades | Intraday |
| BSE Insider Trading | `api.bseindia.com/BseIndiaAPI/api/insider_trading/w` | Insider buy/sell disclosures | On update |
| BSE Corporate Actions | `api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w` | Results, board meetings, dividends | On update |

All NSE/BSE endpoints: GET homepage first for session cookie; `User-Agent: Mozilla/5.0`; rotate session every 25 minutes; exponential backoff on 429/403.

#### Workstream 3 — NSE Bhavcopy Historical Loader

| Task | Detail |
|---|---|
| Historical backfill | 5-year F&O + equity Bhavcopy ZIPs from archives.nseindia.com; async download (5 workers); ~2 GB storage |
| Daily pipeline | Cron at 18:30 IST; download → parse → compute OI 5-day averages → compute delivery 30-day averages → load to ClickHouse `flow.bhavcopy_daily` |
| MCX Bhavcopy | `mcxindia.com/market-data/bhavcopy`; daily commodity EOD; parsed into `flow.mcx_bhavcopy_daily` |
| NSE holiday calendar | `config/nse_holidays.yml`; skip weekends + holidays in pipeline scheduling |
| NSE lot sizes | `config/nse_lot_sizes.yml`; quarterly update from NSE circular |

#### Workstream 4 — Indian F&O Schema (ClickHouse + Postgres + Proto)

New ClickHouse tables: `flow.bhavcopy_daily`, `flow.oi_snapshots`, `flow.gex_snapshots`, `flow.max_pain_history`, `flow.fii_dii_daily`, `flow.youtube_mentions`, `flow.telegram_mentions`, `flow.alternative_data`, `flow.mcx_snapshots`, `flow.pcr_history`, `flow.iv_history`.

Postgres migrations: users table with `tier` (founder/paid/trial), `trial_expires_at`; `subscriptions`, `api_keys`, `user_filters`, `founder_alerts`.

Proto: `RawEvent`, `FlowEvent` (24 fields including all Indian F&O context), `EnrichedEvent` (15 enrichment fields).

#### Workstream 5 — NSE Option Chain 3-Minute Scraper

Per-snapshot: compute PCR, max pain, OI velocity, GEX profile. Store in `flow.oi_snapshots`. Emit `OI_VELOCITY` to Redpanda when threshold breached (1L contracts/min for indices, 10K for stocks).

#### Workstream 6 — GEX Calculator + Max Pain Engine

GEX = Σ(gamma × OI × lot_size × spot²/100) for each strike. `GEX_FLIP` when sign changes. `GEX_EXTREME` when at 52-week percentile extreme. Max pain = argmin(total option seller loss across all candidate strikes). `MAX_PAIN_DIVERGENCE` when spot deviates > 200 pts (Nifty) or 300 pts (BankNifty).

#### Workstream 7 — YouTube + Telegram + Reddit Intelligence

- **YouTube:** `youtube-transcript-api` (MIT); channels: ET Now, Zee Business, CNBC-TV18, Bloomberg Quint, NDTV Profit; every 15 min during market hours; ticker regex → `YOUTUBE_SENTIMENT` events
- **Telegram:** Telethon; 20-30 public Indian financial channels; operator pump pattern detection; cross-reference with OI data for lead-time signals
- **Reddit:** PRAW; r/IndianStreetBets (2.2M), r/DalalStreetTalks (800K); hourly; sentiment scoring against rolling 7-day baseline

#### Workstream 8 — Personal Founder Terminal v0 + Alert Pipeline

Rich-library CLI dashboard: live OI heatmap, signal feed, FII/DII bar, VIX gauge, PCR dial. Refreshes every 30 seconds market hours, 5 minutes outside. Personal Telegram bot + WhatsApp + Pushover for founder alerts. Priority: URGENT → 3 channels; HIGH → 2 channels; NORMAL → Telegram only.

#### Workstream 9 — SEBI Compliance + Multi-Broker ToS Audit

Advice-filter v1 with 50+ banned patterns; CI adversarial battery (30 India-specific test cases). PRB-002 (NSE ToS) and PRB-003 (Kite ToS) closed with "derived signals only" resolution. `legal/TOS.md` and `legal/BROKER_TOS_REVIEW.md` written. SEBI disclaimer in every email template.

#### P0 Exit Gate

```
[ ] All 7 broker adapters instantiate and connect (mocked in CI)
[ ] NSE hidden API layer: option chain + FII/DII + VIX + PCR + market status all returning valid data
[ ] BSE hidden APIs: bulk deals, block deals, insider data all parsing correctly
[ ] MCX adapter: CRUDEOIL + GOLD + SILVER + NATURALGAS ticks flowing
[ ] Bhavcopy daily pipeline: 5-year backfill complete, daily cron running
[ ] GEX engine computing net GEX from option chain snapshots
[ ] Max pain computed daily for next 2 expiries
[ ] Founder receives 5 consecutive daily email digests, spot-checked vs NSE website
[ ] YouTube transcript intelligence extracting tickers from ET Now/Zee Business
[ ] Telegram public channel monitor accumulating mentions
[ ] Personal Telegram bot + WhatsApp + Pushover delivering test signals
[ ] Rich CLI dashboard launching with live OI heatmap and signal feed
[ ] Advice filter: 30/30 adversarial blocked, 10/10 safe passed (CI green)
[ ] PRB-002 + PRB-003 closed in PROBLEM_LOG
[ ] No hardcoded credentials: grep check in CI
```

**After P0:** Data flowing and validated. Zero signal classifiers yet.

---

### P1 — Ingestion & All 25 Signal Classifiers ✅ Complete (2026-06-13)

> **P1 exit gate passed 2026-06-13** (phase-gatekeeper ADVANCE): all 25 signal checks implemented + unit-tested in the Rust classifier; GEX + Max Pain engines live; YouTube + Telegram intel adapters integrated; alternative-data scrapers (POSOCO, IMD, MarineTraffic, NPCI, GEM) running. Steps P1.1–P1.7 all merged. ToS items (PRB-002/004/005/006) remain open but gate the **PAID** phase only (Tier 0 unblocked).

**Objective:** All 25 signal types firing on live data. Rust classifier for performance. Alternative data classifiers running. By end of P1, every signal type appears in the founder's terminal and digest.

---

#### Workstream 1 — Full Kite WebSocket Consumer (3 Connections)

3 parallel KiteTicker connections × 3,000 instruments = full NSE F&O universe. Dedup within 100ms window (Valkey). Instrument partitioning: connection 0 = indices + top liquid stocks, connection 1 = mid-tier stocks, connection 2 = remainder. Failover watchdog: if no tick in 30s → activate Upstox.

#### Workstream 2 — Rust Classifier (All 25 Signal Types)

Rust binary `op-classifier`. Consumes `flow.raw` → applies 25 signal rules → publishes `flow.events`. All rules with exact thresholds:

| # | Signal | Rule | Index Threshold | Stock Threshold |
|---|---|---|---|---|
| 1 | OI_SPIKE | OI change > N × 5-day avg | N = 5× | N = 5× |
| 2 | OI_VELOCITY | OI/min > T | 1,00,000/min | 10,000/min |
| 3 | OI_DRAIN | OI falling > 30% from intraday peak in 60 min | 30% | 30% |
| 4 | PCR_EXTREME | PCR < 0.5 or > 1.5 | 0.5 / 1.5 | same |
| 5 | PCR_TREND | PCR moves > 0.3 in 30 min | 0.3 | same |
| 6 | SWEEP | ≥ 3 fills, same underlying+expiry, within 60s | 500 lots combined | 100 lots |
| 7 | BLOCK_DEAL | From NSE/BSE block deal CSV | ≥ ₹5 Cr | ≥ ₹2 Cr |
| 8 | BULK_DEAL | > 0.5% shares outstanding | From NSE/BSE bulk deal CSV | same |
| 9 | GEX_FLIP | Net GEX sign changes | From option chain computation | — |
| 10 | GEX_EXTREME | GEX at 52-week extreme (>95th or <5th pct) | From gex_snapshots | — |
| 11 | MAX_PAIN_DIVERGENCE | Spot > max_pain ± threshold | Nifty: 200 pts; BankNifty: 300 pts | 150 pts |
| 12 | INDIA_VIX_SPIKE | VIX rises > 10% in 15 min | 10% in 15 min | — |
| 13 | INDIA_VIX_THRESHOLD | VIX crosses 15/20/25/30 | 15, 20, 25, 30 | — |
| 14 | IV_PERCENTILE_EXTREME | IV rank > 80% or < 20% | 30-day IV history | same |
| 15 | PUT_WRITING | PE OI up + PE premium down in 15 min | > 5,000 lots add | > 500 lots add |
| 16 | CALL_WRITING | CE OI up + CE premium down in 15 min | > 5,000 lots add | > 500 lots add |
| 17 | SHORT_COVER | OI down > 5% + price up > 0.3% in 30 min | same | same |
| 18 | LONG_UNWIND | OI down > 5% + price down > 0.3% in 30 min | same | same |
| 19 | FII_CAPITULATION | FII equity net sell > ₹3,000 Cr in single day | ₹3,000 Cr | — |
| 20 | FII_ACCUMULATION | FII equity net buy > ₹2,000 Cr on down day | ₹2,000 Cr + index down > 0.3% | — |
| 21 | INSIDER_BUY | Promoter/Director market purchase > ₹50 L | From BSE SAST disclosures | — |
| 22 | DELIVERY_SPIKE | Delivery % > 2× 30-day avg AND > 50% abs | From Bhavcopy equity delivery file | same |
| 23 | SECTOR_ROTATION | FII net sell in sector A + net buy in sector B > ₹500 Cr same day | Daily FII + sector mapping | — |
| 24 | EXPIRY_SETUP | T-1/T-2 before expiry: OI concentration + max pain + PCR composite | Composite 3-factor | — |
| 25 | YOUTUBE_SENTIMENT | Ticker + catalyst keyword in transcript < 2h old | From youtube_mentions table | same |

**Rust performance targets:** 10,000 ticks/second throughput; P99 latency < 50ms; memory < 500MB RSS.

#### Workstream 3 — Alternative Data Classifiers

| Source | Signal | Implementation |
|---|---|---|
| POSOCO (power.gov.in) | Industrial activity proxy → metals/cement | Daily PDF scrape with pdfplumber; store in `flow.alternative_data` |
| IMD monsoon (imd.gov.in) | Agriculture stocks proxy | Daily HTML parse; cumulative rainfall % of LPA |
| MarineTraffic (free) | Adani Ports / NMDC throughput proxy | Weekly vessel call counts at Mundra/JNPT/Vizag |
| NPCI UPI (npci.org.in) | Fintech sector sentiment | Monthly; MoM growth rate |
| gem.gov.in tenders | Defence/infra/IT order wins | Poll daily; filter listed companies; > ₹100 Cr = CATALYST flag |
| MCX OI changes | Equity sector pre-signal | CRUDEOIL OI_SPIKE (after hours) → ONGC/BPCL next-day flag |
| BSE insider disclosures | INSIDER_BUY signal | XML parse daily; filter promoter/director market buys > ₹50 L |

#### P1 Exit Gate

```
[ ] All 25 signal classifiers implemented and unit-tested
[ ] OI_SPIKE, PCR_EXTREME, INDIA_VIX_THRESHOLD fire at least once in 5-day live test
[ ] GEX_FLIP demonstrated (historical replay acceptable)
[ ] SWEEP fires at least once during intraday session
[ ] YOUTUBE_SENTIMENT fires from real ET Now/Zee Business transcript
[ ] MCX commodity ticks flowing; COMMODITY_CORRELATION flag working
[ ] Rust classifier: 1000 ticks/second without lag in load test
[ ] All 25 signal types visible in founder's daily digest
[ ] Alternative data tables (POSOCO, Reddit, MCX) accumulating records
[ ] Redpanda consumer lag < 1000 messages during market hours
```

**After P1:** All 25 signals firing. Founder-only. No enrichment yet.

---

### P2 — Enrichment & AI Intelligence ✅ Complete (2026-06-13)

**Objective:** Every signal gets full context before delivery. AI narrative (Ollama + Qwen2.5) generates SEBI-safe descriptive text. YouTube and Telegram intelligence running. Confidence scoring applied. By end of P2, each signal is a fully enriched, publication-ready intelligence item with 10+ context fields.

---

#### Workstream 1 — 18-Field Signal Enricher

Every classified signal enriched with: `india_vix_current`, `india_vix_pct_52w`, `pcr_current`, `pcr_5d_avg`, `fii_equity_net_today_cr`, `fii_fo_net_today_cr`, `iv_rank_30d`, `iv_rank_90d`, `days_to_expiry`, `is_weekly_expiry`, `earnings_proximity_days`, `insider_activity_30d`, `gex_current`, `gex_52w_pct`, `max_pain_strike`, `notional_value_lakh`, `notional_class`, `reddit_sentiment_score`, `mcx_commodity_context` (crude/gold/silver spot at signal time).

#### Workstream 2 — Pre-Market Setup Signal (8:30 AM)

SGX Nifty / GIFT Nifty gap direction + US market close (S&P, Nasdaq, Dow) + USD/INR + Brent crude + gold spot + today's expiry calendar + earnings today + max pain levels + overnight FII provisional. Delivered to founder at 8:45 AM IST via Telegram + WhatsApp.

#### Workstream 3 — Pre-Earnings IV Analysis Engine

For each stock in NSE F&O universe:
- Track IV level at each results announcement date (historical)
- Compute "pre-earnings IV premium" = IV_before_results / IV_30d_avg
- 5 days before next results: start tracking IV expansion rate
- 1 day before: compute implied move (ATM straddle / stock price)
- If IV < 30th percentile of pre-earnings history: flag "IV below historical pre-earnings level" (descriptive, not advice)
- Post-results: flag IV crush (descriptive)

Storage: `flow.earnings_iv_history`. Delivery: Founder only.

#### Workstream 4 — Ollama + Qwen2.5 Narrative Engine

Self-hosted Ollama with `qwen2.5:7b-instruct`. SEBI-safe system prompt (immutable, never directive). Deterministic Jinja2 fallback templates for all 25 signal types + MCX signals. Advice filter v2 (80+ banned patterns, 30 adversarial tests in CI). Narrative caching (SHA-256 hash, 6-hour TTL).

#### Workstream 5 — Confidence Scoring (0-100)

Composite score from 5 factors: signal strength (0-30), volume confirmation (0-20), context alignment (0-25), multi-source confirmation (0-15), historical base rate (0-10). Thresholds: 80-100 = high (founder + paid real-time); 50-79 = medium (founder + paid digest); 20-49 = low (founder only); 0-19 = log only.

#### P2 Exit Gate

```
[ ] All 18 enrichment fields populated on every classified signal
[ ] Pre-market brief delivered to founder by 8:45 AM for 3 consecutive market days
[ ] YouTube transcript pipeline extracting tickers from ET Now/Zee Business
[ ] Pre-earnings IV analysis flagging upcoming results with IV context
[ ] MCX commodity context field populated on CRUDEOIL/GOLD signals
[ ] All generated narratives passing SEBI advice filter
[ ] 30/30 adversarial tests blocked, 10/10 safe tests passed
[ ] End-to-end flow verified: raw tick → classify → enrich → narrative → signals table
```

**After P2:** All 25 signals, fully enriched, SEBI-safe narrative, confidence scored.

---

### P3 — Delivery, Billing & 3-Tier Routing ✅ Complete (2026-06-14)

**Objective:** Complete 3-tier alert routing. Founder gets god-mode delivery. Paid and Trial pipelines ready. Razorpay billing live. Full API key management. By end of P3, the complete commercial product is built and staging-validated.

---

#### Workstream 1 — Founder Alert Engine (God Mode)

- **Personal Telegram bot:** all 25 signals real-time; inline keyboard (Details / Noted / Mute 1h); mute per signal type stored in Valkey; `/chain NIFTY`, `/vix`, `/gex`, `/pcr`, `/backtest` commands
- **WhatsApp:** via Gupshup (Indian, ₹0.35/msg, 1000 free/month) or Twilio; URGENT signals only; < 30s delivery
- **Desktop:** Pushover (10,000 free/month); macOS native popup; siren sound for URGENT; persistent notification until acknowledged for GEX_FLIP / FII_CAPITULATION
- **Priority:** URGENT (OI_VELOCITY, GEX_FLIP, VIX_SPIKE, SWEEP large, FII_CAPITULATION) → 3 channels simultaneously; HIGH (OI_SPIKE, PCR_EXTREME, BLOCK_DEAL, INSIDER_BUY) → 2 channels; NORMAL → Telegram only; DIGEST → batched to evening email

#### Workstream 2 — 3-Mode Email Engine

- **Mode A (Founder, 7:45 PM):** 10-section HTML digest — market summary, all 25 signals grouped, GEX chart PNG, option chain heat map, bulk/block deals, YouTube intelligence, Telegram buzz, FII/DII detail, insider transactions, tomorrow's calendar (expiry, earnings, RBI events)
- **Mode B (Paid, immediate):** per-signal compact HTML within 5s of emit; 1-paragraph AI narrative; VIX/PCR/FII context; unsubscribe + SEBI disclaimer
- **Mode C (Trial, 7:45 PM EOD):** top 3 signals only; signal type + symbol only (no narrative); large upgrade CTA showing "you missed X of Y signals today"

#### Workstream 3 — Telegram Channel Manager

- Public channel `@OptionPulseFree`: daily EOD text digest (funnel for trial signup)
- Private paid group: invite-only, revoked on cancellation, real-time signals formatted for Telegram
- Account linking: deep link `t.me/OptionPulseBot?start=link_{jwt}` → bot saves telegram_chat_id to subscriber_profiles

#### Workstream 4 — Razorpay Billing

Plans: ₹499/month (basic), ₹999/month (pro). Subscription lifecycle: create → webhook `subscription.charged` → update subscriber_status; webhook `subscription.halted` → grace period (D+1 email, D+3 warning, D+4 degraded to trial, D+7 expired). Append-only `subscriber_status` table (B-CMP-2). Trial hard gate at day 7.

#### Workstream 5 — 3-Tier Gating + Auth + API Keys

- FastAPI `require_tier(min_tier)` middleware; Redis-cached tier check (5-min TTL)
- Authentik SSO: email/password + Google OAuth + GitHub OAuth
- 15-minute delay enforcement for paid tier (delivery is immediate via alert; API shows it +15min)
- API keys: `op_live_{UUID4_hex}`; bcrypt stored; 100 req/min rate limit; `X-RateLimit-*` headers

#### P3 Exit Gate

```
[ ] Founder: WhatsApp + Telegram + Pushover all delivering test signals correctly
[ ] Mode A founder digest: all 10 sections, no errors, MCX context included
[ ] Mode B paid email: within 5s of signal emit via Listmonk
[ ] Mode C trial email: top 3 only + "you missed X signals" CTA
[ ] Razorpay: subscribe → charge webhook → subscriber_status update → paid signals flowing
[ ] Trial hard gate: account disabled on day 8, upgrade email sent
[ ] 3-tier gating: trial user blocked from real-time signals (403 verified)
[ ] API keys: generate, authenticate, 100 req/min limit enforced
[ ] Authentik: email login + Google OAuth both working
[ ] Staging E2E: signup → trial → paid upgrade → alerts → cancellation → expiry
```

**After P3:** Full commercial pipeline built. Staged and ready for founder validation.

---

### FOUNDER — Personal Command Center ✅ Complete (entered 2026-06-14; exit gate passed 2026-06-15)

**Objective:** Make the system genuinely, powerfully useful to you personally as a trading intelligence terminal before any public user touches it. This phase is about YOUR edge — not the product.

---

#### Workstream 1 — Rich CLI Terminal Dashboard

Full-screen terminal (Python Rich library):
- **Top bar:** Nifty spot + % | BankNifty spot + % | India VIX | PCR | GEX ₹Cr | Time to expiry (d/h/m)
- **Left pane:** OI heatmap — ±10 strikes from ATM; CE bars red, PE bars green; max OI strike labeled "← wall"; GEX sparkline per strike
- **Center pane:** Live signal feed — last 20 signals color-coded by type; new signals blink 5s; press Enter for full detail popup with all 18 enrichment fields
- **Right pane:** FII/DII net running total; sector-level flow (IT/Banks/FMCG/Pharma/Auto/Metals); MCX commodity spot prices
- **Bottom bar:** All 7 broker health dots (green/red); last tick timestamp; latency median

Keyboard shortcuts: `1/2/3/4` switch underlying; `s` sort; `f` filter; `g` GEX detail view; `h` historical replay; `b` backtest REPL; `e` expiry calendar overlay; `m` MCX commodity view; `q` quit.

#### Workstream 2 — Backtest Engine

- **Signal replay:** replay historical Bhavcopy through classifier logic; get all signals for any date range
- **P&L attribution:** for each historical signal, look-ahead at +15min/+1h/+1d/+3d (Bhavcopy close prices); win rate, avg move, false positive rate
- **Strategy simulation:** combine signal filters (`OI_SPIKE AND PCR_EXTREME AND confidence >= 70`); frequency + subsequent move stats
- **Confidence calibration:** quarterly re-calibration of confidence weights based on backtest accuracy
- **Insider accuracy tracking:** track each insider's historical buy accuracy; weight INSIDER_BUY confidence by track record

#### Workstream 3 — Real-Time Options Greeks Calculator

Vectorized Black-Scholes (NumPy) across all near-the-money strikes for Nifty/BankNifty in < 10ms:
- Inputs: spot, strike, TTM (years), risk-free rate (6.5% RBI repo), IV from NSE option chain
- Outputs per strike: delta, gamma, theta, vega, rho for CE and PE
- Dashboard panels: ATM straddle combined greeks; "gamma flip" level (cumulative portfolio gamma = 0); theta burn per day to expiry; vega sensitivity (+1% IV → premium change)
- Alert: when spot crosses strike where gamma_per_lot > 2× average = GAMMA_SQUEEZE flag (Tier 0 only)

#### Workstream 4 — Pre-Earnings IV Analysis (Founder Full)

Full implementation of pre-earnings IV engine:
- Historical IV percentile at each past results announcement (build from backtest data)
- 5-day pre-earnings countdown with daily IV expansion rate
- "Implied move" computation: ATM straddle premium / stock price = market's expected ±% move
- Historical implied move vs actual move accuracy by company (track over time)
- Pre-earnings briefing in morning Telegram at T-3, T-1, expiry day

#### Workstream 5 — Thursday Expiry Automation

Wednesday 7 PM: BankNifty expiry brief (max pain, OI walls, PCR for Thursday expiry).
Thursday 8 AM: Full expiry setup briefing.
Thursday market hours: tightened signal thresholds (50K/min OI_VELOCITY, PCR extreme at 0.6/1.4).
2:30-3:30 PM: 10-minute max pain + OI wall updates.
3:31 PM: New series loaded, initial positioning data sent.

#### FOUNDER Exit Gate

```
[ ] CLI terminal launches in single command, all 5 panes rendering
[ ] 7 broker health indicators accurate in real time
[ ] MCX commodity prices visible in right pane
[ ] Greeks calculator computing ATM straddle Greeks per-tick
[ ] Pre-earnings IV analysis running for at least 3 upcoming results
[ ] Thursday expiry automation ran successfully on at least 1 real expiry day
[ ] Backtest engine replays 1-year OI_SPIKE history with directional accuracy stats
[ ] Pre-market brief arrives by 8:45 AM on 10 consecutive market days
[ ] Founder personally validates entire system for 10 consecutive market days
[ ] Zero critical pipeline failures in 10-day validation period
```

**After FOUNDER:** You own the most powerful personal F&O intelligence system available to any individual in India. Now monetize it.

---

### PAID — Public Paid Tier ✅ Built (entered 2026-06-15; build-complete per ADR-0024)

**Objective:** Open paid subscriptions. First non-beta paying subscriber onboarded. Alert delivery SLA met. Custom filter builder live.

> **Build status:** PAID.1 (15-min delay pipeline + universe filter), PAID.2 (custom filter builder), and PAID.3 (launch-validation e2e + load harness + `LAUNCH_CHECKLIST.md`) are all shipped — the paid software path is complete and test-covered. **PAID exit gate passed 2026-06-15 under ADR-0024 (build-complete).** Commercial go-live for the paid tier (3 real paying subscribers, 5-day delivery monitoring, ≥50% email open rate, Razorpay confirmed in production) is a separate, **non-blocking** milestone — the 🔒 items in [`LAUNCH_CHECKLIST.md`](./LAUNCH_CHECKLIST.md) — to be signed off whenever the tier is actually marketed; it does not block building TRIAL or the frontend.

#### Key Tasks

- Paid signal filter engine: per-subscriber filter evaluation < 10ms per 100 subscribers
- `subscriber_filters` table: instruments, signal_types, min_confidence, min_notional, option_types, expiry_types, PCR thresholds
- Filter preview: "based on this filter, X signals would have fired in last 7 days"
- Soft launch: 10 beta users (trusted connections) → 7/10 must rate signals useful before public launch
- SLA: email delivery < 5s P95; Telegram < 2s; system uptime 99% during market hours
- Grafana dashboards: signal throughput, delivery latency, subscriber count by tier, Redpanda lag, adapter tick rates

#### PAID Exit Gate

```
[ ] Paid filter engine routing signals to paid subscribers correctly
[ ] 15-minute API delay enforced (immediate alert delivery, delayed historical API)
[ ] Filter preview working with 7-day history
[ ] Beta: 10 users invited, 30-day trial, 7/10 rate signals useful
[ ] Alert latency P95: email < 5s, Telegram < 2s
[ ] Razorpay upgrade path working from trial email upgrade link
[ ] First real non-beta paid subscriber onboarded
[ ] Grafana: all key metrics visible, no alert breaches in 14 market days
```

**Revenue begins after PAID exit gate.**

---

### TRIAL — Free Trial Launch (7-Day Hard Gate) ✅ Built (2026-06-16)

**Objective:** Open public free trial. Conversion funnel validated. First organic trial→paid conversion measured.

#### Key Tasks

- Trial signup: email + name + ToS checkbox → Authentik account → 7-day timer starts → welcome email sent
- Day 1/5/7 email sequence with escalating urgency + "signals you missed" FOMO mechanic
- Hard paywall day 8: all data access blocked (402 Payment Required), account preserved for 30 days
- Referral: share code → referred user gets 14 days; referrer gets 1 free month on upgrade
- Conversion analytics: `flow.trial_events` table; daily funnel metrics in Grafana
- A/B subject line test via Listmonk

#### TRIAL Exit Gate

```
[ ] Signup → email verify → first digest within 24h working
[ ] Day 1/5/7 email sequence firing correctly
[ ] Hard paywall day 8: access blocked, verified in staging
[ ] Trial → Paid upgrade from upgrade email link working
[ ] "You missed X of Y signals" tease accurate
[ ] First 10 external trial signups onboarded
[ ] First organic trial → paid conversion (no incentives)
[ ] Trial conversion rate > 5% after first 30 days
```

---

## Part 2 — Frontend (UNLOCKED 2026-06-16 — TRIAL exit gate confirmed, Part 1 backend build-complete) 🟡 Active

> B-PLAN-1 is immutable: No frontend code, UI component, or web dashboard before backend is complete.
> **Gate satisfied 2026-06-16:** all Part 1 backend phases (P0→TRIAL) are build-complete (phase-gatekeeper
> ADVANCE). Frontend work is now permitted. **FE1 — Web Dashboard and FE2 — PDF Reports are both
> build-complete (2026-06-16); FE3 — Alert Management UI build-complete (FE3.1–FE3.4, 2026-06-17), exit gate passed
> (phase-gatekeeper ADVANCE 2026-06-17) — now in the final phase, Scale (P5).**

| Phase | Name | Exit Gate |
|---|---|---|
| **FE1** | Web Dashboard | ✅ Built (2026-06-16) — Next.js + Authentik BFF SSO (FE1.1/FE1.4); tier-gated read endpoints + SSE feed (FE1.2); SSR scaffold + SEO/AEO/GEO + frontend CI (FE1.3); real-time signal feed view + SSE client (FE1.5); dashboard views (OI heatmap, VIX/PCR/GEX/max-pain, option chain) + tier-aware locked UI + a11y (FE1.6). All server-side tier-gated (B-CMP-3), descriptive-only (B-AI-1), no client secrets (B-SEC-1) |
| **FE2** | PDF Reports | ✅ Built (2026-06-16) — Weekly F&O intelligence PDF (WeasyPrint, ADR-0026); Sunday 19:00 IST cron to send-time-confirmed paid subscribers; covers week's top order-flow detections, expiry max-pain, FII/DII summary. FE2.1–FE2.3 Done; descriptive-only + source-cleared + tier-gated + INSERT-only audit. PDF binary attachment to Listmonk deferred |
| **FE3** | Alert Management UI | ✅ Built (FE3.1–FE3.4 Done 2026-06-17, ADR-0027) — filter builder over the PAID.2 backend, tier-gated signal-history browse, read-only delivery-preferences + dashboard nav. Final Part 2 frontend phase; exit gate PASSED (phase-gatekeeper ADVANCE 2026-06-17) → Scale (P5) |
| **P5** | Scale | Break-even (~100 paid subscribers) crossed; stable under weekly expiry volume spikes; TRIAL→PAID conversion > 10%; SLA maintained at scale |

---

## P5 — Scale Phase Production Roadmap

> Step catalog forged 2026-06-18, upgraded to production grade (ADR-0038). Current step: P5.H1. Concrete steps and commit templates in [`PLAYBOOK.md`](./PLAYBOOK.md) §"P5 — Money-Core Production Execution Order".

### Execution Order (money-core-first, per ADR-0038)

| Group | Steps | Capability |
|---|---|---|
| **Hardening** | P5.H1 → P5.H5 → P5.H2-rest → P5.H4 | Compliance-critical fixes (BUG-14..22), CI trust (BUG-41), engine correctness (BUG-23/26/27), billing/auth/runtime (BUG-35..40) |
| **Edge (money-core)** | P5.G1 → P5.G2 → P5.G6 → P5.G5 | Production backtest + FnoCostModel (P5.G1); multi-broker manual-confirm hand-off (P5.G2, ADR-0034); god-mode access (P5.G6); confidence calibration (P5.G5, ADR-0037) |
| **Platform** | P5.G3 → P5.G4 → P5.G7 | Multi-provider AI narrative backends (P5.G3, ADR-0035); backend observability (P5.G4, ADR-0036); caching/perf hardening (P5.G7) |
| **Frontend Excellence** | P5.F1–F8 | Design system, TanStack Query, error boundaries, RHF+zod forms, WCAG-AA, IST/₹ formatting, Playwright/axe CI, CSP/CSRF |
| **Validate + Run-path** | P5.G8, P5.1–3, P5.4 | End-to-end validation; containerise API (`op api`); Authentik OIDC blueprint + founder bootstrap; landing login link + `docs/TUTORIAL.md` |
| **Cockpit** | P5.5–10 | Founder god-mode cockpit web UI (ADR-0029, Swiss light/red, extends ADR-0025) |
| **Capstone** | P5.11 | Refresh `docs/USER_MANUAL.md` against finished cockpit (ADR-0033 Definition of Done) |

### Landed as of 2026-06-18 (commit 38d04b8, feat/p5-h2-engine)

- Versioned `[confidence]` section in `services/classifier/config/thresholds.toml` — single source of truth for Rust classifier, Python `ConfidenceEngine`, and backtest.
- BUG-24 fixed: FII alignment now computed from signal direction + live flow (was silently damping every signal ~15%).
- BUG-25 fixed: PCR very-extreme band read from config, not hardcoded 0.4/1.6.
- PRB-013 stays open until BUG-23/26/27 also remediated.

---

## Signal Availability by Tier

| # | Signal | FOUNDER (T0) | PAID (T1) | TRIAL (T2) |
|---|---|---|---|---|
| 1 | OI_SPIKE | ✅ Real-time | ✅ EOD + Real-time | ✅ EOD, NIFTY+BN only |
| 2 | OI_VELOCITY | ✅ Real-time | ✅ Real-time | ❌ |
| 3 | OI_DRAIN | ✅ Real-time | ✅ Real-time | ❌ |
| 4 | PCR_EXTREME | ✅ Real-time | ✅ 15-min delay | ❌ |
| 5 | PCR_TREND | ✅ Real-time | ❌ | ❌ |
| 6 | SWEEP | ✅ Real-time | ❌ | ❌ |
| 7 | BLOCK_DEAL | ✅ Real-time | ✅ Real-time | ✅ EOD, NIFTY+BN only |
| 8 | BULK_DEAL | ✅ Real-time | ✅ Real-time | ✅ EOD, NIFTY+BN only |
| 9 | GEX_FLIP | ✅ Real-time | ❌ | ❌ |
| 10 | GEX_EXTREME | ✅ Real-time | ❌ | ❌ |
| 11 | MAX_PAIN_DIVERGENCE | ✅ Real-time | ✅ Expiry day only | ❌ |
| 12 | INDIA_VIX_SPIKE | ✅ Real-time | ✅ Real-time | ❌ |
| 13 | INDIA_VIX_THRESHOLD | ✅ Real-time | ✅ Real-time | ❌ |
| 14 | IV_PERCENTILE_EXTREME | ✅ Real-time | ✅ Real-time | ❌ |
| 15 | PUT_WRITING | ✅ Real-time | ✅ Real-time | ❌ |
| 16 | CALL_WRITING | ✅ Real-time | ✅ Real-time | ❌ |
| 17 | SHORT_COVER | ✅ Real-time | ✅ Real-time | ❌ |
| 18 | LONG_UNWIND | ✅ Real-time | ✅ Real-time | ❌ |
| 19 | FII_CAPITULATION | ✅ Real-time | ✅ Real-time | ❌ |
| 20 | FII_ACCUMULATION | ✅ Real-time | ✅ Real-time | ❌ |
| 21 | INSIDER_BUY | ✅ Real-time | ✅ Weekly digest | ❌ |
| 22 | DELIVERY_SPIKE | ✅ Real-time | ✅ EOD | ❌ |
| 23 | SECTOR_ROTATION | ✅ Real-time | ❌ | ❌ |
| 24 | EXPIRY_SETUP | ✅ Real-time | ✅ Thursday only | ❌ |
| 25 | YOUTUBE_SENTIMENT | ✅ Real-time | ❌ | ❌ |
| Bonus | COMMODITY_CORRELATION (MCX) | ✅ Real-time | ❌ | ❌ |
| Bonus | GAMMA_SQUEEZE (Greeks) | ✅ Real-time | ❌ | ❌ |
| Bonus | PRE_EARNINGS_IV (IV engine) | ✅ Real-time | ❌ | ❌ |

**Paid tier core signals (12):** OI_SPIKE, OI_VELOCITY, OI_DRAIN, PCR_EXTREME, BLOCK_DEAL, BULK_DEAL, MAX_PAIN_DIVERGENCE (expiry day), INDIA_VIX_SPIKE, INDIA_VIX_THRESHOLD, IV_PERCENTILE_EXTREME, PUT_WRITING, CALL_WRITING, SHORT_COVER, LONG_UNWIND, FII_CAPITULATION, FII_ACCUMULATION, INSIDER_BUY (weekly), DELIVERY_SPIKE, EXPIRY_SETUP (Thu)

---

## The Jugaad Cost Advantage

| Data Category | Commercial Cost | Jugaad Method | Jugaad Cost |
|---|---|---|---|
| Real-time NSE F&O feed | ₹2,000–5,000/month (TrueData/GDF) | 7 broker APIs (free with accounts) | ₹0 |
| Option chain API | ₹999/month (Sensibull) | NSE hidden JSON API | ₹0 |
| MCX commodity feed | ₹1,500/month | Kite/Shoonya MCX segment | ₹0 |
| BSE data | ₹2,000/month | BSE hidden JSON API | ₹0 |
| TV news intelligence | ₹10,000/month | youtube-transcript-api (MIT) | ₹0 |
| Social sentiment | ₹20,000/month | Reddit PRAW + Twitter free | ₹0 |
| Alternative data | ₹50,000/month | POSOCO + IMD + NPCI (open data) | ₹0 |
| Insider trading data | ₹15,000/month | BSE disclosures (statutory public) | ₹0 |
| Messaging infra | ₹8,000/month (Confluent Cloud) | Redpanda (Docker) | ₹0 |
| DB + cache + storage | ₹15,000/month (cloud SaaS) | ClickHouse + Valkey + MinIO (Docker) | ₹0 |
| LLM API | ₹10,000/month (OpenAI) | Ollama + Qwen2.5 (local) | ₹0 |
| *Total* | *₹1,33,500+/month* | *Jugaad Stack* | *₹0/month* |

At ₹999/month subscription, that savings covers 133 paying subscribers — **pure profit margin.**

---

## Financial Model (Simple)

| Milestone | Subscribers | MRR | Status |
|---|---|---|---|
| P0 complete | 0 | ₹0 | Founder personal use |
| PAID launch | 3 (beta) | ₹0 (free beta) | Validation |
| TRIAL launch | 10 trial, 1–2 paid | ₹499–999 | First revenue |
| Break-even (P5) | ~100 paid | ₹49,900–99,900 | Self-sustaining |
| Target Year 1 | 200–500 paid | ₹1–5 lakh/month | Solo founder income |

Subscriber cost structure: ₹0 marginal data cost. Hosting: ~₹2,000–3,000/month (self-hosted VPS). Break-even at ~3–5 paid subscribers.

---

## Open Problems (Critical Path)

| PRB | Description | Blocks |
|---|---|---|
| PRB-002 | NSE JSON API ToS review | P0.8 ship gate |
| PRB-003 | Kite Connect redistribution ToS | Paid Tier launch gate |

Both PRBs resolved by P0.8 with "derived signals only — no raw data redistribution" approach. ADRs filed. Both brokers and NSE permit derived analytics products.

---

*ROADMAP v2.0 · India pivot · ITER-002 · 7-broker god-tier · ₹0 jugaad stack · Founder is the product.*
