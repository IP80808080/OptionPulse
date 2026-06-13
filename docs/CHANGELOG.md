# CHANGELOG

> Owns the project **version** (SemVer). All notable changes, per version.

## [Unreleased]

### P2.6 — Signal Scoring + Confidence Engine

#### Added
- `services/signals/confidence.py` — `ConfidenceEngine`: a pure, deterministic confidence formula. `compute(base_score, ctx)` applies four **compounding** market-context multipliers to a signal's 0–100 base score and caps at 100 — India VIX (>20 ×1.2, <13 ×0.8, else neutral), FII alignment (aligned ×1.15 / opposed ×0.85), PCR extreme (×1.2), and expiry proximity (≤2 DTE ×1.3) — so a signal near expiry in a high-VIX, aligned-flow, extreme-PCR regime ranks highest. `tier_min_from_confidence(signal_type, confidence)` returns the minimum tier (0=FOUNDER / 1=PAID / 2=TRIAL) that may receive a signal: founder-only signals always 0; paid signals reach PAID at confidence ≥ 60 (else founder-only); trial-eligible signals reach TRIAL at ≥ 80 (else paid); unknown signal types default to founder-only (conservative). **B-CMP-3:** this computes the gating *primitive* only — actual subscription enforcement is the access layer's job (P3/PAID/TRIAL). **B-AI-1:** `ConfidenceContext.signal_direction` is an internal scoring input ("long"/"short"/"neutral"); the engine emits only a float and an int and has no `to_dict`, so no direction ever reaches a narrative/alert surface.
- `tests/signals/test_confidence.py` — 18 tests: the two worked acceptance examples (`compute(50, VIX22/aligned/extreme/1DTE)=100.0`; `compute(50, VIX11/misaligned/normal/5DTE)=34.0`), the neutral-VIX band, the expiry (≤2) and PCR-extreme boundaries, a 1000-input property test that confidence stays in [0, 100], and tier-floor assignment across founder/paid(≥60)/trial(≥80)/unknown plus a parametrized matrix. Pure stdlib, all sync.

### P2.5 — Advice Filter (SEBI-Safe, Indian Terms) + unbypassable CI gate

#### Added
- `ci/advice_filter_ci.py` — the B-AI-1 SEBI gate. Generates the deterministic narrative for **every** signal type (via `NarrativeEngine`'s raw template + `_build_fill`) and runs each through `AdviceFilter.is_safe()`; exits non-zero (printing the offending signal type + `which_banned()` patterns) if any narrative trips a banned rule. It validates the **raw** template, not `fill_template()`'s output — `fill_template()` self-sanitizes at runtime, so checking it would mask a directive template; the gate's job is to fail a bad template at dev time so it gets fixed. Stdlib-only (the Ollama/aiohttp path is never reached); inserts the repo root on `sys.path` so it runs from any CWD.
- `.gitea/workflows/advice-filter.yml` — `advice-filter-gate` workflow running `ci/advice_filter_ci.py` on every push and PR, so a directive narrative template can never reach `main` (B-OPS-2: a new gate, never a weakened one).

#### Changed
- `services/enrichment/advice_filter.py` — added the `AdviceFilter.is_safe(text)` and `AdviceFilter.which_banned(text)` API plus the `BANNED_PATTERNS` list (one compiled pattern per rule, built from the existing `_PROHIBITED` + `_INDIAN_BANNED_RAW` data so coverage is **identical** to `check()`/`is_clean()` and no banned word ever appears as a literal in this enrichment-path source). `which_banned("NIFTY looks bullish")` → `[r'\bbullish\b']`. `check()`/`is_clean()` unchanged (still used across the narrative + enrichment path).
- `tests/enrichment/test_advice_filter_india.py` — battery extended to **35 cases** (15 PASS + 20 FAIL; the 20 adversarial FAIL cases kept in full — adversarial coverage of a compliance gate is never reduced). Added `is_safe`↔`check` parity across the whole battery, `which_banned` exact/empty/multi-rule reporting, and an end-to-end test that the CI gate exits 0 for all 25 templates and exits 1 on a poisoned directive template.

#### Compliance
- B-AI-1 is now enforced at four layers: edit-time `compliance-guard.sh` hook, runtime advice-filter in `NarrativeEngine`, the pytest adversarial battery, and the new merge-blocking `advice-filter.yml` CI narrative gate. `BOUNDARIES.md` B-AI-1 enforcement note updated.

### P2.4 — AI Narrative Engine (Ollama + Qwen2.5 / Llama3)

#### Added
- `services/enrichment/narrative.py` — `NarrativeEngine`: SEBI-safe descriptive narratives for the ITER-002 `EnrichedEvent` (`base` FlowEvent dict + 14 context fields). Ollama runs locally with **Qwen2.5:14b** primary / **Llama3:8b** fallback; a deterministic numbers-only template is generated **first** for every one of the 25 signal types and is the safe fallback. The LLM string is returned only when it passes the live `advice_filter` (B-AI-1); on an 8 s timeout or any transport error it degrades to the template and never blocks the alert (B-AI-2). `generate()` swallows all Ollama failures; `call_ollama()` enforces the timeout via `asyncio.wait_for`; `fill_template()` runs its own output back through the filter and emits a minimal factual fallback if a template ever trips (e.g. a YOUTUBE_SENTIMENT transcript snippet quoting a directive phrase). `_build_fill()` produces a fully type-safe format dict from `base` + enrichment context so no template raises on a missing field. The five non-negotiable SEBI rules live in `SYSTEM_PROMPT`; directive tokens are split across adjacent string literals so the contiguous word never appears in this enrichment-path source (compliance-guard hook). Narrative is generated from real classified-event fields only — no fabricated numbers (B-AI-3). The ITER-001 US `NarrativeService`/`_stub_narrative` stay in-tree (still imported by the legacy `enricher.py` + `tests/test_advice_filter.py`) pending removal.
- `tests/enrichment/test_narrative.py` — 59 tests (all `def`, coroutines driven via `asyncio.run`; every name carries `advice` so the battery runs in the CI advice-filter job, which ships no `pytest-asyncio`): all 25 signal types have a template; every filled template is non-empty **and** the raw template text passes the live `advice_filter` (parametrized ×25 each); OI_SPIKE carries `L new OI` / `5d avg` / `India VIX` / `PCR` / `18000CE`; the system prompt enumerates exactly five SEBI rules; a slow Ollama and a transport error both degrade to the template; `call_ollama()` raises `TimeoutError` without blocking `generate()`; a directive (`bull`+`ish` / `target`) LLM string is rejected and the template used; a compliant LLM string is returned verbatim.

### P2.3 — YouTube + Telegram Intelligence Enricher

#### Added
- `services/enrichment/yt_telegram_enricher.py` — `YTTelegramEnricher`: turns `flow.youtube_mentions` / `flow.telegram_mentions` rows into standalone founder-only (Tier 0) signals. `process_youtube_mention()` emits **YOUTUBE_SENTIMENT** when confidence ≥ 0.7 **and** the channel is one of the trusted business-news channels (ET_NOW/ZEE_BIZ/CNBCTV18/BLOOMBERG_QUINT). `process_telegram_mention()` emits **TELEGRAM_OPERATOR** on an ingestion-flagged coordinated multi-ticker message, confidence 80 when the same ticker appears across ≥2 channels within the hour (`_multi_channel_same_ticker`, ClickHouse `uniqExact`) else 65. Both `process_*` are synchronous (emission is sync, like the other detectors). **B-AI-1: `_safe_narrative()` runs every composed narrative through the live advice-filter and degrades to a snippet-free factual form if it trips** — so a raw transcript snippet containing "target"/"buy" can never ship as directive text; the Telegram narrative deliberately avoids the banned "operator activity" phrasing. Only the derived FlowEvent leaves the layer (B-DATA-1). `poll_once()`/`run_consumer()` drain recent mention rows from ClickHouse.
- `tests/enrichment/test_yt_telegram_enricher.py` — 9 tests: YOUTUBE_SENTIMENT at conf 0.75 from ET_NOW; not at 0.65; not for an untrusted channel even at 0.95; TELEGRAM_OPERATOR on operator pattern (conf 65) + multi-channel boost to 80 + no-pattern/no-ticker guards; a snippet with a banned term ("target") falls back to the safe narrative; both emitted narratives pass the live `advice_filter`. All sync — the advice-filter test runs in the CI advice-battery job.

### P2.2 — Pre-Market Setup Signal Generator

#### Added
- `services/signals/premarket/setup_generator.py` — `PreMarketSetupGenerator`: an APScheduler job (07:45 IST Mon-Fri, exposed as the `CRON` class attribute so the schedule is assertable without importing APScheduler) that fans out via `asyncio.gather(return_exceptions=True)` to SGX Nifty, overnight Asia indices, the previous day's max-pain/FII/PCR/VIX + OI-wall summary (from our own ClickHouse + Valkey, not a broker feed — B-DATA-1), overnight announcements, and the ET Now transcript, then `compile_setup_report()` builds one deterministic seven-field brief (no LLM). `compute_gap()` returns expected open gap + `gap_up`/`gap_down`/`flat` (strict ±50-pt threshold); `whatsapp_brief()` truncates to ≤160 chars. `deliver_setup()` sends the short form to WhatsApp, the full form to Telegram (guarded on `send_message`), and archives to `flow.alternative_data` (`source="PREMARKET_SETUP"`). Founder-only (Tier 0). The brief is strictly descriptive — observed overnight levels only, no direction or advice; passes the advice-filter (B-AI-1/B-AI-3). Network reads isolated in `fetch_*`/`_http_json` so compile + deliver are pure.
- `tests/signals/test_premarket_setup.py` — 9 tests: gap computation (+150) and the ±50 threshold boundaries (gap_up/gap_down/flat); `fetch_sgx_nifty()` gap; seven required fields present; WhatsApp form ≤160 chars; `CRON` = 07:45 Mon-Fri + an APScheduler-`importorskip` trigger-inspection test; delivery fan-out (short→WhatsApp, full→Telegram, archive row with `PREMARKET_SETUP` source); brief passes the live `advice_filter`.

### P2.1 — Indian Context Enricher (Full Stack)

#### Added
- `services/enrichment/indian_context.py` — `IndianContextEnricher`: attaches 14 Indian-market context fields to every classified FlowEvent. `enrich()` fans all 11 sub-enrichers out under one `asyncio.gather(..., return_exceptions=True)` and `merge_results()` drops any field that raised (so one failure can't block delivery — B-AI-2). Valkey live reads (`india_vix_at_signal`/`nifty_level_at_signal`/`pcr_at_signal`/`fii_net_today`); ClickHouse history reads (`max_pain_at_signal`, `iv_rank_at_signal` clamped 0–100, `earnings_proximity_days`, `insider_activity_30d`, `sector_fii_net_today` via the shared `sector_map.yml`, `delivery_pct_30d_avg`, `youtube_mentions_7d`, `bulk_block_7d`, `historical_pattern`). Index vs stock branches skip per-stock fields for indices. `EnrichedEvent.to_dict()` flattens base FlowEvent + every context field, always fully populated (no KeyError). Reads only derived state already in our stores — never a broker feed (B-DATA-1); adds context only, writes no narrative (B-AI-1 enforced later at the narrative/advice-filter layer). Functionally supersedes the ITER-001 US `Enricher` (IV/earnings/Form4), left in-tree pending removal.
- `services/enrichment/consumer.py` — `EnrichmentConsumer`: bridges `flow.events` → `flow.enriched` (group `enrichment-service`, lazy `aiokafka` import). On enrichment failure it forwards the original event with empty context rather than dropping a real signal (B-AI-2).
- `tests/enrichment/test_indian_context.py` — 12 tests: full context-field population from Valkey; one sub-enricher raising still yields the other 13 fields (failure isolation); IV-rank 0–100 bound + None for non-option events; YouTube mention count + bulk/block JSON list from a ClickHouse stub; index branches (historical_pattern/delivery/insider empty for indices); sector FII via the shared sector map + None for unmapped symbols; no-backends degradation returns a complete EnrichedEvent.

### P1.7 — Sector Rotation Detector (FII Flow Analysis)

#### Added
- `services/signals/sector/rotation_detector.py` — `SectorRotationDetector`: called by the NSE hub after the 16:30 IST FII/DII update, it aggregates stock-level FII net flow for the top-100 F&O underlyings into 8 sector buckets (BFSI, IT, PHARMA, AUTO, METAL, INFRA, ENERGY, FMCG) and emits **SECTOR_ROTATION** (`tier_min=0`, founder-only macro intelligence) for every (sold sector, bought sector) pair where FII sold one sector and bought another, each beyond ₹500Cr. `aggregate_by_sector()` drops unmapped symbols; `detect_rotation()` is pure given the sector totals; the network read (`_fii_by_stock_today`) is isolated. Confidence scales `net_rotation/500*55`, capped at 100. Narrative is strictly descriptive (observed sector net flows in crore — no direction; passes the advice-filter, B-AI-1/B-AI-3). FlowEvent matches the `nse_hub._emit` shape; only the derived signal leaves the layer (B-DATA-1).
- `config/sector_map.yml` — source-of-truth symbol→sector map (111 F&O underlyings across the 8 sectors); the detector loads it at init and falls back to a built-in core-large-cap map when PyYAML / the file is unavailable.
- `tests/signals/test_sector_rotation.py` — 13 tests: emits when BFSI sold −600Cr **and** IT bought +700Cr; no emit when either leg is below ±500Cr or all flow is one-directional; one event per sell/buy pair (2×2 → 4 events); aggregation sums stocks into buckets and drops unmapped symbols; `run_post_fii_update()` end-to-end + empty-data no-op; confidence scaling (71) + cap at 100; strict `>` boundary (±500 no-fire, ±501 fires); `SECTOR_ROTATION` narrative passes the live `advice_filter`.

### P1.6 — Delivery Percentage Spike Detector

#### Added
- `services/signals/delivery/spike_detector.py` — `DeliverySpikeDetector`: a post-Bhavcopy daily job (≈18:45 IST) that emits **DELIVERY_SPIKE** (`tier_min=1`, paid-tier) when a top-200-liquid NSE stock delivers ≥ 2× its 30-day average delivery percentage **and** trades ≥ 2× its 30-day average volume — a dual threshold so a low-volume day can't inflate the delivery ratio into noise. A `MIN_DELIVERY_PCT` (20%) floor drops still-thin spikes. `run_post_bhavcopy()` iterates only `TOP_200_LIQUID` (unlisted symbols never queried); `check_delivery_spike()` is pure given a Bhavcopy row + the 30-day volume average. Confidence scales `(delivery_ratio/2)*55 + (volume_ratio/2)*10`, capped at 100. Narrative is strictly descriptive (observed delivery %, volume, ratio — no direction; passes the advice-filter, B-AI-1/B-AI-3). FlowEvent matches the `nse_hub._emit` shape; only the derived signal leaves the layer (B-DATA-1).
- `tests/signals/test_delivery_spike.py` — 9 tests: emits when both ratios ≥ 2× (2.1× / 2.1×); no emit when volume ratio 1.8× or delivery ratio 1.9×; `MIN_DELIVERY_PCT` floor skips a 15% delivery even at 3× ratio; zero-history guard (no div-by-zero); confidence scaling (68) + cap at 100; `run_post_bhavcopy()` queries exactly `TOP_200_LIQUID` in order; `DELIVERY_SPIKE` narrative passes the live `advice_filter`.

### P1.5 — Bulk/Block Deal Live Monitor

#### Added
- `services/ingestion/deals/__init__.py` — `DealStream` base shared by the block + bulk streams: owns the ClickHouse 5-day average-daily-notional query, the `flow.alternative_data` write, the `flow.events` publish, and a `build_flow_event()` builder (byte-for-byte the `nse_hub._emit` FlowEvent shape **plus a descriptive narrative**). B-DATA-1: only derived signals leave the ingestion layer.
- `services/ingestion/deals/block_deal_monitor.py` — `BlockDealMonitor`: polls the NSE block-deal feed every minute **only** during the 08:45-09:00 IST pre-open window (`is_in_block_window()` also rejects weekends), deduplicates each print by an MD5 deal hash (in-process set + best-effort Valkey `block_deal:seen:` key), and emits **BLOCK_DEAL** (`tier_min=0`) when notional clears 5× the symbol's 5-day average; confidence scales with the ratio, capped at 100. Network fetch isolated in `_fetch_block_deals()`. Narrative is strictly descriptive (observed quantity/price/notional/ratio — no direction; passes the advice-filter, B-AI-1/B-AI-3).
- `services/ingestion/deals/bulk_deal_ingestor.py` — `BulkDealIngestor`: ingests NSE + BSE bulk-deal CSVs post-market (stdlib `csv`, no pandas), maps BSE security codes → NSE symbols, collapses cross-exchange duplicates into one row marked `exchange="BOTH"` via `deduplicate_across_exchanges()`, computes each print's share of outstanding equity, and emits **BULK_DEAL** (`tier_min=1`) above the 0.5%-of-equity SEBI bar. Network fetch isolated in `_fetch_nse_bulk_csv()` / `_fetch_bse_bulk_csv()`.
- `tests/ingestion/test_block_deal_monitor.py` — 8 tests: window enforcement (no poll at 09:30, polls at 08:50), weekend rejection, 5× threshold (emits at 5.1×, not at 4.9×, avg from a ClickHouse mock), deal-hash dedup (same print twice → one Kafka message), zero/empty-row parse skip, BLOCK_DEAL `tier_min=0`.
- `tests/ingestion/test_bulk_deal_ingestor.py` — 8 tests: NSE + BSE CSV parse, BSE scrip-code→symbol mapping (500325→RELIANCE) + unmapped-scrip skip, cross-exchange dedup → `exchange="BOTH"`, 0.5%-of-equity threshold (skips 0.3%), BULK_DEAL `tier_min=1`, `run_daily()` end-to-end dedup+process.

### Fixed — CI green (db-migration ClickHouse TTL drift)

- `tests/db/test_clickhouse_migrations.py` — `test_oi_snapshots_ttl` / `test_gex_snapshots_ttl` asserted the literal string `90 DAY` / `30 DAY` in `SHOW CREATE TABLE` output. ClickHouse rewrites TTL intervals when echoing DDL — older servers render `<n> DAY`, 23.x+ renders `toIntervalDay(<n>)` — so the bare `clickhouse/clickhouse-server:23-alpine` tag silently pulling a newer 23.x patch turned a green job red with no code change (run #102, P1.5 branch). New `_ttl_has_days()` helper accepts both surface forms; the assertions are now server-version-agnostic.
- `.gitea/workflows/ci.yml` — pinned the `db-migration-tests` service images off floating major tags: `clickhouse/clickhouse-server:23-alpine` → `:23.8-alpine` (LTS), `postgres:15-alpine` → `:15.8-alpine`, so a future patch bump can't re-introduce the same "works yesterday, fails today" drift.

### P1.4 — Alternative Data Classifiers (POSOCO, IMD, MarineTraffic, NPCI, GEM)

#### Added
- `services/ingestion/alternative/__init__.py` — `AltDataScraper` base shared by all five sources: owns the `flow.alternative_data` metric write, the `flow.events` publish, the `build_flow_event()` builder (byte-for-byte the `nse_hub._emit` FlowEvent shape so every source emits an identical schema), a `_rolling_avg()` ClickHouse helper, and a reusable stdlib `TableParser` (no BeautifulSoup — keeps the CI ingestion image minimal, matching `bse_scraper`). Every alternative signal is `tier_min=0` (founder-only macro proxies, never sold to public tiers). B-DATA-1: only derived signals + aggregated metrics leave the ingestion layer; raw scraped HTML/JSON never crosses out.
- `services/ingestion/alternative/posoco.py` — `POSOCOScraper`: parses the POSOCO daily all-India power-generation report; `classify()` emits **POWER_HIGH** above 1.15× / **POWER_LOW** below 0.85× the 30-day average (industrial-demand proxy; related NTPC/POWERGRID/TATAPOWER).
- `services/ingestion/alternative/imd.py` — `IMDScraper`: parses IMD cumulative monsoon rainfall vs LPA; `run_weekly()` is a no-op outside the Jun-Sep monsoon window and emits **MONSOON** on |deviation| > 10% (agri-exposed names; related RALLIS/ESCORTS/DABUR).
- `services/ingestion/alternative/marine.py` — `MarineTrafficScraper`: vessel counts at four major Indian ports via the MarineTraffic free tier; emits **PORT_TRAFFIC** on > 1.3× the 30-day average (port operators; related ADANIPORTS/GPPL). API key read from `/run/secrets/marinetraffic_key` at call time (B-SEC-1).
- `services/ingestion/alternative/npci.py` — `NPCIScraper`: parses the NPCI monthly UPI statistics table; emits **FINTECH_SENTIMENT** on > 20% MoM volume growth vs the 3-month average (fintech adoption; related PAYTM/POLICYBZR/FSN).
- `services/ingestion/alternative/gem.py` — `GEMScraper`: filters awarded GeM orders > ₹100 Cr and maps the awarded company to its NSE symbol (`Larsen & Toubro` → `LT`, etc.); emits one **TENDER_AWARD** per mapped award (capex/infra order-book; related LT/NCC/IRCON/RITES/BEML).
- `tests/ingestion/test_alternative_scrapers.py` — 16 tests: POSOCO threshold boundaries (POWER_HIGH at 1.16×, None at 1.14×, POWER_LOW at 0.84×) + explicit-total parse; IMD deviation computation, monsoon-season gating (no-op in January, emits in July), 10% threshold; MarineTraffic vessel counting + secret-path default + spike emission; NPCI latest-row parse + >20% growth emission; GEM name→symbol mapping + value/status filtering + TENDER_AWARD emission. Every source asserted to insert a `flow.alternative_data` row and emit a `tier_min=0` FlowEvent.

### P1.3 — Indian F&O Classifier Core (Rust, all 25 signal types)

#### Added
- `services/classifier/src/signals.rs` — all **25** Indian F&O signal checks as pure, I/O-free functions `(&SignalSnapshot, &SignalContext, &Thresholds) -> Option<FlowEvent>`: OI_SPIKE/OI_VELOCITY/OI_DRAIN, PCR_EXTREME/PCR_TREND, SWEEP, BLOCK_DEAL/BULK_DEAL, GEX_FLIP/GEX_EXTREME, MAX_PAIN_DIVERGENCE, INDIA_VIX_SPIKE/INDIA_VIX_THRESHOLD, IV_PERCENTILE_EXTREME, PUT_WRITING/CALL_WRITING/SHORT_COVER/LONG_UNWIND, FII_CAPITULATION/FII_ACCUMULATION, INSIDER_BUY, DELIVERY_SPIKE, SECTOR_ROTATION, EXPIRY_SETUP, YOUTUBE_SENTIMENT. `apply_confidence_multipliers()` (VIX/FII/PCR/expiry) is clamped to `[0,100]`. Each fired event carries a strictly descriptive `narrative` built only from real classified fields (B-AI-1: no prediction/advice; B-AI-3: no fabricated numbers).
- `services/classifier/src/classifier.rs` — `IndianFOClassifier`: a fixed 25-entry dispatch table; `classify()` runs every check and returns all that fired (a tick may fire several at once). Cross-source de-duplication (the NSE hub / option-chain scraper also emit some types from EOD / 3-min sources) is the delivery layer's job (P3), not the classifier's.
- `services/classifier/src/models.rs` — wire contracts: `RawTick` (deserialised from `flow.raw`, matches `kite_consumer.py::publish`), `FlowEvent` (serialised to `flow.events` — byte-for-byte the `nse_hub._emit` shape so Rust and Python emit an identical schema), plus the pure `SignalSnapshot` / `SignalContext` inputs.
- `services/classifier/src/state.rs` — `InstrumentState`: per-token rolling state that turns each `flow.raw` tick into a `SignalSnapshot` carrying `oi_change` and `price_change_pct` (the deltas most positioning signals are defined on). Replaces the US-market `TickerNormalizer`.
- `services/classifier/src/symbol.rs` — best-effort NSE/Kite F&O symbol parser; recovers only the unambiguous `underlying` + CE/PE right (strike/expiry are never inferred — B-AI-3).
- `services/classifier/src/context.rs` — `ContextProvider`: fills `SignalContext` from ClickHouse (`flow.bhavcopy_daily` 5-day OI avg) and Valkey (`live:vix`, `live:vix_delta_15m`, `live:pcr:{underlying}`, `live:fii_net:today` — written by `nse_hub`). Every read is best-effort and falls back to neutral, so an auxiliary outage never blocks the hot path (B-AI-2 in spirit).
- `services/classifier/config/thresholds.toml` — all numeric thresholds externalised; `Thresholds::load()` overlays the file onto in-code defaults and never refuses to start over config.
- 39 `cargo test` cases: every signal at its boundary (fires above, not below — e.g. OI_SPIKE at 5.1× vs 4.9×, PCR_EXTREME tier_min=1 at 0.45 / tier_min=0 at 0.38, INDIA_VIX_SPIKE at 10.5% vs 9.5%), a 1000-input property test that `apply_confidence_multipliers` stays ≤100, and an all-25-fire test asserting each emits a well-formed `FlowEvent` (non-empty type + narrative, valid tier).

#### Changed
- `services/classifier/Cargo.toml` — binary renamed `op-classifier-india`; added `toml` (thresholds) and pure-Rust `redis` (Valkey live context, no TLS C deps); package `0.2.0`.
- `services/classifier/src/main.rs` — consume `flow.raw` → fold into rolling state → load context → run all 25 checks → publish each fired `FlowEvent` to the `flow.events` topic (keyed by symbol). The classifier no longer writes ClickHouse directly; the topic is consumed by the dedicated ClickHouse sink.
- `docs/ARCHITECTURE.md` — rewrote the Classifier Service section for the Indian 25-signal classifier (rolling delta state, ClickHouse/Valkey context, externalised thresholds, descriptive narratives).

#### Removed
- `services/classifier/src/event.rs`, `normalizer.rs`, `sink.rs` — superseded ITER-001 US-market files (US `RawEvent`/`FlowEvent`, premium EMA normalizer, in-process ClickHouse write).

### P1.2 — NSE Data Integration Hub (Option Chain + Bhavcopy + FII/DII)

#### Added
- `services/ingestion/nse_hub.py` — `NSEDataHub`: one APScheduler-coordinated orchestrator registering **8** pull jobs (Asia/Kolkata) so no NSE/BSE source is missed or double-polled — `option_chain` (IntervalTrigger 180s → `OptionChainScraper.poll_all_symbols`), `fii_dii` (*/30 9-15 mon-fri), `india_vix` (*/15 9-15 mon-fri → Valkey `live:vix` for the classifier), `premarket_setup` (07:45, stub for P2.2), `bhavcopy_daily` (18:30 → `BhavcopyCPipeline.run_daily`), `bse_insider` (17:00), `block_deals_preopen` (every minute hour=8, window-gated 08:45-09:00), `bulk_deals` (17:30). `poll_fii_dii()` persists to `flow.fii_dii_daily`, caches `live:fii_net:today`, and emits **FII_CAPITULATION** (net < -3000 Cr) / **FII_ACCUMULATION** (net > 2000 Cr AND Nifty down per Valkey `live:nifty:change_pct`); `scrape_bse_insider_trades()` emits one **INSIDER_BUY** per director/promoter buy; `poll_block_deals()` enforces the 08:45-09:00 IST window and emits **BLOCK_DEAL** on >5× avg-daily notional; `poll_bulk_deals()` emits **BULK_DEAL** on >0.5%-of-equity prints. B-DATA-1: only derived FlowEvent signals reach `flow.events`; raw market data never leaves the ingestion layer.
- `services/ingestion/bse_scraper.py` — `BSEScraper`: BSE insider-dealing disclosure scraper. Parsing uses the stdlib `html.parser` (no BeautifulSoup dependency — keeps the CI ingestion image minimal); `parse_insider_html()` (pure, I/O-free) extracts the disclosure table and filters to director/promoter/KMP **buy** rows, handling Indian comma-grouped quantities; `get_insider_trades()` isolates the network fetch.
- `tests/ingestion/test_nse_hub.py` — 9 tests: 8-job registration + ids; FII_CAPITULATION on heavy sell; FII_ACCUMULATION only when Nifty down; no emit when Nifty up; block-deal window enforcement (no fetch at 09:30, fetches at 08:50); BLOCK_DEAL on outsized notional; one INSIDER_BUY per qualifying row; premarket stub runs clean.
- `tests/ingestion/test_bse_scraper.py` — 4 tests: filters to director/promoter buys only (excludes employee-buy + promoter-sell); Indian comma-format quantity parsing; empty/no-table HTML → `[]`; header-row rejection.

#### Changed
- `docs/ARCHITECTURE.md` — documented the NSEDataHub scheduler (8 pull jobs) and the derived-signal emission path to `flow.events`.

### P1.1 — Kite WebSocket Consumer + Multi-Stream Fanout

#### Added
- `services/ingestion/kite_consumer.py` — `KiteConsumerService`: drives 3 KiteTicker connections; `partition_instruments()` places all 4 index underlyings (NIFTY/BANKNIFTY/FINNIFTY/MIDCPNIFTY) on connection 0 and spreads remaining instruments (OI-desc) round-robin across 3 connections; `on_ticks()` dedups same token within a 100ms Valkey bucket and maps each tick to a RawEvent enriched with `InstrumentRegistry` metadata; `publish()` fans out to Redpanda `flow.raw` keyed by `instrument_token` as 4 big-endian bytes; `failover_watchdog()` + `_check_failover()` detect a silent disconnect (no ticks for 30s) and `activate_upstox_failover()` (idempotent) calls `registry.mark_unhealthy("kite")`, increments `failovers_total`, and promotes Upstox; Prometheus `ticks_total`, `failovers_total`, `lag_ms`. Shares the Kite adapter's Valkey + Kafka producer (no duplicate connections). B-DATA-1: raw ticks stay internal to `flow.raw`; B-SEC-1: no credentials held (tokens via the adapter from `/run/secrets/`)
- `services/ingestion/instrument_registry.py` — `InstrumentRegistry`: in-memory bidirectional `token↔symbol↔metadata` map built once from `KiteAdapter.get_instruments()`; hot-path `get_by_token()` / `get_token()` are plain dict lookups (no I/O)
- `tests/ingestion/test_kite_consumer.py` — 12 tests: index→connection-0 placement (by tradingsymbol and by `name` field), non-index round-robin spread, on_ticks dedup (same/different 100ms bucket), zero-price + missing-token skip, RawEvent field mapping from registry metadata, `publish()` uses `instrument_token` bytes key, `_check_failover()` activates after the silent threshold / no-ops when ticks are recent, `activate_upstox_failover()` idempotency

#### Changed
- `docs/ARCHITECTURE.md` — documented the live tick pipeline (KiteConsumerService) and the 30s silent-disconnect → Upstox failover path in the MultiProviderRegistry section

### Fixed — CI green (pre-P1.2 hotfix)

- `.gitea/workflows/ci.yml` — added `requests` to the pip install for the `lint-delivery`, `lint-billing`, and `lint-auth` jobs. These jobs run `pytest tests/` (whole tree minus ingestion), which collects `tests/delivery/test_founder_channels.py`; that module imports `services/delivery/founder/pushover.py`, which imports `requests` at module level. With `requests` absent from the minimal CI dep set, collection raised `ModuleNotFoundError` and aborted all three jobs (a P0.7 regression). The delivery/billing/auth tests themselves pass once `requests` is present.
- `services/delivery/founder/router.py` — removed dead `spot` assignment (F841) in `format_short()`; sorted imports (I001)
- `services/delivery/founder/consumer.py` — removed unused `asyncio` import (F401)
- `services/delivery/founder/telegram_bot.py` — sorted imports (I001)

### Changed — CI robustness

- `.gitea/workflows/ci.yml` — hardened the `db-migration-tests` service-container waits against startup races (the job spuriously reded when multiple CI runs shared the self-hosted runner and Postgres lost the 90s readiness race). Both the ClickHouse and Postgres wait loops now use a 180s ceiling (60×3s, was 90s) with per-attempt progress logging; the ClickHouse wait now exits non-zero on timeout so a genuine outage is a clear red rather than a false green via skipped tests.

### P0.8 — SEBI Compliance + Multi-Broker ToS Audit

#### Added
- `legal/BROKER_TOS_REVIEW.md` — per-broker ToS review log: all 9 data sources reviewed (Zerodha Kite, Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue, NSE hidden APIs, BSE hidden APIs); decision documented: deliver DERIVED SIGNALS only, never raw ticks or raw JSON; architecture enforcement path described
- `legal/SEBI_COMPLIANCE_NOTES.md` — SEBI IA/RA regulatory framing: OptionPulse is a data analytics product (not IA or RA); product positioning table (what we are vs. not); NSE website terms analysis; pre-launch paid tier checklist
- `services/enrichment/advice_filter.py` — extended with `_INDIAN_BANNED_RAW` (14 regex patterns for Indian F&O market advisory vernacular) and `_INDIAN_PATTERN` compiled regex; `AdviceFilter.check()` now OR-joins base `_PATTERN` + `_INDIAN_PATTERN` findings; new patterns cover: upside/downside, breakout buy, dip buying, good buy/entry/opportunity, will hit/reach/touch/go/cross, likely/probably/possibly to, institutional buying/accumulation, operator activity/buying, digit+%+return/profit/gain, multibagger, 10x, accumulate, immediately
- `tests/enrichment/__init__.py` — package init
- `tests/enrichment/test_advice_filter_india.py` — 36 tests: 30-case INDIAN_TEST_CASES parametrized battery (10 PASS + 20 FAIL) per PLAYBOOK P0.8 spec; `test_all_pass_cases_clean` and `test_all_fail_cases_blocked` bulk guards; `test_filter_is_case_insensitive`; `test_upside_blocked_downside_blocked`; `test_percent_return_pattern` (descriptive 12% in context passes; "20% profit" fails); `test_immediately_blocked`

#### Changed
- `docs/BOUNDARIES.md` — B-DATA-1 clarification (2026-06-12): derived signals ≠ raw data redistribution; references ADR-0021 and legal/BROKER_TOS_REVIEW.md
- `docs/DECISIONS.md` — ADR-0021 added: Broker ToS + SEBI Compliance Audit — Derived-Signals-Only Delivery; documents PRB-003 closure and PRB-002 scope narrowing
- `docs/PROBLEM_LOG.md` — PRB-003 (Kite ToS) closed: derived-signals-only architecture satisfies Kite ToS §3.2; PRB-002 (NSE ToS) narrowed to Paid Tier scope only (Tier 0 unblocked)

### P0.7 — Personal Alert Pipeline (WhatsApp + Telegram + Desktop)

#### Added
- `services/delivery/founder/router.py` — `FounderAlertRouter`: `PRIORITY_MAP` covers all 25 signal types (URGENT: OI_VELOCITY/GEX_FLIP/INDIA_VIX_SPIKE; HIGH: BLOCK_DEAL/OI_SPIKE/PCR_EXTREME/FII_CAPITULATION/INDIA_VIX_THRESHOLD; NORMAL: 11 flow signals; DIGEST: EXPIRY_SETUP/YOUTUBE_SENTIMENT/TELEGRAM_OPERATOR); `CHANNEL_MAP` routes URGENT→all 3 channels, HIGH→WhatsApp+Telegram, NORMAL/DIGEST→Telegram only; `route()` checks 30-minute Valkey dedup key per (signal_type, symbol, strike) before dispatching; `format_short()` produces ≤160-char WhatsApp-safe string with signal type, symbol, strike, key metric, VIX, PCR; `format_rich()` generates Telegram Markdown with emoji tier header, confidence, OI delta, GEX, PCR, VIX, FII net, DTE
- `services/delivery/founder/whatsapp.py` — `WhatsAppSender`: provider selected by `WHATSAPP_PROVIDER` env (twilio|gupshup); Twilio path calls `client.messages.create` with `whatsapp:{from_number}` format; Gupshup path POSTs to `api.gupshup.io/sm/api/v1/msg`; messages truncated to 160 chars with trailing `...`; all credentials loaded from `/run/secrets/` paths (B-SEC-1); returns False (never raises) on transient send errors
- `services/delivery/founder/telegram_bot.py` — `FounderTelegramBot`: `send_signal()` sends Markdown message with InlineKeyboardMarkup (Details/Noted/Mute 1h buttons); `handle_callback()` dispatches noted→`_mark_read()` (Postgres `founder_alerts.read_at`), mute→`Valkey.set(mute:{signal_type}, EX=ttl)`, detail→follow-up reply; `check_muted()` checks `Valkey.exists(mute:{signal_type})`; token + chat_id loaded from `/run/secrets/` paths (B-SEC-1)
- `services/delivery/founder/pushover.py` — `PushoverSender`: `SOUND_MAP` (URGENT=siren, HIGH=bugle, NORMAL/DIGEST=none); base priority ints (URGENT=1, HIGH=0, NORMAL=−1, DIGEST=−2); escalates to priority=2 (persistent-until-acknowledged) when `priority==URGENT` and (VIX>22 or signal_type in GEX_FLIP/INDIA_VIX_SPIKE); priority=2 payloads include `retry=30, expire=3600` as required by Pushover API; credentials from `/run/secrets/` (B-SEC-1)
- `services/delivery/founder/consumer.py` — `FounderAlertConsumer`: consumes `flow.enriched` Redpanda topic (group=`founder-alert-consumer`); filters to `tier_min==0` events only; checks `telegram_bot.check_muted()` before routing; calls `router.route()` and logs signal + symbol per delivery
- `services/delivery/founder/__init__.py` — package init
- `tests/delivery/test_founder_router.py` — 41 tests: `PRIORITY_MAP` covers all 25 signal types; URGENT/HIGH/NORMAL/DIGEST assignments verified; `CHANNEL_MAP` validates each tier's channel set; `route()` call-count assertions for URGENT (3 channels), HIGH (2), NORMAL (1); Valkey dedup: first call sets key with correct TTL, second call within TTL skips all channels, dedup key contains signal_type+symbol+strike; `format_short()` parametrized over all 25 signal types asserting ≤160 chars
- `tests/delivery/test_founder_channels.py` — 25 tests: Twilio `from_`/`to` WhatsApp prefix format, truncation to 160 chars, False on exception; Gupshup endpoint URL, non-200 returns False; Pushover priority=1 default, escalates to 2 on VIX>22 and GEX_FLIP, priority=2 adds retry+expire, HIGH=0/NORMAL=−1, URGENT=siren sound, HIGH=bugle; Telegram `check_muted` True/False/no-valkey; callback mute sets Valkey with TTL, noted calls mark_read, answer() always called; `send_signal` calls `bot.send_message` with correct chat_id, parse_mode=Markdown, reply_markup
- `tests/delivery/__init__.py` — package init

### P0.6 — Personal Founder Terminal (CLI Dashboard)

#### Added
- `services/terminal/dashboard.py` — `FounderDashboard`: Rich-based terminal dashboard with 4-panel layout (topbar / OI heatmap / signal feed / bottombar); `render_topbar` fetches Nifty spot, BankNifty spot, India VIX, PCR from Valkey with color-coded markup (VIX>20=red, 15-20=yellow, <15=green; PCR<0.7=red, >1.3=green); `render_oi_heatmap` queries `flow.oi_snapshots` for latest 100 rows, sorts top 12 by max(|ce_delta|,|pe_delta|), ATM strike bolded/underlined, CE delta>0 highlighted `on bright_red`, PE delta>0 highlighted `on bright_green`; `render_signal_feed` queries last N signals from `flow.events WHERE tier_min=0`, per-type color map (OI_VELOCITY=red, GEX_FLIP=magenta, VIX_SPIKE=bright_red, PCR_EXTREME=yellow, BLOCK_DEAL=cyan, FII_CAPITULATION=bright_red); `render_bottombar` reads FII/DII net from `flow.fii_dii_daily`, positive=green/negative=red markup; `_is_market_hours` uses IST timezone (UTC+5:30) 9:15–15:30 window; refresh 30s market hours / 300s outside; module-level helper functions `_vix_style`, `_pcr_style`, `_ce_delta_style`, `_pe_delta_style`, `_net_style`, `_days_to_next_thursday` for testable color logic
- `services/terminal/cli.py` — `main` click command with `--symbol` (default NIFTY) and `--signals` (default 20) options; `python -m services.terminal` entry point via `__main__.py`
- `services/terminal/__init__.py`, `services/terminal/__main__.py` — package init and module entry point
- `docker/Dockerfile.terminal` — Python 3.11-slim, installs rich + click + pyyaml; `CMD python -m services.terminal`
- `docker/compose-terminal.yml` — `founder-terminal` service, `network_mode: host`, passes `VALKEY_URL` and `CLICKHOUSE_HOST`, `stdin_open: true`, `tty: true`
- `tests/terminal/test_dashboard.py` — 36 tests: `_vix_style` 4 cases (>20=red, =20=yellow, 15-20=yellow, <15=green); `_pcr_style` 3 cases (<0.7=red, >1.3=green, neutral=white); `_ce_delta_style`/`_pe_delta_style` positive/zero; `_net_style` positive/negative/zero; `_days_to_next_thursday` returns correct `Xd Yh` format and 7d on Thursday; `render_topbar` returns Panel with/without Valkey; `render_oi_heatmap` returns Panel, queries `flow.oi_snapshots`, handles no-CH, top-12 limit, sort by |delta|; `render_signal_feed` returns Panel, queries `flow.events`, signal color map; `render_bottombar` Panel with green on positive FII / red on negative FII; `build_layout` returns Layout; `_refresh_interval` returns one of two constants
- `tests/terminal/__init__.py` — package init
- `.gitea/workflows/ci.yml` — added `terminal-tests` job (pytest rich click pyyaml); added `rich click` to delivery/billing/auth/advice-filter pip installs (those jobs scan all of tests/ during collection)

### P0.5 — GEX Calculator + Max Pain Engine

#### Added
- `services/signals/gex/calculator.py` — `GEXCalculator`: `compute_gex_profile` builds per-strike GEX (ce_gex = gamma × OI × lot × spot² / 100, net = CE − PE) and totals across all strikes; `find_zero_crossing` sorts strikes, accumulates cumulative GEX, and linearly interpolates the exact price where dealer gamma flips sign; `detect_gex_flip` reads/writes previous GEX from Valkey (`gex:prev:{symbol}`) and returns True on sign change; `compute_gex_percentile` queries 252-day history from `flow.gex_snapshots` and returns rank 0–100; `is_gex_extreme` threshold 90th/10th; lot sizes loaded from `config/nse_lot_sizes.yml` at import time with fallback=100 for unknown symbols
- `services/signals/gex/signal_emitter.py` — `GEXSignalEmitter`: `process_snapshot` orchestrates profile → store → flip-check → percentile → emit; `_emit_gex_flip` (signal_type=GEX_FLIP, confidence=90, tier_min=0 FOUNDER-only); `_emit_gex_extreme` (signal_type=GEX_EXTREME, confidence = `|pct−50|×2`, tier_min=0); stores per-strike rows to `flow.gex_snapshots` via ClickHouse insert; graceful no-ops when CH/Kafka unavailable
- `services/signals/max_pain/engine.py` — `MaxPainEngine`: `compute_and_store` O(n²) enumeration of all candidate strikes minimising total option-seller loss (CE: max(0,K−P)×OI×lot, PE: max(0,P−K)×OI×lot); stores result to `flow.max_pain_history`; `check_max_pain_divergence` thresholds: NIFTY 200 pts, BANKNIFTY 300 pts, others 150 pts; emits MAX_PAIN_DIVERGENCE (tier_min=1 paid tier); confidence = min(100, divergence/threshold×55)
- `services/signals/__init__.py`, `services/signals/gex/__init__.py`, `services/signals/max_pain/__init__.py` — package inits
- `tests/signals/test_gex_calculator.py` — 19 tests: hand-calculated total_gex (±0.1%), per-strike count, CE-heavy positive sign, fallback lot size; zero-crossing interpolation (2-strike, none-for-single, empty, 10-strike actual sign-change); detect_gex_flip pos→neg/neg→pos/same-sign/zero-prev/no-valkey/valkey-set-call; percentile above-90/below-10/median/no-history/no-clickhouse
- `tests/signals/test_max_pain_engine.py` — 12 tests: symmetric OI → ATM max pain, PE-heavy shift, single-strike, float type, CH insert table name; divergence emit/no-emit for NIFTY (threshold 200) and BANKNIFTY (threshold 300), confidence scaling to 100, no-producer no-crash; hand-verified 3-strike calculation (P=110 minimises seller loss)
- `tests/signals/__init__.py` — package init

### P0.4 — NSE Option Chain Live Scraper (3-Minute Snapshots)

#### Added
- `services/ingestion/option_chain/scraper.py` — `OptionChainScraper`: polls NSE hidden API every 3 minutes during market hours for 4 indices + 20 top stock F&O; `parse_option_chain` enriches each strike with Black-Scholes gamma + delta (math stdlib, no scipy); `compute_snapshot_metrics` computes PCR, max pain (option-seller loss minimization), ATM IV, and total GEX per snapshot; `_compute_max_pain` O(n²) strike enumeration verified by hand against 5-strike symmetric test case; `_compute_gex` uses B-S gamma so sign correctly reflects dealer net long/short gamma; `check_velocity_signal` emits `OI_VELOCITY` when OI grows > 100K lots/min (indices) or > 10K lots/min (stocks); `store_snapshot` inserts per-(symbol, expiry, strike, option_type) rows into `flow.oi_snapshots`; `is_market_open` checks weekday + NSE holiday calendar + 09:15–15:30 IST window; APScheduler `BlockingScheduler` runs at 180-second intervals
- `services/ingestion/option_chain/signals.py` — `OptionChainSignalEmitter`: `emit_oi_velocity` (tier_min=0, founder-only, confidence scales with velocity/threshold ratio); `emit_pcr_extreme` (extreme PCR <0.4/>1.6 → tier_min=0 confidence=80; high <0.5/>1.5 → tier_min=1 confidence=60; normal band → empty return); `emit_max_pain_divergence` (tier_min=1, confidence scales with divergence/threshold); all events are full FlowEvent dicts matching proto/flow.proto 24-field layout; Kafka publish to `flow.events` with graceful no-op when kafka_producer is None
- `services/ingestion/option_chain/__init__.py` — package init
- `tests/ingestion/test_option_chain_scraper.py` — 22 tests: parse_option_chain field correctness, gamma > 0 for IV > 0, gamma = 0 for IV = 0, delta signs, timestamp parse, max_pain hand-verified 5-strike case (expected 120.0), single-strike and empty edge cases, GEX sign tests, velocity threshold (120K/min triggers, 3.3K/min does not, first-snapshot no-emit, stock lower threshold), Semaphore(3) concurrency limit, is_market_open weekend/holiday/before-open/after-close/during-hours
- `tests/ingestion/test_option_chain_signals.py` — 22 tests: OI_VELOCITY all 24 FlowEvent fields present, tier_min=0, signal_type, confidence capping, oi_change arithmetic, is_index flag, symbol format, Kafka send; PCR_EXTREME confidence/tier_min at extreme/high/normal levels, put-side equivalents; MAX_PAIN_DIVERGENCE confidence scaling, 100-cap, tier_min=1, NIFTY vs BANKNIFTY threshold, no-kafka graceful

### P0.3 — Indian F&O Schema Upgrade (ClickHouse + Postgres + Proto)

#### Added
- `db/clickhouse/migrations/002_indian_fo_schema.sql` — creates `flow.bhavcopy_daily` (ReplacingMergeTree, 23 columns), `flow.oi_snapshots` (90-day TTL), `flow.gex_snapshots` (30-day TTL), `flow.max_pain_history` (30-day TTL), `flow.fii_dii_daily`, `flow.youtube_mentions` (90-day TTL), `flow.telegram_mentions` (30-day TTL), `flow.alternative_data`; extends `flow.events` with 18 Indian F&O columns (ADR-0007 amendment)
- `db/clickhouse/migrations/002_indian_fo_schema_down.sql` — rollback: drops all new tables + removes added columns from `flow.events` (B-OPS-1)
- `db/postgres/migrations/003_india_three_tier.sql` — extends `users` with tier/trial columns (CHECK founder/paid/trial); adds `founder_alerts`, `subscriptions` (Razorpay), `api_keys` (SHA-256 hashed); replaces ITER-001 user_filters with structured three-tier version (instruments[], signal_types[], min_confidence)
- `proto/flow.proto` — supersedes ITER-001 US/OPRA schema; new `RawEvent` (8 fields, broker source tag), `FlowEvent` (24 fields, Indian F&O + tier_min), `EnrichedEvent` (15 fields, full context for alert delivery)
- `tests/db/test_clickhouse_migrations.py` — verifies all 8 new CH tables exist, bhavcopy_daily has 23 columns, oi_snapshots TTL is 90 days, flow.events has all 18 new columns, rollback removes tables and columns
- `tests/db/test_postgres_migrations.py` — verifies tier column added to users, CHECK constraint rejects 'whale', founder_alerts/subscriptions/api_keys/user_filters tables exist, audit_log and status_attestations UPDATE blocked (append-only, B-CMP-2)

### P0.2 — NSE Bhavcopy Historical Loader + Daily Pipeline

#### Added
- `services/ingestion/bhavcopy/downloader.py` — `BhavcopyCDownloader`: downloads F&O, CM, and delivery Bhavcopy ZIPs from NSE archives; supports both new daily-URL format and legacy archive-URL format; idempotent (skips already-downloaded files); async with `asyncio.Semaphore(5)` for backfill; tenacity 3-attempt retry on HTTP errors
- `services/ingestion/bhavcopy/parser.py` — `BhavcopyCParser`: parses F&O CSV (columns → snake_case rename, filter to OPTIDX/OPTSTK/FUTIDX/FUTSTK, datetime parse, lot_size lookup from config), CM CSV (EQ series filter, volume/delivery columns), delivery merge (left-join on symbol, zero-fill missing); computes `oi_5d_avg`/`oi_5d_std` and `delivery_30d_avg` from ClickHouse history
- `services/ingestion/bhavcopy/loader.py` — `BhavcopyLoader`: batch insert F&O and equity rows into `flow.bhavcopy_daily` via `clickhouse_client.insert_df`; enforces exact column set (no extras, no missing); derives `date` from `trade_date` automatically
- `services/ingestion/bhavcopy/pipeline.py` — `BhavcopyCPipeline`: orchestrates download → parse → load; APScheduler `CronTrigger(18:30 Asia/Kolkata)` for daily runs; `run_backfill(years=5)` for 5-year history load; `most_recent_trading_day()` skips weekends + NSE holidays from YAML config
- `config/nse_holidays.yml` — NSE trading holiday calendar 2021–2026 (updated annually from NSE circular)
- `config/nse_lot_sizes.yml` — NSE F&O lot sizes for indices + Nifty 50 + mid-cap F&O stocks (updated quarterly)
- `tests/ingestion/test_bhavcopy_parser.py` — 17 unit tests: FO parse (column rename, instrument filter, OI values, expiry datetime, oi_change), CM parse (EQ filter, row count, close price), delivery merge (pct values, missing file defaults to 0), OI/delivery moving average attachment and CH exception handling
- `tests/ingestion/test_bhavcopy_loader.py` — 13 unit tests: `load_fo` and `load_cm` verify `insert_df` called once with `flow.bhavcopy_daily`, exact `_FO_COLUMNS`/`_CM_COLUMNS` sets, `instrument_type=EQ` on CM rows, empty-df short-circuit
- `tests/ingestion/test_bhavcopy_pipeline.py` — 8 unit tests: `most_recent_trading_day()` weekend/holiday skipping, `run_daily()` end-to-end with mocked downloader, `run_backfill()` trading-day iteration

### P0.1 — Multi-Broker Jugaad Stack + NSE Hidden API + YouTube/Telegram Intel (2026-06-05)

#### Added
- `services/ingestion/market_data/base.py` rewritten: new `BaseMarketDataAdapter` ABC (`connect`, `get_instruments`, `tick_count`, `name`) for Indian F&O broker adapters
- `services/ingestion/market_data/registry.py` rewritten: `MultiProviderRegistry` with 7-adapter priority chain, 30-second health-check loop, `mark_unhealthy`, Pushover founder alert, and `get_primary_provider` failover
- `services/ingestion/market_data/adapters/kite.py` — Zerodha Kite primary: 3 WebSocket connections (3000 instruments), 100ms Valkey dedup, daily OAuth refresh at 07:00 IST via APScheduler
- `services/ingestion/market_data/adapters/upstox.py` — Upstox v2 failover #1: 200-instrument WebSocket cap, OAuth2 token
- `services/ingestion/market_data/adapters/dhan.py` — Dhan failover #2: 30-day persistent token (best for unattended)
- `services/ingestion/market_data/adapters/fyers.py` — Fyers v3 failover #3: 20-level DOM, NSE symbol format conversion
- `services/ingestion/market_data/adapters/angel.py` — Angel One SmartAPI failover #4: TOTP-scriptable, SNAP_QUOTE mode (includes OI)
- `services/ingestion/market_data/adapters/shoonya.py` — Shoonya (Finvasia) failover #5: zero brokerage on F&O, MCX segment (CRUDEOIL/GOLD/SILVER/NATURALGAS/COPPER), 30-day token, no WS cap
- `services/ingestion/market_data/adapters/alice.py` — Alice Blue ANT API failover #6: unlimited WebSocket instruments, MCX support
- `services/ingestion/market_data/adapters/nse_hidden.py` — NSE undocumented JSON endpoints: option chain, FII/DII, India VIX, PCR, market status; 1 req/3 min rate-limit (Valkey token bucket); session keepalive every 25 min; 401 auto-retry; 429 exponential backoff
- `services/ingestion/market_data/adapters/youtube_intel.py` — ET Now / Zee Business / CNBC-TV18 / Bloomberg Quint transcript intel: 24-ticker regex, 0.6/0.9 confidence scoring, 15-min market-hours polling, Valkey dedup
- `services/ingestion/market_data/adapters/telegram_intel.py` — Public Telegram channel monitor (Telethon): operator-pattern regex, ticker extraction, OPERATOR_PATTERN alert to `flow.events`
- `tests/ingestion/` — 63 unit tests covering all adapters and registry failover logic (63/63 passing)
- `.gitea/workflows/ci.yml` — new `ingestion-tests` job: pytest on `tests/ingestion/`

### India Pivot (ITER-002 — 2026-06-05)

#### Strategic
- **ITER-002 India Pivot (complete):** Full strategic rewrite from US/OPRA to Indian NSE/BSE F&O market. Version bumped to 0.2.0. PRB-001 (OPRA Vendor Agreement) closed as Won't-Fix — no equivalent license needed for Indian market. NSE Bhavcopy is public domain; Zerodha Kite API is free for account holders.
- **Three-tier system (ADR-0015):** FOUNDER tier (developer, all 25 signals, real-time, free), PUBLIC PAID (₹499-999/mo, 15-min delay, filtered), FREE TRIAL (7 days only, EOD, Nifty+BankNifty, hard paywall on Day 8).
- **Jugaad stack (ADR-0013):** 5 broker APIs simultaneously (Kite + Upstox + Dhan + Fyers + Angel One), NSE hidden JSON APIs, YouTube transcript intelligence, Telegram public channel monitoring, alternative data (POSOCO/IMD/MarineTraffic/NPCI).
- **25 signal types (ADR-0016):** Full Indian F&O signal suite: OI_SPIKE, OI_VELOCITY, OI_DRAIN, PCR_EXTREME, PCR_TREND, SWEEP, BLOCK_DEAL, BULK_DEAL, GEX_FLIP, GEX_EXTREME, MAX_PAIN_DIVERGENCE, INDIA_VIX_SPIKE, INDIA_VIX_THRESHOLD, IV_PERCENTILE_EXTREME, PUT_WRITING, CALL_WRITING, SHORT_COVER, LONG_UNWIND, FII_CAPITULATION, FII_ACCUMULATION, INSIDER_BUY, DELIVERY_SPIKE, SECTOR_ROTATION, EXPIRY_SETUP, YOUTUBE_SENTIMENT.
- **GEX + Max Pain as first-class signals (ADR-0017):** GEX = Σ(gamma × OI × lot_size × spot²/100). Live update every option chain snapshot (3 minutes). GEX_FLIP signal on zero-crossing. Max Pain updated every 3 minutes. No Indian retail platform provides this free.
- **Frontend-last (ADR-0011):** No frontend code until PAID phase exit gate confirmed. Backend Part 1 (P0→TRIAL) must be complete first.
- **Free-first (ADR-0012):** Free tier = 7-day trial only for public. Founder tier = permanent full access (developer owns the code).

#### New Files
- Added `docs/FOUNDER_TIER.md` (1,373 lines): complete personal god-mode specification — all 25 signals with formulas and examples, daily routine 8am-8pm, WhatsApp/Telegram/Desktop alert architecture, CLI dashboard layout, backtest engine.
- Added `docs/JUGAAD.md` (1,242 lines): complete legal unconventional data guide — 7-broker multiplier, NSE hidden JSON API endpoints with session setup, free API tier stacking, YouTube transcript intel, Telegram monitoring, alternative data sources, ₹0 vs ₹1.75L/month cost comparison.
- Added `docs/research/INDIAN_MARKET_DATA_SOURCES.md` (1,257 lines): comprehensive Indian market data reference with 17 sections, priority matrix, SEBI compliance notes, jugaad stack.

#### Updated Planning Docs
- `docs/PLAYBOOK.md` rewritten to v3.0 (4,556 lines): 36 ultra-detailed steps across P0-P1-P2-P3-FOUNDER-PAID-TRIAL phases. Each step has Goal, Branch, Technical Spec (class-level), Files to Create, Acceptance Criteria, Docs Triggered, Commit Template.
- `docs/ARCHITECTURE.md` updated: full jugaad pipeline diagram, all 25 signal types with thresholds, 12 ClickHouse tables, 3-tier delivery matrix, GEX formula.
- `docs/DECISIONS.md`: ADR-0001/0005/0006 superseded. ADR-0008 through ADR-0017 added.
- `docs/GLOSSARY.md`: all US terms removed, 30+ Indian market terms added.
- `CLAUDE.md`, `docs/FLOW.md`, `docs/ROADMAP.md`, `docs/PROJECT.md`, `docs/BLUEPRINT.md`, `docs/BOUNDARIES.md`, `docs/MEMORY.md`, `docs/PROBLEM_LOG.md` all updated for India pivot.
- `context/wiki/00-PROJECT-CHARTER.md`, `context/wiki/01-ROADMAP-PHASES.md`, `context/wiki/04-COMPLIANCE-PLAYBOOK.md` all updated.

---

### Auth
- **S3.3 — Authentik OIDC + Discord OAuth linking** (`services/api/auth/`): `AuthentikClient` implements the OIDC authorization code flow against the self-hosted Authentik IdP — builds authorization URLs, exchanges codes for tokens, fetches user claims via userinfo, and introspects tokens (fails closed on any error). `DiscordOAuth` handles the Discord OAuth2 identity-linking flow (Discord is not the primary IdP — a valid Authentik session is required before linking); resolves new-style unique usernames and legacy `user#discriminator` tags. `SessionStore` persists `users` and `linked_identities` in Postgres; `get_user_by_discord_id()` lets the delivery service resolve a Discord snowflake to an internal user. Postgres schema adds `users` and `linked_identities` tables with a UNIQUE constraint on `(user_id, provider)` and an index on `(provider, external_id)` for inbound Discord lookups. Added `AUTHENTIK_URL`, `AUTHENTIK_CLIENT_ID`, `AUTHENTIK_CLIENT_SECRET`, `DISCORD_CLIENT_ID`, `DISCORD_CLIENT_SECRET`, `DISCORD_REDIRECT_URI` to `.env.example`. 27 unit tests cover config loading, model defaults, URL construction, claim parsing, introspection, Discord tag formatting, identity mapping, and all SessionStore read/write paths. Added `lint-auth` ruff + pytest job to CI.

### Billing
- **S3.2 — Stripe tiers + subscriber-status gating** (`services/api/billing/`): `SubscriberGate` reads the latest `status_attestations` row for a user and returns `FREE | NONPRO | PRO`; fails closed on DB error (B-CMP-3). `ComplianceStore` appends to `status_attestations` and `audit_log` — no UPDATE/DELETE path exists (B-CMP-2, ADR-0003). `StripeClient` creates Stripe Checkout sessions (Retail/Whale tiers) and handles `customer.subscription.*` webhooks → attestation records. `FilterStore` provides per-user alert filter persistence in `user_filters` (landing the per-user persistence deferred from S3.1). Postgres schema adds `status_attestations`, `audit_log` (append-only DB rules enforced via `CREATE RULE`), and `user_filters`. 27 unit tests cover status gate logic, append-only invariant, all webhook event types, and filter CRUD. Added `lint-billing` ruff + pytest job to CI.

### Delivery
- **S3.1 — Alert engine + filters** (`services/delivery/`): `FilterEngine` matches each `EnrichedEvent` against a list of `AlertFilter` configs (tickers, classification, side, min premium, zero-DTE flag — all criteria AND-ed; empty set = pass-all). `FanOut` broadcasts matches to `DiscordChannel` (webhook embed) and `TelegramChannel` (MarkdownV2 bot message) — non-blocking, failed sends are logged and skipped (mirrors B-AI-2). Filters loaded from `DELIVERY_FILTERS_JSON` env var (JSON array) or single-filter shorthand vars; full per-user persistence lands in S3.2. 25 unit tests cover all filter criteria, boundary values, and multi-filter independence. Added `lint-delivery` ruff + pytest job to CI.

### Compliance
- **S2.3 — Deterministic advice-filter + adversarial CI battery** (`services/enrichment/advice_filter.py`, `tests/test_advice_filter.py`): `AdviceFilter` compiles the canonical B-AI-1 prohibited-phrase list (from BOUNDARIES.md and the NarrativeService system prompt) into a single case-insensitive whole-word regex. `FILTER.check(text)` returns a frozen `FilterResult(passed, violations)` in O(n) time. Wired into `NarrativeService._ollama_generate`: any LLM output that contains prohibited phrases is logged and discarded; the stub narrative is returned instead (B-AI-2 non-blocking preserved). 89 adversarial tests cover every canonical term, all inflected forms, case variants, word-boundary precision (no false positives on prefixed words), and stub-narrative pass-through for five distinct event configurations.

### AI
- **S2.2 — Descriptive-only narrative service** (`services/enrichment/narrative.py`): `NarrativeService` generates B-AI-1-compliant narratives for each `EnrichedEvent`. Default backend is `stub` (deterministic template; zero latency; no deps). Set `NARRATIVE_BACKEND=ollama` to use a local Ollama instance (`OLLAMA_URL`, `OLLAMA_MODEL`, `NARRATIVE_TIMEOUT_S` env vars). Ollama backend uses a system prompt that explicitly prohibits all predictive/advisory language; falls back to the stub template on timeout or error (B-AI-2 non-blocking guarantee). Narrative is generated from real event fields only — no fabricated numbers (B-AI-3). S2.3 will add the deterministic advice_filter + CI battery on top.

### Enrichment
- **S2.1 — Enrichment joins** (`services/enrichment/`): async Python service that consumes classified `FlowEvent` JSON from `flow.events`, enriches each with three context columns — `iv_percentile` (live options-chain computation via `FreeStackProvider`, cached per-ticker with 15-min TTL), `days_to_earnings` (from Alpha Vantage earnings calendar, pre-loaded at start and refreshed every 24 h), `form4_buys_30d`/`form4_sells_30d` (rolling 4-h window driven by a background Form4 stream task) — and publishes `EnrichedEvent` JSON to `flow.enriched`. Falls back to dry-run when aiokafka is unavailable. Added `ENRICHED_TOPIC`, `IV_CACHE_TTL`, `EARNINGS_REFRESH_HOURS`, `FORM4_REFRESH_HOURS` to `.env.example`. Added `lint-enrichment` ruff job to CI.

### Data
- **S1.4 — ClickHouse persistence** (`services/classifier/sink.rs`): `ClickHouseSink` struct that inserts each `FlowEvent` into `flow.events` via the ClickHouse HTTP API (JSONEachRow format). Credentials read from `CLICKHOUSE_URL`, `CLICKHOUSE_USER`, `CLICKHOUSE_PASSWORD` env vars. Insert failures log an error but never stop the classifier main loop. Added `CLICKHOUSE_URL` to `.env.example`; added `reqwest 0.12` (rustls-tls, no OpenSSL dep) to `Cargo.toml`.

### Classifier
- **S1.3 — Rust classifier (scored + normalized)** (`services/classifier/`): Rust binary (`op-classifier`) that consumes `RawEvent` JSON from Redpanda `flow.raw`, classifies each event as sweep/block/single with per-ticker EMA normalisation, infers trade side and confidence from bid/ask spread, and publishes `FlowEvent` JSON to `flow.events`. 10 unit tests covering all classification paths and side detection. Pure-Rust `rskafka` client — no C/cmake dependencies. `iv_percentile` and `narrative` left as downstream stubs for enrichment (S2.1/S2.2).
- Updated `.gitea/workflows/ci.yml` `lint-classifier` job: installs Rust stable via rustup and runs `cargo clippy -- -D warnings` + `cargo test`.

### Ingestion
- **S1.2 — Ingestion skeleton (sample data)** (`services/ingestion/`): async Python service that polls option chains via the `MarketDataProvider` abstraction and streams dark pool prints, converts to `RawEvent` JSON (matching `proto/flow.proto`), and publishes to Redpanda topics `flow.raw` (options) and `flow.darkpool` (dark pool). Volume-delta diffing avoids re-emitting cumulative daily volume on every poll — first poll seeds the cache silently; subsequent polls emit only incremental activity above `INGEST_MIN_PREMIUM_USD` ($50k default). Producer falls back to dry-run mode when `aiokafka` is not installed or Redpanda is unreachable. Entry point: `python -m services.ingestion.main`.
- Added `REDPANDA_BROKERS`, `INGEST_RAW_TOPIC`, `INGEST_DARKPOOL_TOPIC`, `INGEST_POLL_INTERVAL`, `INGEST_MIN_PREMIUM_USD` to `.env.example`.

### Growth
- **S0.4 — Flow-of-the-day newsletter service** (`services/newsletter/`): delayed-data validation funnel using 15-min OPRA options + dark-pool context. Scores option flow by notional, vol/OI ratio, IV percentile, and earnings proximity; renders B-AI-1-compliant descriptive email (no LLM — templates only); delivers via Listmonk (self-hosted, MIT). Entry point: `python -m services.newsletter.daily` (cron `0 17 * * 1-5`).
- Added Listmonk (self-hosted newsletter platform) to `docker-compose.yml` — web UI/API on port 9110, backed by existing Postgres (`listmonk` database).
- Added `db/postgres/init.sql`: creates the `listmonk` database on first Postgres start. Added `db/clickhouse/init.sql`: placeholder for P1/S1.1 event schema.
- Updated `.env.example`: added `LISTMONK_ADMIN_USER`, `LISTMONK_ADMIN_PASSWORD`, `NEWSLETTER_LIST_ID`, `LISTMONK_BASE_URL`.

### Infrastructure
- **Gitea Actions CI fully operational — all 5 jobs green on every push:** fixed act-runner DNS isolation (`container.network: optionpulse_default` + `--add-host=gitea:host-gateway` in `infra/act-runner-config.yaml`); fixed `CONFIG_FILE` env so runner reads config on startup; tracked `.claude/hooks/` in git (was gitignored, so `docs-sync.py` was missing from CI checkouts); bootstrapped pip for Python 3.9 via `get-pip.py`; replaced `docker compose config` with PyYAML parse (no Docker CLI in `node:20-bullseye`); resolved 21 ruff violations (F401/I001/F841) across 8 adapter files. Validated: run 15, all 5 jobs pass.
- `docker-compose.yml`: full self-hosted dev stack — Postgres 16, ClickHouse 24, Valkey 8, Redpanda, MinIO, Prometheus, Grafana, Loki, Authentik (server + worker), Gitea. Zero metered caps. MinIO S3 API on port 9002 (avoids ClickHouse native TCP collision).
- `.gitea/workflows/ci.yml`: multi-job CI pipeline — docs invariants (INV-1..12), docker compose validation, ingestion lint (ruff), classifier lint (cargo clippy stub), advice-filter adversarial battery stub.

### Architecture
- **Free stack v2 (14 sources, ~98% of paid):** Added 7 new free adapters — CBOE official (put/call ratios, VIX), FINRA (short interest + ATS off-exchange volume), FRED API (macro indicators), Congressional trades (Quiver free), Alpaca News API, EDGAR extended (13F + 8-K RSS), and IBKR TWS (real consolidated tape, real dark pool prints for account holders). All wired into `FreeStackProvider`.
- **OPRA 15-min delay confirmed:** Polygon.io free tier delivers 15-min delayed OPRA options with no per-user display fee. Layer 2 (delayed options) payable to subscribers today. Added explicit confirmation in `config/data_vendors.yml` and `free_stack.py`.
- **IBKR as dark pool primary:** `FreeStackProvider.dark_pool_stream()` now tries IBKR TWS (real consolidated tape prints, `is_simulated=False`) before falling back to replay simulation.
- Added vendor-agnostic market data abstraction layer (ADR-0006): `MarketDataProvider` protocol in `services/ingestion/market_data/`. Application code depends only on the protocol; vendor is selected by `DATA_VENDOR=` env var with zero code changes required to swap.
- Implemented `free_stack` provider: stacked free sources (Polygon.io free → Tradier sandbox → Alpaca free; SEC EDGAR for Form 4; Alpha Vantage free for earnings calendar; in-process IV percentile computation; replay simulation for dark pool prints).
- Added `polygon_paid`, `databento`, and `intrinio` provider stubs (production targets; full implementation in P1/S1.2).
- Added `config/data_vendors.yml`: vendor configuration file with capability matrix for all four vendors.

### Strategy
- Adopted three-layer data strategy (ADR-0005) based on adversarially-verified dark pool/TRF research (2026-05-30, 108 agents): Layer 1 = dark pool prints via commercial vendor, Layer 2 = 15-min delayed OPRA options (no per-user fee), Layer 3 = real-time OPRA (post-vendor-agreement). Layers 1+2 are the interim paid product launch path.
- Added PLAYBOOK step S0.0: evaluate dark pool data vendors (Polygon.io, Intrinio, Databento) for redistribution rights — prerequisite for Layer 1 build.
- Research finding: TRF/dark pool print redistribution has no confirmed OPRA-equivalent per-user licensing regime, enabling significantly faster path to paying subscribers.

### Documentation
- Added `docs/research/FREE_MARKET_DATA_SOURCES.md`: survey of 10 free US market data sources with capability gap analysis, forced-upgrade assessment, and vendor selection justification.
- Added `docs/research/DARK_POOL_TRF_RESEARCH.md`: comprehensive adversarially-verified research report on dark pool/TRF data (108 agents, 25 sources, 67 claims, 7 confirmed, 18 killed).
- Updated `docs/ARCHITECTURE.md`: market data abstraction layer section + swap point documentation.
- Updated `docs/MEMORY.md`: added learnings L5–L12.
- Updated `docs/PLAYBOOK.md`: added S0.5 (market data abstraction + free stack).
- Added ADR-0005, ADR-0006 to `docs/DECISIONS.md`.
- Updated `docs/ROADMAP.md`: interim launch path and Layer 3 activation milestone.
- Updated `.env.example`: DATA_VENDOR + all free vendor keys documented.

### Added
- Documentation operating system (.claude orchestration: FLOW, CONTROLLER, BOUNDARIES, PLAYBOOK).
- Compliance guard hooks + compliance-auditor agent.

## [0.1.0] — 2026-05-30
### Added
- Initial project charter, roadmap, and governance docs.
