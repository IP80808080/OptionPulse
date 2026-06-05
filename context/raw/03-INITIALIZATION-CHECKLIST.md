# OptionPulse — Initialization Checklist (India Pivot, v0.2.0)

> Ordered day-0 to day-30 task list. The ordering matters: broker account setup comes first because
> API access needs activation time. Each broker takes 1-5 business days for full KYC + API activation,
> so all five must be started simultaneously on day 0.

---

## Table of Contents

- [Day 0 — Broker Account Setup (Start Immediately)](#day-0--broker-account-setup-start-immediately)
- [Days 1-3 — Repository and Dev Stack](#days-1-3--repository-and-dev-stack)
- [Days 4-7 — Data Foundation](#days-4-7--data-foundation)
- [Days 8-14 — Pipeline Skeleton and Schema](#days-8-14--pipeline-skeleton-and-schema)
- [Days 15-21 — Classifier and Signals](#days-15-21--classifier-and-signals)
- [Days 22-30 — Personal Alerts and Validation](#days-22-30--personal-alerts-and-validation)
- [Master Checklist](#master-checklist)

---

## Day 0 — Broker Account Setup (Start Immediately)

> CRITICAL: These applications take 1-5 business days each for full API activation after KYC
> approval. Start all five simultaneously. You cannot run the multi-broker jugaad stack until at
> least Zerodha and one fallback broker are active. Nothing else on this list blocks you more than
> broker activation time.

Open accounts at ALL 5 brokers simultaneously:

- [ ] Open Zerodha account at zerodha.com — complete KYC with Aadhaar + PAN
- [ ] Once Zerodha account is active, activate Kite Connect API at developers.kite.trade — get API key + secret (one-time ₹2,000 activation fee as of 2025; verify current pricing)
- [ ] Open Upstox account at upstox.com — complete KYC
- [ ] Once Upstox is active, activate Upstox API v2 at upstox.com/developer — generate API key
- [ ] Open Dhan account at dhan.co — complete KYC
- [ ] Once Dhan is active, activate Dhan Developer API at dhanhq.co/docs — get client ID + access token
- [ ] Open Fyers account at fyers.in — complete KYC
- [ ] Once Fyers is active, activate Fyers API v3 at myapi.fyers.in — get app ID + secret
- [ ] Open Angel One account at angelone.in — complete KYC
- [ ] Once Angel One is active, activate SmartAPI at smartapi.angelone.in — get API key + TOTP secret

Also Day 0 — these have no wait time:

- [ ] Register Telegram app at my.telegram.org — obtain API_ID and API_HASH (needed for Telegram monitoring and founder alerts)
- [ ] Register WhatsApp Business account or obtain a WhatsApp API sandbox token (for founder-tier personal alerts)
- [ ] Browse nseindia.com with browser DevTools open — inspect the session cookie header (typically `nsit` + `nseappid`) that option chain endpoints require; document the pattern in `docs/` before writing any scraper
- [ ] Read PRB-002 (NSE data redistribution ToS) in `docs/DECISIONS.md` before writing any commercial redistribution code — NSE option chain data carries usage restrictions
- [ ] Read PRB-003 (Kite Connect ToS) — Kite WebSocket data has per-subscriber constraints; EOD/Bhavcopy is public domain and unrestricted

---

## Days 1-3 — Repository and Dev Stack

> Completed when: a push to the repo triggers a green CI run on the self-hosted Gitea Actions runner,
> and `docker compose ps` shows every service healthy.

- [ ] Initialize repo on self-hosted Gitea instance
- [ ] Add `.gitignore` (include `.env`, `*.pem`, `*.key`, `secrets/`), `README.md`, and `docs/` directory skeleton
- [ ] Read `docs/PLAYBOOK.md` — the authoritative step catalog with commit templates for every PLAYBOOK step
- [ ] Bring up the dev stack: `docker compose up -d` — services include Postgres, ClickHouse, Redpanda, Valkey, Ollama, Listmonk, Prometheus, Grafana, Loki
- [ ] Register the Gitea Actions self-hosted runner (provides unlimited CI minutes with no GitHub dependency)
- [ ] Commit a trivial CI pipeline (lint + test) and confirm it runs green on the self-hosted runner
- [ ] Set up Prometheus + Grafana + Loki dashboards — empty panels are fine, but the plumbing must be wired so metrics flow from day one
- [ ] Configure secret manager (Vault or Docker Secrets) — never store broker API keys in `.env` files committed to the repo (B-SEC-1)
- [ ] Create initial ClickHouse schema for `flow_events` table — see `06-DATA-MODEL.md`
- [ ] Create Postgres schema for `subscribers`, `status_attestations`, `audit_log` — `status_attestations` and `audit_log` are append-only (B-CMP-2)

---

## Days 4-7 — Data Foundation

> Completed when: Bhavcopy for the last 5 years is loaded into ClickHouse, a manual option chain
> fetch works from the command line, and a Kite WebSocket test connection streams at least one tick.

- [ ] Download NSE Bhavcopy CSV archives for the past 5 years from nseindia.com/all-reports — these are public domain, no ToS issues
- [ ] Write a Bhavcopy parser and bulk-load historical data into ClickHouse `bhavcopy_eod` table
- [ ] Schedule a daily Bhavcopy cron job at 18:30 IST (after NSE uploads the day's file) to keep the table current
- [ ] Download NSE Bulk Deal and Block Deal CSVs from nseindia.com — load into `bulk_block_deals` table; schedule daily cron
- [ ] Write an NSE option chain fetcher: send a GET to the hidden JSON endpoint with the required session cookies; parse the JSON; store raw response in MinIO before parsing
- [ ] Test Kite WebSocket connection using the Kite Connect Python client with the activated API credentials; stream one ticker (NIFTY 50 index) and log 10 ticks to confirm connectivity
- [ ] Test Upstox WebSocket as fallback — connect and stream the same ticker; confirm data parity with Kite
- [ ] Document the NSE session cookie refresh procedure — cookies expire every few hours; the scraper must obtain a fresh session before each option chain pull
- [ ] Write a MinIO raw-feed archiver: every raw API response (Kite tick, option chain JSON, Bhavcopy CSV) is stored at `raw-feed/{source}/{date}/{timestamp}.{ext}` before any parsing or transformation

---

## Days 8-14 — Pipeline Skeleton and Schema

> Completed when: a simulated OI_SPIKE event flows from the classifier through Redpanda and is
> consumed by the delivery service skeleton, logged with a timestamp.

- [ ] Update ClickHouse schema for Indian F&O specifics: add `symbol` (e.g., `NIFTY26JUN24000CE`), `expiry_date`, `strike`, `option_type` (CE/PE), `lot_size`, `exchange` (NSE/BSE) columns to `flow_events`
- [ ] Create Redpanda topic `flow.events` with appropriate retention (7 days raw, then ClickHouse is source of truth)
- [ ] Build the ingestion service skeleton (Python/asyncio): consume from Kite WebSocket, validate ticks, publish to `flow.events` topic
- [ ] Add schema validation and a quarantine path for malformed messages — malformed ticks go to `flow.events.quarantine` topic with an alert
- [ ] Build the multi-broker failover logic: if Kite WebSocket disconnects, switch to Upstox within 5 seconds; log each failover event to `audit_log`
- [ ] Implement the Kite session token daily refresh: Kite tokens expire at midnight IST; a cron job at 07:00 IST must obtain a fresh token via the Kite login API and store it in the secret manager
- [ ] Build the delivery service skeleton: consume `flow.events`, log structured events — no real channels yet, just structured stdout for validation
- [ ] Instrument ingestion: Prometheus metrics for tick rate, gap count, parse error rate, failover count
- [ ] Test multi-broker failover: manually disconnect Kite; confirm Upstox picks up within the 5-second SLA

---

## Days 15-21 — Classifier and Signals

> Completed when: OI_SPIKE, PCR_EXTREME, and BULK_DEAL signals are generated from live Bhavcopy
> data, written to ClickHouse, and visible in a Grafana panel.

- [ ] Implement OI_SPIKE classifier: compute OI change vs 20-day average OI for the same strike; flag when change exceeds 2 standard deviations; normalize by average daily OI to avoid fixed-threshold noise
- [ ] Implement PCR_EXTREME classifier: compute Put-Call Ratio from option chain OI; flag when PCR exceeds configurable thresholds (default: above 1.5 or below 0.6)
- [ ] Implement BULK_DEAL and BLOCK_DEAL classifiers: parse NSE bulk/block deal CSVs; map to the `bulk_block_deals` table; emit signals when a qualifying deal is detected
- [ ] Implement OI_VELOCITY classifier: rate of OI change (OI now vs OI 15 minutes ago) normalized per ticker; catches slow accumulation that OI_SPIKE misses
- [ ] Implement INDIA_VIX_SPIKE classifier: India VIX from NSE option chain JSON; flag spikes above configurable threshold (default: single-day move > 10%)
- [ ] Add confidence score to every classified event (0.0-1.0); events below 0.5 confidence go to a review queue rather than delivery
- [ ] Connect classifier output to ClickHouse persistence: each signal becomes a row in `flow_events` with all classification metadata
- [ ] Add classifier metrics to Prometheus: signal type distribution, confidence histogram, drop rate, processing latency
- [ ] Write the advice-filter: deterministic regex + keyword scan that blocks any narrative containing advisory language — see `04-COMPLIANCE-PLAYBOOK.md` for the BANNED word list and adversarial test battery (B-AI-1)

---

## Days 22-30 — Personal Alerts and Validation

> Completed when: at least 5 distinct signal types are firing each market day, a Telegram message
> arrives within 30 seconds of signal generation, and the Grafana dashboard shows all green.
> This is the P0 exit gate for the FOUNDER tier.

- [ ] Wire the delivery service to Telegram: send formatted signal alerts to the founder personal Telegram chat using the Bot API; include symbol, signal type, confidence, and structured data — no advisory language (B-AI-1)
- [ ] Wire WhatsApp delivery for founder tier: use the WhatsApp API or a Twilio sandbox to send a plain-text alert; same formatting rules apply
- [ ] Connect Listmonk for email delivery: configure SMTP credentials in the secret manager (B-SEC-1); write the daily EOD digest template using Bhavcopy data; send a test email to the founder account
- [ ] Implement tier gating at the delivery layer: FOUNDER gets all 25 signal types with real-time delivery; TRIAL gets EOD signals only (B-CMP-3); gate is enforced in the delivery service, not just in the UI
- [ ] Set up the CLI terminal display: a terminal dashboard (rich/textual) showing the last 20 signals in real time, confidence scores, and a mini Grafana embed link
- [ ] Run for 5 consecutive market days and validate: at least 5 different signal types fire each day; no false positives obvious from visual inspection; no advisory language in any alert (audit the Telegram history)
- [ ] Document any NSE scraping blocks encountered and the fallback procedure used (Kite REST option chain endpoint)
- [ ] Perform a P0 exit gate review: OI_SPIKE, PCR_EXTREME, BULK_DEAL, OI_VELOCITY, INDIA_VIX_SPIKE all working; founder personal alert working; advice-filter passing adversarial battery; no hardcoded secrets; append-only tables intact

---

## Master Checklist

| # | Task | Day Range | Blocks Progress? |
|---|---|---|:---:|
| 1 | Open all 5 broker accounts simultaneously | Day 0 | Yes — API activation takes 1-5 days |
| 2 | Activate Kite Connect API (primary data source) | Day 0 | Yes — longest pole in broker setup |
| 3 | Read NSE ToS (PRB-002) + Kite ToS (PRB-003) | Day 0 | Yes — regulatory, must precede redistribution code |
| 4 | Register Telegram API credentials | Day 0 | No |
| 5 | Repo + Gitea + dev stack + CI runner | Days 1-3 | Yes |
| 6 | ClickHouse + Postgres schema (append-only tables) | Days 1-3 | Yes |
| 7 | Secret manager configured — no plaintext secrets | Days 1-3 | Yes (B-SEC-1) |
| 8 | Bhavcopy 5-year historical load | Days 4-7 | Yes |
| 9 | NSE option chain fetcher + session cookie handling | Days 4-7 | Yes |
| 10 | Kite WebSocket test connection | Days 4-7 | Yes |
| 11 | MinIO raw-feed archiver | Days 4-7 | No, but strongly recommended before pipeline |
| 12 | Redpanda topic + ingestion service skeleton | Days 8-14 | Yes |
| 13 | Multi-broker failover logic | Days 8-14 | Yes |
| 14 | Kite session token daily refresh cron | Days 8-14 | Yes — tokens expire at midnight IST |
| 15 | OI_SPIKE classifier | Days 15-21 | Yes — first signal type |
| 16 | PCR_EXTREME + BULK_DEAL classifiers | Days 15-21 | Yes |
| 17 | Advice-filter + adversarial test battery | Days 15-21 | Yes (B-AI-1) — regulatory, not optional |
| 18 | Telegram founder alert wired | Days 22-30 | Yes — personal validation |
| 19 | Listmonk email delivery configured | Days 22-30 | Yes |
| 20 | Tier gating enforced at delivery layer | Days 22-30 | Yes (B-CMP-3) |
| 21 | 5 market days of live validation | Days 22-30 | Yes — P0 exit gate |

> Items 3 and 17 are the two that can sink the project (regulatory and compliance respectively).
> Treat them as hard blockers. Items 1 and 2 are the only time-constrained items — broker activation
> cannot be accelerated by writing better code. Start them first.

---

*OptionPulse Initialization Checklist v2.0 (India Pivot, ITER-002). Order is the point.*
