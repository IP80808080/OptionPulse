# GLOSSARY — Ubiquitous Language

> Owns domain terms. Every **BOLD-CAPS** domain term used anywhere must be defined here (INV-8).

| Term | Definition |
|---|---|
| **NSE** | National Stock Exchange of India — primary exchange for F&O trading. F&O instruments: Nifty 50, Bank Nifty, Nifty Fin Service, Nifty Midcap, and ~180 stock F&O. |
| **BSE** | Bombay Stock Exchange — secondary exchange, primarily equity; some F&O instruments. |
| **BSE Hidden JSON APIs** | Undocumented but publicly accessible JSON endpoints on BSE's website (api.bseindia.com); parallel to NSE hidden APIs; provides bulk deals, insider data, corporate announcements. No auth required; scraped with standard HTTP headers. |
| **SEBI** | Securities and Exchange Board of India — the market regulator. Equivalent role to SEC+FINRA for our compliance purposes. Governs investment advisers, research analysts, and market conduct. |
| **Kite Connect** | Zerodha's official trading and market data API. Free for Zerodha account holders. Provides WebSocket streaming, REST snapshots, and historical data for all NSE instruments. |
| **Zerodha Kite** | India's largest retail broker by active clients. Kite Connect API provides real-time WebSocket streaming + REST API. Free for account holders. Primary real-time data source. |
| **Bhavcopy** | NSE's daily end-of-day data file (CSV). Contains OHLCV, OI, delivery % for all instruments including F&O. Free, public, no auth. Published at market close (~6pm IST). The foundation of the free tier. |
| **NSE Option Chain** | NSE publishes live option chain data (OI, volume, LTP, IV, greeks) for all F&O instruments at nseindia.com/option-chain. Scrapable. Updates every 3 minutes during market hours. |
| **CE / PE** | Call option (CE) and Put option (PE) — Indian F&O notation. Equivalent to US Call/Put. |
| **OI (Open Interest)** | Number of outstanding F&O contracts. Key signal: OI addition = new positions being built; OI reduction = positions being unwound. NSE Bhavcopy provides daily OI changes. |
| **OI spike** | Abnormal increase in OI for a specific strike/expiry — typically 5x or more of 5-day average OI addition. Signal of institutional positioning. |
| **OI Velocity** | Rate of change of open interest, measured in lots per minute (not the total OI level). Threshold for OI_VELOCITY signal: > 1 lakh contracts/minute for index options. Fastest signal in the system — fires within seconds of an intraday accumulation event. Requires live WebSocket (Kite Connect). |
| **PCR (Put/Call Ratio)** | Total put OI divided by total call OI for an instrument or index. PCR < 0.5 = extreme call-heavy positioning (contrarian bearish reading); PCR > 1.5 = extreme put-heavy positioning (contrarian bullish reading). NSE publishes PCR data free. Used in PCR_EXTREME and PCR_TREND signals. |
| **India VIX** | India's volatility index (similar to CBOE VIX). Published by NSE free at nseindia.com/market-data/indiavix. Measures 30-day implied volatility of Nifty 50 options. VIX > 20 = high fear. |
| **Bulk deal** | A trade in which over 0.5% of the total shares of a listed company are bought/sold in a single transaction. Required to be disclosed to exchanges. NSE/BSE publish daily bulk deal data free. |
| **Block deal** | A trade executed on the "block deal window" (8:45am–9:00am IST) in a minimum of 5 lakh shares or Rs 5 crore. Disclosed immediately. NSE/BSE publish free. |
| **FII/FPI** | Foreign Institutional Investor / Foreign Portfolio Investor. Their daily buy/sell flows are publicly disclosed by SEBI and exchanges. Major market mover — high FII buying is bullish for broader indices. |
| **DII** | Domestic Institutional Investor (mutual funds, insurance companies, etc.). Their flows offset FII flows. SEBI/exchange disclose daily. |
| **Lot size** | Standard contract quantity for Indian F&O. E.g., Nifty lot = 75 contracts, BankNifty lot = 30 contracts, varies by underlying. Premium is LTP x lot_size x number_of_lots. |
| **Expiry series** | Indian F&O has weekly (current week) and monthly expiries. Weekly: every Thursday. Monthly: last Thursday of month. LEAPS exist but illiquid. |
| **0DTE equivalent** | Weekly expiry options — Bank Nifty every Thursday, Nifty every Thursday. Near-expiry options traded on expiry day are the Indian equivalent of US 0DTE. |
| **SWEEP** | Aggressive institutional option buying pattern: 3+ rapid fills across multiple strikes in the same underlying within 60 seconds. Indian equivalent of dark pool prints — signals urgency/conviction by a large participant. Signal type 6 of 25. |
| **BLOCK** | A large single-fill trade, flagged relative to the instrument's own volume/OI context. |
| **ATM Straddle** | An options position consisting of a call and a put at the same at-the-money strike price and expiry. Used to play IV expansion (buy straddle before event) or IV crush (sell straddle before results). Key component of EXPIRY_SETUP and IV_PERCENTILE_EXTREME signals. |
| **IV Crush** | Sharp collapse in implied volatility immediately after a binary event (earnings, RBI policy, budget). ATM straddle premium contracts sharply regardless of the underlying price direction. Opportunity: sell straddle before results, close after IV normalizes. |
| **IV percentile** | Implied volatility percentile (0–100) for a given underlying. Derived by ranking the ATM IV against all IVs across the current options chain. Accuracy: +/-2–5 percentile points vs a dedicated rolling-baseline feed. |
| **IV Rank (IVR)** | Current IV expressed as a percentile of its own 1-year historical IV range. Formula: (Current IV − 1Y Low IV) / (1Y High IV − 1Y Low IV) × 100. IVR > 80% = expensive options; IVR < 20% = cheap options. Drives IV_PERCENTILE_EXTREME signal. |
| **Layer 1 (India)** | EOD-based signals from NSE Bhavcopy + option chain + bulk/block deals. No account needed. Powers free tier. Latency: end-of-day. |
| **Layer 2 (India)** | Real-time signals via Zerodha Kite WebSocket. Requires Kite account (free). Powers paid tier. Latency: sub-second. |
| **DATA_VENDOR** | Environment variable controlling which MarketDataProvider implementation is active. Valid values: `kite` (Zerodha Kite live), `upstox`, `dhan`, `nse_free` (Bhavcopy + NSE scrape, zero cost), `nse_direct`. The single swap point — changing this + the API key is all cutover requires. |
| **nse_free** | The free stack for Indian data. Uses NSE Bhavcopy (EOD), NSE option chain scraper, NSE bulk/block CSV downloads. Zero cost, no account needed. Powers the free tier. |
| **MarketDataProvider** | The vendor-agnostic abstract base class in `services/ingestion/market_data/base.py`. All application code depends on this protocol; no code depends on a concrete adapter. |
| **Max Pain** | The option strike price at which total option seller (writer) losses are minimized at expiry. The market exhibits gravitational pull toward max pain on expiry day as market makers hedge. Used in MAX_PAIN_DIVERGENCE signal (spot > 200 pts from max pain = mean-reversion setup). |
| **yfinance India** | yfinance Python library using .NS suffix (NSE) or .BO suffix (BSE) for Indian stocks. E.g., `yf.Ticker("RELIANCE.NS")`. Free, good for historical EOD data and basic fundamentals. |
| **NSEpy** | Open-source Python library for NSE historical data download. GitHub: nsepy. Free. |
| **NsePython** | Open-source Python NSE data library with option chain support. GitHub. Free. |
| **Listmonk** | Self-hosted email newsletter and transactional email platform (MIT). Used for free tier daily digest and paid alert emails. Runs in Docker stack. |
| **ADR** | Architecture Decision Record (lives in DECISIONS.md). |
| **Alice Blue ANT API** | Failover #6 broker API (Alice Blue brokerage). Advantages: unlimited WebSocket instrument subscriptions (no per-connection cap), MCX commodity segment support, zero brokerage on delivery trades. Free with an Alice Blue demat account. Adds commodity correlation capability to Jugaad Stack. |
| **PRB** | Problem record (lives in PROBLEM_LOG.md). |
| **ITER** | Iteration id (owned by CONTROLLER.md). |
| **FLOW** | The orchestrator doc — the one file you talk to (when/sequence). |
| **CONTROLLER** | The doc that keeps all docs consistent (one fact, one home). |
| **BOUNDARIES** | The enforceable constitution — hard/soft limits FLOW checks. |
| **PLAYBOOK** | The step catalog + current-step pointer that drives `/flow next`. |
| **Redpanda** | Kafka-compatible event stream broker; used for the flow.events pipeline. |
| **Valkey** | Redis-compatible in-memory store (open-source Redis fork); used for hot cache and dedup. |
| **Authentik** | Self-hosted identity provider / SSO; governs service-to-service and user auth. |
| **ClickHouse** | Column-oriented OLAP database; stores flow.events (MergeTree, partitioned by month). |
| **Commodity Correlation** | Derived signal: MCX commodity F&O moves used to predict next-session equity sector moves. Examples: CRUDEOIL OI_SPIKE → ONGC/BPCL options setup; GOLD OI_DRAIN → jewellery/mining sector reversal signal. Enabled by Alice Blue ANT API and Shoonya API MCX feeds. Tier 0 only. |
| **MinIO** | S3-compatible self-hosted object storage; cold archive for replay and backfill. |
| **Gitea** | Self-hosted Git service + CI (Actions runner); zero metered CI minutes. |
| **Ollama** | Open-source local LLM runtime. Runs Llama3, Mistral, Qwen, and others locally at zero API cost. Default AI backend for OptionPulse dev (`AI_MODE=ollama`). |
| **Operator Pattern** | Coordinated buy/tip recommendations appearing in multiple public Telegram financial channels within a short time window — a classic pump-and-dump precursor. Detected by TelegramIntelAdapter using timing correlation and symbol co-occurrence. Flagged as a risk signal in flow.events, not a trading recommendation. Tier 0 only. |
| **JUGAAD** | The OptionPulse frugal/clever data stack — a curated set of legal, free, and unconventional data sources that replicate what commercial platforms spend ₹1–2L/month on, at near-zero cost. Documented in `docs/JUGAAD.md`. Named after the Indian concept of creative resourcefulness. |
| **Jugaad Stack** | OptionPulse's legal, creative data acquisition approach combining 7 broker APIs (Zerodha, Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue) + NSE/BSE hidden APIs + MCX feeds + YouTube/Telegram/Reddit/Twitter alternative data. Total commercial value: ₹2.17L+/month. Recurring cost: ₹0/month. |
| **JUGAAD STACK** | The full set of data acquisition techniques: multi-broker API multiplier, NSE hidden JSON APIs, free API tier stacking, YouTube transcript intelligence, Telegram public channel monitoring, Reddit/Twitter sentiment, and unconventional alternative data (POSOCO, IMD, NPCI, gem.gov.in, MCA21). |
| **YOUTUBE_SENTIMENT** | Signal type (signal 25 of 25). Triggered when a YouTube transcript from ET Now, Zee Business, CNBC-TV18, or Bloomberg Quint contains a named NSE symbol paired with an analyst recommendation, target price, or results commentary. Extracted by `youtube-transcript-api` (MIT). |
| **TELEGRAM_MENTION** | Derived signal from Telethon monitoring of public Telegram channels. Triggered when a public financial news channel mentions an NSE trading symbol. Legal: reading public channels only, no private groups. |
| **REDDIT_MENTION** | Derived signal from PRAW monitoring of Indian investor subreddits (r/IndianStreetBets, r/DalalStreetTalks). Used as retail sentiment context, not a primary signal. |
| **POSOCO** | Power System Operation Corporation — Indian government body that publishes daily electricity generation data by regional grid. Used as an industrial activity proxy for metals, cement, and power sector signals. |
| **GEX (Gamma Exposure)** | Net dealer gamma position derived from the full option chain, recomputed every 3 minutes. Positive GEX = dealers are net long gamma → they sell rallies and buy dips → volatility suppression. Negative GEX = dealers are net short gamma → they buy rallies and sell dips → volatility amplification. Foundation of GEX_FLIP and GEX_EXTREME signals. |
| **GEX_FLIP** | Signal type 9 of 25. Gamma Exposure (GEX) crossing zero — market maker net gamma shifts from positive (dealer-long, volatility-suppressing) to negative (dealer-short, volatility-amplifying). A regime change signal. |
| **GEX_EXTREME** | Signal type 10 of 25. Gamma Exposure at a 52-week extreme. Extreme positive GEX → suppressed volatility; extreme negative GEX → explosive move conditions. |
| **GIFT Nifty** | GIFT City (Gujarat International Finance Tec-City) Nifty futures contract traded on NSE IFSC exchange in GIFT City SEZ. Trades from 6 AM IST to 3:30 AM IST next day. Used as proxy for overnight global sentiment and expected Nifty opening gap. Previously known as SGX Nifty. |
| **MAX_PAIN_DIVERGENCE** | Signal type 11 of 25. Spot price of Nifty/BankNifty diverges more than 200 points from max pain (the strike at which the most options expire worthless). Gravitational mean-reversion signal around expiry. |
| **MCX** | Multi Commodity Exchange of India — the country's largest commodity derivatives exchange. Key instruments: CRUDEOIL (barrel), GOLD (10g), SILVER (1kg), NATURALGAS (mmBtu). Trading hours: 9:00 AM – 11:55 PM IST (extended beyond equity market hours). MCX feeds available via Shoonya and Alice Blue broker APIs. Enables Commodity Correlation signals. |
| **PUT_WRITING** | Signal type 15 of 25. OI adding on PE contracts while PE premium rises simultaneously — strong support level being written by large market participants. Bullish positioning signal. |
| **CALL_WRITING** | Signal type 16 of 25. OI adding on CE contracts while CE premium rises simultaneously — strong resistance being sold by large market participants. Bearish positioning signal. |
| **Shoonya API** | Failover #5 broker API (Finvasia / Shoonya). Key advantages: zero brokerage on F&O trades (unique among Indian brokers); 500+ WebSocket instrument subscriptions; MCX commodity segment support; 30-day persistent session token (no daily re-login required). Free with a Shoonya demat account. |
| **SHORT_COVER** | Signal type 17 of 25. OI falling while price rises — short sellers covering positions. Mechanically bullish as shorts buy back their contracts. |
| **LONG_UNWIND** | Signal type 18 of 25. OI falling while price falls — long holders exiting positions. Mechanically bearish as longs sell. |
| **FII_CAPITULATION** | Signal type 19 of 25. FII net sell exceeds ₹3,000 crore in a single trading day — panic institutional selling. High-fear event. |
| **FII_ACCUMULATION** | Signal type 20 of 25. FII net buy exceeds ₹2,000 crore on a down day — institutional buying the dip. Contrarian bullish signal. |
| **EXPIRY_SETUP** | Signal type 24 of 25. Wednesday night (Bank Nifty) or Thursday (Nifty) pre-expiry positioning signal. Detects unusual OI changes and PCR extremes in the 24 hours before weekly expiry. |
| **FOUNDER TIER** | Internal tier (Tier 0) — the product's maximum-power configuration for the solo founder/developer. All 25 signals, all 5 broker APIs simultaneously, all alternative data, sub-500ms latency, no restrictions. Zero cost (you own the code). |
| **PAID TIER** | Public commercial tier (Tier 1) — near-real-time (15-min delay), core signals, single broker API, email + Telegram delivery. ₹499–999/month per subscriber. |
| **FREE TRIAL** | Public acquisition tier (Tier 2) — EOD signals only, Nifty 50 + Bank Nifty only, top 3 signals/day, email digest only. 7-day limit then hard paywall. Purpose: traffic funnel for conversion to PAID. |
| **Telethon** | Python asyncio Telegram client library. Used by OptionPulse for monitoring public Telegram financial channels. Requires free `api_id` + `api_hash` from my.telegram.org. |
| **PRAW** | Python Reddit API Wrapper — official Reddit API client library. Used for monitoring r/IndianStreetBets, r/DalalStreetTalks, and other Indian investor subreddits. Free tier: 100 requests/minute. |
| **OI_SPIKE** | Signal type 1 of 25. OI addition > 5× 5-day average OI addition for a specific strike — institutional positioning signal. |
| **OI_VELOCITY** | Signal type 2 of 25. OI adding at > 1 lakh contracts/minute — urgent intraday accumulation. Live data only (Kite WebSocket). |
| **OI_DRAIN** | Signal type 3 of 25. OI falling at > 2× 5-day average drain rate — rapid position unwinding, potential trend reversal. |
| **PCR_EXTREME** | Signal type 4 of 25. Put/Call Ratio < 0.5 (extreme call skew) or > 1.5 (extreme put skew) for index options. |
| **PCR_TREND** | Signal type 5 of 25. PCR moving from neutral zone (0.6–1.2) to extreme in < 30 minutes — rapid sentiment shift. |
| **BLOCK_DEAL** | Signal type 7 of 25. Trade in the block deal window (8:45–9:00 AM IST) with notional ≥ ₹5 Cr or lot-normalised score ≥ 5× EMA. NSE/BSE disclosure. |
| **BULK_DEAL** | Signal type 8 of 25. Single transaction representing > 0.5% of total shares of a listed company — required exchange disclosure. |
| **INDIA_VIX_SPIKE** | Signal type 12 of 25. India VIX rises > 10% in 15 minutes — fear spike, elevated market risk. |
| **INDIA_VIX_THRESHOLD** | Signal type 13 of 25. India VIX crosses a regime threshold: 15 (elevated), 20 (high fear), or 25 (panic). |
| **IV_PERCENTILE_EXTREME** | Signal type 14 of 25. Implied Volatility rank for index options is > 80% (expensive options) or < 20% (cheap options) relative to 30-day IV history. |
| **INSIDER_BUY** | Signal type 21 of 25. Director or promoter purchases their own company's stock, as disclosed in BSE insider trading reports. |
| **DELIVERY_SPIKE** | Signal type 22 of 25. Equity delivery percentage > 2× 30-day average for the underlying — institutional accumulation in the cash market. |
| **SECTOR_ROTATION** | Signal type 23 of 25. FII simultaneously net-selling one NSE sector while net-buying another in the same session — institutional sector shift signal. |
| **SINGLE** | Classifier catch-all signal type. Any event that does not match one of the 24 named signal patterns. Included in flow.events for completeness and backtesting. |
| **POWER_HIGH** | Founder-only (Tier 0) alternative-data signal. POSOCO daily all-India power generation runs > 1.15× its 30-day average — an industrial-demand proxy mapped onto power-sector names (NTPC, POWERGRID, TATAPOWER). |
| **POWER_LOW** | Founder-only (Tier 0) alternative-data signal. POSOCO daily all-India power generation runs < 0.85× its 30-day average — an industrial-slowdown proxy for power-sector names. |
| **MONSOON** | Founder-only (Tier 0) alternative-data signal. IMD cumulative monsoon rainfall deviates more than 10% from the Long Period Average (LPA). Evaluated only during the Jun-Sep monsoon season. Macro read on agri-exposed names (RALLIS, ESCORTS, DABUR). |
| **PORT_TRAFFIC** | Founder-only (Tier 0) alternative-data signal. Vessel count at a major Indian port (MarineTraffic free tier) exceeds 1.3× its 30-day average — a trade/throughput proxy for port operators (ADANIPORTS, GPPL). |
| **FINTECH_SENTIMENT** | Founder-only (Tier 0) alternative-data signal. NPCI monthly UPI transaction volume grows more than 20% month-on-month vs the 3-month average — a payments/fintech-adoption proxy (PAYTM, POLICYBZR, FSN). |
| **TENDER_AWARD** | Founder-only (Tier 0) alternative-data signal. A Government e-Marketplace (GeM) infrastructure tender award above ₹100 Cr maps to a listed NSE entity (LT, NCC, IRCON, RITES, BEML) — a concrete order-book event. |
| **PAPER-TRADE** | Founder-only (Tier 0) simulation mode: an `OrderIntent` derived from a fired signal is recorded with a hypothetical fill price and running P&L by replaying through `services/backtest` — zero real orders are ever placed. The default and safe-by-construction mode for execution work (ADR-0034); live multi-broker hand-off (P5.G2) is a separate, manual-confirm, opt-in path. Descriptive-only, never directive (B-AI-1). |
| **SSR** | Server-Side Rendering. Pages are rendered to HTML on the server before being sent to the browser. In the FE1 dashboard (Next.js App Router), SSR means tier gating happens at the render boundary so lower-tier numeric values are never serialised into the response or hydration payload, satisfying B-CMP-3. |
| **BFF** | Backend-for-Frontend. A server-side proxy layer (Next.js route handlers in `web/`) that drives the Authentik OIDC flow, holds the session server-side, and forwards authenticated requests to FastAPI. Keeps all secrets (client_secret, API keys, tokens) out of the browser bundle (B-SEC-1). |
| **SSE** | Server-Sent Events. A unidirectional HTTP streaming protocol (`text/event-stream`) used for the real-time signal feed (`GET /api/v1/signals/stream`). Supports native auto-reconnect via `Last-Event-ID`, traverses HTTP proxies cleanly, and is gated by `TierGuard` per-event. Introduced in FE1.2 (ADR-0025). |
| **AEO** | Answer Engine Optimization. Structuring content (JSON-LD, semantic HTML, `llms.txt`) so that AI assistants and answer engines can accurately surface and attribute the product. One of the three discovery axes alongside SEO and GEO; addressed by the Next.js App Router SSR surface in FE1.3. |
| **GEO** | Generative Engine Optimization. Making content indexable and citable by large language model-powered search surfaces (e.g. Perplexity, ChatGPT Browse). Achieved via structured data (JSON-LD), `llms.txt`, and crawlable SSR pages. Paired with SEO and AEO in the FE1 dashboard. |
| **CONFIRMED** | Bug-register tag: a finding verified directly at file:line by reading the source (not just agent-reported). Used in the forensic bug registers in `PROBLEM_LOG.md` / `RISK_REGISTER.md` (2026-06-18 review board). |
| **SUSPECTED** | Bug-register tag: an agent-reported finding **not yet verified** in source — its remediation step must verify before fixing (board discipline; three over-claims were already downgraded with counter-evidence). Pairs with **CONFIRMED**. |
| **RSC** | React Server Component. A Next.js App Router primitive that runs only on the server — never shipped to the client. Used for tier-gated data fetching so paid-tier values are resolved server-side and never appear in the hydration payload (`__NEXT_DATA__`) accessible to lower-tier clients (B-CMP-3). |
| **JSON-LD** | JSON for Linking Data — structured `schema.org` metadata embedded in a `<script type="application/ld+json">` tag. The FE1.3 landing page emits `Organization` + `WebApplication` JSON-LD so search and answer/generative engines (SEO/AEO/GEO) can accurately attribute the product. Descriptive-only, like all frontend copy (B-AI-1). |
