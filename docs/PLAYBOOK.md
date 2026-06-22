<div align="center">

# PLAYBOOK — Step Catalog & Current-Step Pointer

> **The 4th brain. Drives `/flow next`.** A flat, ordered list of concrete steps. FLOW reads this to know exactly what to do next, which files to touch, which docs to trigger, and how to commit.

**Owns:** the step catalog + current-step pointer + git conventions &nbsp;•&nbsp; **Version:** `3.1`
**Project Version:** `0.2.0` &nbsp;•&nbsp; **Iteration:** `ITER-002` &nbsp;•&nbsp; **Plan overhaul:** `ADR-0020 (2026-06-05)`

> **ADR-0020 overhaul applied 2026-06-05.** 7-broker stack (ADR-0018), 28 signal types (ADR-0019), MCX commodity F&O, BSE hidden APIs, god-tier FOUNDER features. All step definitions carry forward; P0.1 position confirmed. Open: PRB-004, PRB-005, PRB-006 (new ToS reviews — gate Paid Tier delivery from new data sources).

</div>

---

## Current Position

| Field | Value |
|---|---|
| Phase | **Scale (P5)** (Part 2 — Frontend, final phase; entered 2026-06-17 — FE3 exit gate PASSED, phase-gatekeeper ADVANCE [FE3.1–FE3.4 all Done, frontend CI green 15/15, docs synced, no open S1/S2]. Part 1 Backend P0→TRIAL + FE1 + FE2 + FE3 all build-complete) |
| Current Step | **P5.H2 (rest) — Engine correctness** (BUG-23 max-pain empty-chain guard · BUG-26 confidence quantization · BUG-27 enrichment `N/A` render). The config-unify + BUG-24/25 portion landed `38d04b8`; this completes H2. Next in the money-core no-skip order after P5.H5 landed. Run `/flow next`. Full plan in **§ P5 — Money-Core Production Execution Order** below. |
| Next Step | **Money-Core Production Execution Order (ADR-0038) — complete, nothing skipped.** **Harden:** P5.H1 → P5.H5 (CI runs all dirs) → P5.H2-rest (BUG-23/26/27) → P5.H4 (billing/auth/runtime). **Edge core:** P5.G1 (production backtest + paper-trade) → P5.G2 (multi-broker hand-off) → P5.G6 (god-mode) → P5.G5 (calibration). **Platform:** P5.G3 (AI swap + BUG-18) → P5.G4 (observability) → P5.G7 (perf + BUG-28/H3 + BUG-43/H6). **Frontend:** P5.F1→F8. **Validate:** P5.G8. **Run path + cockpit + capstone:** P5.1→P5.3 → P5.4 → P5.5→P5.10 → P5.11. See the full ordered table below. |
| Last Done | **P5.H5 — CI trustworthiness** ✅ 2026-06-22 (branch `feat/p5-h5-ci`, PR #77, main `7c5a0b2`, CI GREEN). Closes PRB-011/BUG-41: `ci.yml` now runs the 5 never-run suites (`signals`/`jugaad`/`onboarding`·`analytics`·`backtest` + `execution`/`observability`/`perf`) with `--asyncio-mode=auto`+`pytest-asyncio` (async tests RUN, proven by a deliberately-broken async test that FAILS); `lint-all-services` ruffs all 15 Python services (F401 in `broker_handoff.py` fixed); `fastapi-smoke` boots `build_app()` over live PG+CH and probes `/healthz`+a gated route (`tests/api/test_app_smoke.py`); `schema-contract` gates FlowEvent across proto↔Rust↔ClickHouse (`ci/schema_contract_ci.py`, opened PRB-018 for 3 unpersisted fields); `advice-ollama-gate` extends `ci/advice_filter_ci.py` (LLM path filters directive→template, B-AI-1/B-AI-2). The smoke job surfaced 3 real CI-env gaps fixed as image-only shims (pyyaml transitive import, py3.9 union-eval via `eval_type_backport`, postgres init-auth via `POSTGRES_HOST_AUTH_METHOD=trust`); no app changes. |
| Last Done | **P5.H1 — Compliance-critical correctness** ✅ 2026-06-20 (branch `feat/p5-h1-compliance`, PR #76, main `a5a2538`, CI green 15/15) — all ten PRB-012 bugs fixed + tested: BUG-14 trial-gate PK (`WHERE user_id`), BUG-15 ClickHouse readers parameter-bound, BUG-16/17 advice-filter on full narrative / pre-HTML, BUG-18 NFKC + Unicode-Cf strip, BUG-19/F16 single-source banned tokens (`web/lib/banned_tokens.json` + drift test), BUG-20/21 tier_min direction corrected to `tier_min >= user_index` (verified `can_access_signal` was itself inverted — founder edge leaked to paid; fixed gate + pipeline + consumer, 25×3 no-leak property test), BUG-22 trial digest source-cleared, BUG-F3 history narrative screened server-side. boundary-guardian ALLOW. PRB-012 + RISK-01..04 Resolved. pytest 512 / vitest 73 / ruff + tsc clean. |
| Last Done | **P5.H2 (partial) — confidence config unification + BUG-24 + BUG-25** ✅ 2026-06-18 (branch `feat/p5-h2-engine`, commit `38d04b8`) — versioned `[confidence]` section in `services/classifier/config/thresholds.toml` is now the single source read by the Rust classifier (`config.rs`), the Python `ConfidenceEngine` (`services/signals/confidence.py` via `calibration/config.py`, with tomllib/tomli/default fallback), and — next — the backtest. **BUG-24:** `signals::apply_confidence_multipliers` computes FII alignment from `direction_for` + live FII net flow (neutral multiplier for ambiguous signals like OI_SPIKE) instead of the never-set `fii_signal_aligned` flag that silently damped every signal ~15%; dead field removed; Python mirror via `signal_direction_for`/`fii_aligned`. **BUG-25:** `context.rs` reads the PCR very-extreme band from config, not the literal `0.4/1.6`. Verified: `cargo test` 45/45 + `cargo clippy -D warnings` clean; `pytest` 31/31 (`test_confidence` + new `test_thresholds_config`) + ruff clean. Remaining H2: BUG-23 max-pain empty-chain guard, BUG-26, BUG-27 `N/A` render. |
| Last Done | **FE3.4 — Delivery-preferences view + nav + FE3 validation (FE3 build-complete)** ✅ Done 2026-06-17 (branch `feat/fe3-4-prefs-validation`, PR #73, main `8fdcc23`, CI green 15/15) — `web/app/dashboard/preferences/page.tsx` SSR tier-gate (paid/founder → read-only channel state + daily-cap; trial/anon → `LockedPanel` — B-CMP-3), `web/components/DeliveryPreferences.tsx` (pure `DAILY_EMAIL_CAP=20` mirror of backend `MAX_EMAILS_PER_DAY_PER_SUBSCRIBER`, `isPrefsEntitled`, `deliveryStateForTier` → empty for trial/anon, no client write path — read-only, ADR-0027), `web/app/dashboard/layout.tsx` (dashboard nav `NAV_LINKS` filters/history/preferences; each route independently SSR tier-gated), `web/__tests__/preferences_copy.test.ts`. Local + Gitea FE gate green: lint, tsc, next build, vitest 68/68. |
| Last Done | **FE2.3 — FE2 validation e2e + docs sync (FE2 build-complete)** ✅ Done 2026-06-16 (branch `feat/fe2-3-validation`, CI green) — `tests/e2e/test_fe2_pdf_e2e.py` wires real generator+delivery over fakes: AC1 real `%PDF` bytes (WeasyPrint, per-test importorskip), AC2 advice-filter source-scan of the rendered HTML (empty+populated) = zero banned words (B-AI-1), AC3 trial excluded at send time + all-trial cohort sends nothing (B-CMP-3), AC4 one INSERT-only `weekly_pdf_sent` audit (B-CMP-2). AC2 surfaced + fixed a B-AI-1 issue: an HTML comment `<!-- Top Signals Section -->` survived Jinja render and tripped the *signal* ban → renamed to `Top Order Flow Detections Section`. `.gitea/workflows/ci.yml` `lint-reports` now also runs the e2e file (only job with WeasyPrint+jinja2). |
| Blocked by | **Nothing — all redistribution-ToS blockers Resolved 2026-06-15 (ADR-0023):** PRB-002/004/005/006 cleared by the `PAID_CLEARED_SOURCES` allowlist (paid = Kite + Bhavcopy only; NSE-hidden/Shoonya/AliceBlue/BSE-hidden are Tier-0 only). PRB-003 CLOSED 2026-06-12. |
| Plan version | ADR-0020 (2026-06-05 god-tier overhaul) — 7-broker, 28 signals, MCX, BSE APIs |

---

## P5 — Money-Core Production Execution Order (ADR-0038)

> The complete, **no-skip** order in which the remaining P5 steps are built. Each work-item from the
> production plan maps to exactly one PLAYBOOK step below; `/flow next` walks this list top-to-bottom.
> Hardening (the existential compliance + CI + prerequisites) lands **before** the edge core, so the
> H1-skip cannot recur. Every step ships implemented → tested (cargo/pytest/CI) → committed — no stubs.

| # | Item | Step | Title | Status |
|:--:|---|---|---|:--:|
| 1 | A0 | **P5.H1** | Compliance-critical correctness — advice-filter exact-string, trial-gate `WHERE user_id`, ClickHouse SQLi, tier no-leak (PRB-012, BUG-14–22) | ✅ Done |
| 2 | A1 | **P5.H5** | CI trustworthiness — run the 5 never-run test dirs + lint 7 services + `pytest-asyncio` + `build_app()` smoke (PRB-011, BUG-41) | ✅ Done |
| 3 | A2 | **P5.H2** | Engine correctness — shared `thresholds.toml` + BUG-24 + BUG-25 ✅ landed (`38d04b8`); **BUG-23 max-pain guard · BUG-26 quantization · BUG-27 `N/A` render** remaining | ⏳ Next |
| 4 | A3 | **P5.H4** | Billing / auth / runtime hardening — webhook idempotency, rate limits, SSE per-user cap (PRB-015, BUG-35–40) | 🔲 Pending |
| 5 | B1+B2 | **P5.G1** | Production backtest (`FnoCostModel` STT/GST/lot, ~11 signals, param queries, reproducibility, walk-forward) + `OrderIntent` + `PaperBook` + `paper_trade_book` migration 004 | 🔲 Pending |
| 6 | B3 | **P5.G2** | Multi-broker manual-confirm hand-off (REST-shaped per-broker, live-session failover) + `order_intent_log` — never auto-submits | 🔲 Pending |
| 7 | B4 | **P5.G6** | Founder god-mode access (deployed + local, fail-closed, no `PAID_CLEARED_SOURCES` bypass, no ToS-immunity) | 🔲 Pending |
| 8 | B5 | **P5.G5** | Internal self-tuning calibration — win-rate → thresholds only, **never surfaces** + migration 005 | 🔲 Pending |
| 9 | C1 | **P5.G3** | Multi-provider AI swap (`stub\|ollama\|anthropic` `claude-opus-4-8`, backoff+breaker, one B-AI-1 chokepoint) + **BUG-18** filter NFKC | 🔲 Pending |
| 10 | C2 | **P5.G4** | Backend observability — structlog JSON + Prometheus `/metrics` + OTel tracing + OSS compose | 🔲 Pending |
| 11 | C3 | **P5.G7** | Caching/perf — `bounded_ttl` + stampede guard + `StageProfiler`; folds **BUG-28** sentinel (H3) + **BUG-43** ClickHouse ORDER BY (H6) | 🔲 Pending |
| 12 | C4 | **P5.F1–F8** | Frontend production program — design system · TanStack Query+states · error boundary · RHF+zod · WCAG-AA+responsive · perf+IST/₹ · Playwright/axe CI · CSP/CSRF (PRB-017, BUG-F1–F18) | 🔲 Pending |
| 13 | — | **P5.G8** | God-tier batch validation + **docs/USER_MANUAL + FLOW sync** (`/compliance`, no win-rate leak, no auto-exec, INV-1..12) | 🔲 Pending |
| 14 | — | **P5.1–P5.3** | Local run path — API container + `op api` · fail-clear env + mount signup/billing · Authentik OIDC blueprint + founder bootstrap (PRB-009/010, BUG-01–13) | 🔲 Pending |
| 15 | — | **P5.4** | Landing-page login link + client tutorial | 🔲 Pending |
| 16 | — | **P5.5–P5.10** | Founder Cockpit UI — app shell · Recharts · ops panel · admin surfaces · settings · validation (ADR-0029) | 🔲 Pending |
| 17 | — | **P5.11** | Capstone — end-user `docs/USER_MANUAL.md` + reusable `/usage-manual` skill (ADR-0033 Definition of Done) | 🔲 Pending |

**Notes (so nothing is lost):**
- **BUG-27** (narrative renders `N/A` not misleading `0.0`) + **BUG-23**/**BUG-26** are the *remaining* P5.H2 items in row 3 — they are **not** dropped, they follow H1/H5.
- **P5.H3** (ingestion integrity, BUG-28) and **P5.H6** (data layer, BUG-43) are **folded into P5.G7** (row 11), which owns the shared caching/data surface; their PROBLEM_LOG entries (PRB-014/016) close there.
- **Docs/FLOW sync** is done two ways: (a) *every* step syncs its CONTROLLER-named docs + `make doctor` before push (Git Conventions below); (b) the P5.G-body rewrite to production specs is ✅ **done** (commit `00154a9`); (c) the batch-wide doc/USER_MANUAL/FLOW reconciliation is **P5.G8** (row 13) + **P5.10/P5.11**.
- The "make money" / auto-execution / single-vendor / win-rate-surfacing guardrails hold across **every** row (ADR-0038, unchanged).

---

## Git Conventions (apply to every step)

- One commit per step. Never combine steps.
- `git add` **only** the files the step lists. Never `git add .` / `-A`.
- Commit message = the step's template. Never `--no-verify`. Never force-push.
- Branch name = the step's branch. Base = `main`; rebase if behind.

**Full branch lifecycle — follow this exact sequence every step:**

```
1. git checkout -b {branch} origin/main   # base off latest main, never off a prior step branch
2. # ... do the work, one commit ...
3. make doctor                             # invariants must be green before push
4. git push gitea-local {branch}          # CI trigger: Gitea Actions runs on self-hosted runner
5. git push -u origin {branch}            # GitHub mirror (PR tracking)
6. gh pr create --base main --head {branch} --title "..." --body "..."
7. # WAIT for Gitea CI to go green (check http://localhost:3002)
8. gh pr merge {number} --merge --delete-branch   # merge on GitHub; deletes GitHub remote branch
9. git push gitea-local --delete {branch} # delete Gitea feature branch
10. git checkout main && git pull          # sync local main from GitHub
11. git push gitea-local main             # CRITICAL: keep Gitea main in sync with GitHub main
12. git branch -d {branch}               # delete local branch (remote already gone)
```

> **Why step 11 is mandatory:** Merging on GitHub updates `origin/main` but never touches Gitea.
> Without this push, Gitea `main` drifts behind GitHub on every step — breaking any dev who
> clones from Gitea and causing CI results to reflect stale code. Always push main to both remotes.
>
> **Why `--delete-branch` on every merge:** GitHub is also set to auto-delete merged branches
> (`delete_branch_on_merge = true`), so this is doubly enforced — no stale branches ever float
> in the Pull Requests tab. Never push intermediate/working branches that aren't the final PR branch.

---

## Step Catalog

### Historical Completed Steps (ITER-001 — US Market Infrastructure)

> These steps represent real completed work from ITER-001 (US market plan). The core pipeline
> infrastructure — Rust classifier, ClickHouse, Redpanda, enrichment, delivery, auth, billing — is
> built and valid. The India pivot (ITER-002) replaces data sources and compliance framing, not
> the pipeline architecture.

| Step | Title | Notes | Status |
|---|---|---|:---:|
| S0.0 | Evaluate dark pool data vendors | Vendor research — now using NSE bulk/block instead | ✅ Done |
| S0.1 | OPRA vendor agreement | Superseded — no license needed for India (ADR-0008) | ✅ Done |
| S0.2 | Draft research-not-advice ToS | Done — needs India/SEBI update in P0.8 | ✅ Done |
| S0.3 | Repo + dev stack + CI runner | Fully valid — docker-compose, Gitea Actions, self-hosted runner | ✅ Done |
| S0.4 | Newsletter validation funnel | Done — will be repurposed for Indian F&O digest | ✅ Done |
| S0.5 | Market data abstraction + free stack | Architecture valid — adapters replaced with Indian sources | ✅ Done |
| S1.1 | Event schema + stream topic | Done — schema updated for Indian F&O in P0.3 | ✅ Done |
| S1.2 | Ingestion skeleton (sample data) | Done — consumer skeleton valid, data source replaced | ✅ Done |
| S1.3 | Rust classifier (scored + normalized) | Done — OI spike/sweep/block/PCR logic added | ✅ Done |
| S1.4 | ClickHouse persistence | Done — sink valid, schema extended in P0.3 | ✅ Done |
| S2.1 | Enrichment joins (IV/earnings/Form4/0DTE) | Done — Indian context enrichment in P2.1 | ✅ Done |
| S2.2 | AI narrative (stub/Ollama) descriptive-only | Done — Indian narrative in P2.4, ADR-0002 still applies | ✅ Done |
| S2.3 | Advice-filter + adversarial battery (CI) | Done — SEBI-framed terms in P2.5 | ✅ Done |
| S3.1 | Alert engine + filters | Done — email-first channel in P3.2 | ✅ Done |
| S3.2 | Stripe billing + status gating | Done — Razorpay replaces Stripe in P3.4 | ✅ Done |
| S3.3 | Auth (Authentik) + Discord OAuth | Done — 3-tier auth in P3.6 | ✅ Done |

---

### Phase P0 — Foundation & Jugaad Stack

#### P0.1 — Multi-Broker Jugaad Stack + NSE Hidden API Layer ✅ Done (2026-06-05)

**Goal:** Wire all 5 broker APIs simultaneously plus NSE's undocumented JSON endpoints, YouTube transcript intelligence, and Telegram public channel monitoring into a single `MultiProviderRegistry` with auto-failover — this is the entire data acquisition foundation that every subsequent phase depends on.

**Branch:** `p0/p01-multi-broker-jugaad-stack`

**Technical Spec:**

`services/ingestion/market_data/adapters/kite.py`:
```
KiteAdapter(BaseMarketDataAdapter):
  __init__(api_key, api_secret, access_token_path="/run/secrets/kite_token"):
    - Load access token from file (B-SEC-1: never hardcode)
    - Initialize kiteconnect.KiteConnect with api_key
    - Schedule daily session refresh at 07:00 IST via APScheduler
    - Subscribe to 3000 instruments across 3 WebSocket connections (KiteTicker)
    - Partition instruments: connection_0 = indices + top 1000, connection_1 = mid 1000, connection_2 = bottom 1000

  connect() -> None:
    - Open all 3 KiteTicker connections concurrently (asyncio.gather)
    - Register on_ticks, on_connect, on_close, on_error callbacks per connection
    - on_error: log + signal health_registry.mark_unhealthy("kite") + trigger failover

  on_ticks(ws, ticks: list[dict]) -> None:
    - Validate: skip if tick["last_price"] == 0 or tick["instrument_token"] not in registry
    - Dedup: SET kite:dedup:{token}:{timestamp_ms//100} EX 1 in Valkey; skip if already set
    - Map kite tick dict → RawEvent proto-compatible dict (instrument_token, tradingsymbol, last_price, oi, volume, timestamp)
    - Publish to Redpanda topic flow.raw via AIOKafkaProducer (key = instrument_token bytes)

  refresh_session() -> None:
    - Called daily at 07:00 IST
    - POST kiteconnect request_access_token with stored request_token
    - Write new access_token to /run/secrets/kite_token (atomic write via tempfile + os.replace)
    - Reconnect all 3 WebSocket connections with new token

  get_instruments() -> list[dict]:
    - GET https://api.kite.trade/instruments with auth header
    - Filter: exchange in {"NFO", "BFO"} (F&O only) AND tradingsymbol matches F&O pattern
    - Cache result in Valkey key instruments:kite EX 86400 (refresh daily)
    - Return list of {instrument_token, tradingsymbol, name, expiry, strike, segment, lot_size}
```

`services/ingestion/market_data/adapters/upstox.py`:
```
UpstoxAdapter(BaseMarketDataAdapter):
  __init__(api_key, api_secret, access_token_path="/run/secrets/upstox_token"):
    - Load OAuth2 access token from file
    - Initialize upstox_client with access_token
    - Max 200 instruments per WebSocket connection (Upstox limit)
    - Subscribe only to top-200 liquid F&O instruments (failover slice)

  connect() -> None:
    - Open upstox_client.MarketDataStreamer WebSocket
    - Register on_message, on_error, on_open callbacks
    - on_message: deserialize protobuf FeedResponse → RawEvent dict → Redpanda flow.raw

  on_error(ws, error) -> None:
    - Log error with instrument count and timestamp
    - health_registry.mark_unhealthy("upstox")
    - Emit Prometheus counter: provider_errors_total{provider="upstox"}

  get_instruments(limit=200) -> list[dict]:
    - GET https://api.upstox.com/v2/market-quote/instruments?segment=NFO
    - Sort by OI descending (most liquid first)
    - Return top 200 only
```

`services/ingestion/market_data/adapters/dhan.py`:
```
DhanAdapter(BaseMarketDataAdapter):
  __init__(client_id, access_token_path="/run/secrets/dhan_token"):
    - Load persistent token (Dhan does not require daily re-login — advantage over Kite)
    - Initialize dhanhq.marketfeed.DhanFeed with client_id + token
    - Token TTL: 30 days; refresh reminder logged at 25 days

  connect() -> None:
    - DhanFeed.connect() with on_message=self.on_message, on_close=self.on_close
    - Subscribe instruments list: top 500 F&O by OI

  on_message(data: dict) -> None:
    - Map Dhan feed format → RawEvent dict
    - Publish to Redpanda flow.raw with source="dhan" tag
```

`services/ingestion/market_data/adapters/fyers.py`:
```
FyersAdapter(BaseMarketDataAdapter):
  __init__(client_id, access_token_path="/run/secrets/fyers_token"):
    - Load access token (daily refresh via FyersModel.generate_auth_code flow)
    - Initialize fyersapiv3.FyersDataSocket

  connect() -> None:
    - data_socket.connect()
    - Subscribe to top 300 liquid F&O symbols in Fyers format ("NSE:NIFTY24JAN18000CE")
    - on_message: map → RawEvent → Redpanda flow.raw with source="fyers"

  _symbol_to_fyers_format(tradingsymbol: str) -> str:
    - Convert NSE symbol e.g. "NIFTY24JAN18000CE" → "NSE:NIFTY24JAN18000CE"
```

`services/ingestion/market_data/adapters/angel.py`:
```
AngelOneAdapter(BaseMarketDataAdapter):
  __init__(api_key, client_id, mpin_path="/run/secrets/angel_mpin"):
    - SmartConnect login with api_key + client_id + totp (pyotp from secret)
    - SmartWebSocketV2 for WebSocket streaming
    - Subscription mode: 3 (SNAP_QUOTE, includes OI data)

  connect() -> None:
    - SmartWebSocketV2.connect()
    - subscribe(mode=3, token_list=[{"exchangeType": 2, "tokens": [...]}])
    - on_data: map SmartWebSocketV2 tick → RawEvent → Redpanda flow.raw source="angel"

  _generate_totp(totp_secret: str) -> str:
    - pyotp.TOTP(totp_secret).now()
    - totp_secret loaded from /run/secrets/angel_totp
```

`services/ingestion/market_data/adapters/shoonya.py`:
```
ShoonyaAdapter(BaseMarketDataAdapter):
  __init__(user_id_path, password_path, totp_secret_path, vendor_code_path, api_key_path):
    - Load credentials from /run/secrets/ paths
    - Authenticate: NorenApi.login(userid, password, twoFA=totp, vendor_code, api_secret, imei)
    - ShoonyaApi.subscribe() for WebSocket streaming
    - No daily expiry — token valid ~30 days (Shoonya advantage over Kite/Fyers)
    - Supports MCX segment: subscribe with exchange="MCX" for commodity F&O
    - WebSocket: No published instrument cap (tested at 500+ without throttling)

  connect() -> None:
    - NorenApi.start_websocket(subscribe_callback=on_message, socket_open_callback=on_open)
    - Subscribe NSE F&O instruments + MCX commodity instruments (CRUDEOIL, GOLD, SILVER, NATURALGAS)

  on_message(msg: dict) -> None:
    - Map Shoonya tick to RawEvent: lp=last_price, oi=oi, v=volume
    - Exchange: "NSE" or "MCX" from msg["e"]
    - Publish to Redpanda flow.raw with source="shoonya"

  get_instruments(exchange: str = "NSE") -> list[dict]:
    - For NSE: download from https://api.shoonya.com/NSE_symbols.txt.zip
    - For MCX: download from https://api.shoonya.com/MCX_symbols.txt.zip
    - Parse pipe-delimited file: token|symbol|lot_size|tick_size
    - Cache in Valkey instruments:shoonya:{exchange} EX 86400
```

`services/ingestion/market_data/adapters/alice.py`:
```
AliceBlueAdapter(BaseMarketDataAdapter):
  __init__(user_id_path, api_key_path, password_path):
    - Load from /run/secrets/ paths
    - alice = AliceBlue(user_id=user_id, api_key=api_key, password=password)
    - alice.get_session_id()  # generates session (valid until midnight)
    - No stated instrument cap on WebSocket (tested at 500+ instruments)

  connect() -> None:
    - alice.start_websocket(on_tick=on_message, run_in_background=True)
    - Subscribe all F&O instruments (unlimited cap is Alice Blue advantage)

  on_message(tick: dict) -> None:
    - Map Alice Blue tick format to RawEvent standard dict
    - Publish to Redpanda flow.raw with source="alice"

  get_instruments() -> list[dict]:
    - alice.get_instrument_for_fno(underlying="NSE")
    - Cache in Valkey instruments:alice EX 86400
```

`services/ingestion/market_data/adapters/nse_hidden.py`:
```
NSEHiddenAdapter:
  BASE = "https://www.nseindia.com"
  ENDPOINTS = {
    "option_chain_index": "/api/option-chain-indices?symbol={symbol}",
    "option_chain_equity": "/api/option-chain-equities?symbol={symbol}",
    "fii_dii": "/api/fiidiiTradeReact",
    "pcr": "/api/liveanalysis-pcr-allcombined",
    "all_indices": "/api/allIndices",
    "market_status": "/api/marketStatus",
  }
  HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/option-chain",
  }

  __init__():
    - aiohttp.ClientSession with cookie_jar=aiohttp.CookieJar()
    - Rate limiter: 1 request per 3 minutes per endpoint (token bucket, Valkey-backed)
    - Session refresh: GET BASE (HTML) every 25 minutes to keep session cookie alive

  _refresh_session() -> None:
    - GET https://www.nseindia.com (plain HTML request to acquire cookies)
    - Cookies stored in session.cookie_jar automatically by aiohttp
    - Log: "NSE session refreshed at {timestamp}"

  _get(endpoint_key: str, **format_kwargs) -> dict:
    - Check rate limit token (Valkey DECR nse:ratelimit:{endpoint_key}; EXPIRE 180)
    - If no token: sleep until next available slot
    - GET BASE + ENDPOINTS[endpoint_key].format(**format_kwargs) with HEADERS
    - If 401/403: call _refresh_session() and retry once
    - If 429: exponential backoff (30s, 60s, 120s), alert founder on 3rd failure
    - Return response.json()

  option_chain(symbol: str) -> dict:
    - endpoint = "option_chain_index" if symbol in {"NIFTY","BANKNIFTY","FINNIFTY","MIDCPNIFTY"} else "option_chain_equity"
    - raw = await _get(endpoint, symbol=symbol)
    - Return parsed dict: {symbol, timestamp, underlying_value, strikes: [{strike, CE: {oi, volume, iv, delta, gamma, theta, last_price}, PE: {...}}, ...]}
    - Parse from raw["records"]["data"] list

  fii_dii() -> dict:
    - raw = await _get("fii_dii")
    - Return {date, fii_buy_value, fii_sell_value, fii_net_value, dii_buy_value, dii_sell_value, dii_net_value}
    - Values are in crores INR

  india_vix() -> float:
    - raw = await _get("all_indices")
    - Find entry where "indexSymbol" == "India VIX" in raw["data"]
    - Return float(entry["last"])

  pcr(symbol: str = "NIFTY") -> float:
    - raw = await _get("pcr")
    - Find entry for symbol, return put_call_ratio float

  market_status() -> str:
    - raw = await _get("market_status")
    - Return raw["marketState"][0]["marketStatus"]  # "Open" or "Closed"
```

`services/ingestion/market_data/adapters/youtube_intel.py`:
```
YouTubeIntelAdapter:
  CHANNELS = {
    "ET_NOW":     "UCHqKBFZxGqIdM0h0Qm_sXcQ",
    "ZEE_BIZ":    "UCkOgW4AaTRzXEeEJGjQnB6g",
    "CNBCTV18":   "UC23kHaJCUCZHX0l5Xz1PUCA",
    "BLOOMBERG_QUINT": "UCzK2C3QDlLJMkD8sGFRHb9A",
  }
  TICKER_REGEX = r'\b(RELIANCE|TCS|HDFC(?:BANK)?|INFY|ICICI(?:BANK)?|SBIN|BAJFINANCE|HINDUNILVR|ITC|KOTAKBANK|LT|ASIANPAINT|AXISBANK|MARUTI|SUNPHARMA|TITAN|WIPRO|NTPC|POWERGRID|ULTRACEMCO|NIFTY|BANKNIFTY)\b'

  __init__():
    - youtube_transcript_api.YouTubeTranscriptApi (no auth needed, MIT license)
    - Valkey key prefix: ytintel:
    - Poll interval: 15 minutes during market hours (09:00-17:00 IST), 60 min outside

  get_latest_video_id(channel_id: str) -> str:
    - GET https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}
    - Parse Atom feed, return latest <yt:videoId> entry
    - Cache in Valkey ytintel:latest:{channel_id} EX 300

  fetch_transcript(video_id: str) -> list[dict]:
    - YouTubeTranscriptApi.get_transcript(video_id, languages=["en", "hi"])
    - Returns list of {text, start, duration}
    - Cache in Valkey ytintel:transcript:{video_id} EX 3600

  extract_mentions(transcript: list[dict]) -> list[dict]:
    - For each segment: re.findall(TICKER_REGEX, segment["text"].upper())
    - For each ticker found: {ticker, channel, video_id, text=segment["text"], ts=segment["start"], confidence=0.6}
    - Boost confidence to 0.9 if segment also contains price-like pattern r'\b\d{4,6}\b'

  poll_all_channels() -> list[dict]:
    - For each channel: get_latest_video_id → fetch_transcript → extract_mentions
    - Deduplicate: skip if ytintel:seen:{video_id} exists in Valkey
    - SET ytintel:seen:{video_id} EX 86400 after processing
    - Store all mentions in ClickHouse flow.youtube_mentions
    - Return list of new mentions for immediate signal evaluation
```

`services/ingestion/market_data/adapters/telegram_intel.py`:
```
TelegramIntelAdapter:
  PUBLIC_CHANNELS = [
    "NSEBSEUpdates", "IndiaStocksNews", "nifty_options_flow",
    "optionstradingIndia", "dalal_street_analysis",
  ]
  OPERATOR_PATTERN_REGEX = r'(?i)(buy now|target \d+|breakout|urgent|must buy|100% return)'
  TICKER_REGEX = same as YouTubeIntelAdapter.TICKER_REGEX

  __init__(api_id_path, api_hash_path):
    - Load api_id + api_hash from /run/secrets/telegram_api_{id,hash}
    - Telethon.TelegramClient("telegram_session", api_id, api_hash)
    - Session file stored in /data/telegram_session (persisted volume)

  start() -> None:
    - await client.start()
    - Register handler: @client.on(events.NewMessage(chats=PUBLIC_CHANNELS))
    - Never join private groups, never bypass auth — public channels only (legal)

  on_new_message(event) -> None:
    - text = event.message.text
    - channel = event.chat.username
    - tickers = re.findall(TICKER_REGEX, text.upper())
    - is_operator_pattern = bool(re.search(OPERATOR_PATTERN_REGEX, text))
    - If tickers or is_operator_pattern:
        mention = {channel, message_id=event.id, text, tickers, is_operator_pattern, ts=event.date}
        Store in ClickHouse flow.telegram_mentions
        If is_operator_pattern AND len(tickers) > 0: emit OPERATOR_PATTERN alert to Redpanda flow.events
```

`services/ingestion/market_data/registry.py`:
```
MultiProviderRegistry:
  PROVIDER_PRIORITY = ["kite", "upstox", "dhan", "fyers", "angel", "shoonya", "alice"]

  __init__():
    - adapters: dict[str, BaseMarketDataAdapter] = {} (populated by register())
    - health: dict[str, bool] = {name: True for name in PROVIDER_PRIORITY}
    - Prometheus gauge: provider_health{provider=...} = 1/0
    - Health check task: asyncio loop every 30 seconds

  register(name: str, adapter: BaseMarketDataAdapter) -> None:
    - adapters[name] = adapter

  start_all() -> None:
    - asyncio.gather(*[adapter.connect() for adapter in adapters.values()])
    - Start health_check_loop()

  health_check_loop() -> None:
    - Every 30 seconds:
        For each adapter: ping (GET /api/marketStatus for NSE, WS ping for brokers)
        Update health[name] and Prometheus gauge
        If primary (kite) unhealthy: log WARNING "Kite unhealthy — Upstox is hot standby"

  mark_unhealthy(name: str) -> None:
    - health[name] = False
    - Prometheus gauge provider_health{provider=name} = 0
    - Log + send founder alert via Pushover

  get_primary_provider() -> BaseMarketDataAdapter:
    - Return first adapter in PROVIDER_PRIORITY where health[name] == True

  round_robin_tick_count() -> dict[str, int]:
    - Return {name: adapter.tick_count for name, adapter in adapters.items()}
```

`services/ingestion/market_data/base.py`:
```
BaseMarketDataAdapter(ABC):
  tick_count: int = 0
  @abstractmethod connect() -> None
  @abstractmethod get_instruments() -> list[dict]
  @property name() -> str  # must be implemented
```

**Files to Create:**
- `services/ingestion/market_data/__init__.py` — package init
- `services/ingestion/market_data/base.py` — abstract base class
- `services/ingestion/market_data/registry.py` — MultiProviderRegistry
- `services/ingestion/market_data/adapters/__init__.py` — package init
- `services/ingestion/market_data/adapters/kite.py` — Kite WebSocket adapter (primary)
- `services/ingestion/market_data/adapters/upstox.py` — Upstox failover #1
- `services/ingestion/market_data/adapters/dhan.py` — Dhan failover #2
- `services/ingestion/market_data/adapters/fyers.py` — Fyers failover #3
- `services/ingestion/market_data/adapters/angel.py` — Angel One failover #4
- `services/ingestion/market_data/adapters/shoonya.py` — Shoonya (Finvasia) failover #5, zero brokerage, 500+ WebSocket instruments, MCX support
- `services/ingestion/market_data/adapters/alice.py` — Alice Blue ANT API failover #6, unlimited WebSocket instruments, MCX support
- `services/ingestion/market_data/adapters/nse_hidden.py` — NSE undocumented JSON endpoints
- `services/ingestion/market_data/adapters/youtube_intel.py` — YouTube transcript intelligence
- `services/ingestion/market_data/adapters/telegram_intel.py` — Telegram public channel monitor
- `tests/ingestion/test_nse_hidden.py` — mock aiohttp responses; test session refresh, rate limit, option chain parse, VIX extraction, PCR parse
- `tests/ingestion/test_youtube_intel.py` — mock YouTubeTranscriptApi; test ticker extraction regex for all 25 tickers, confidence boosting, dedup via Valkey mock
- `tests/ingestion/test_registry.py` — test failover logic, health check state transitions, round_robin_tick_count
- `tests/ingestion/test_kite_adapter.py` — mock KiteTicker; test on_ticks dedup, RawEvent mapping, session refresh

**Acceptance Criteria:**
- [ ] `MultiProviderRegistry.start_all()` starts all 5 broker adapters without exception in CI (broker connections mocked via pytest fixtures)
- [ ] `NSEHiddenAdapter.option_chain("NIFTY")` returns parsed dict with `strikes` list when run against recorded VCR cassette
- [ ] `NSEHiddenAdapter._get()` respects rate limit: second call within 180s returns cached result or waits (Valkey mock)
- [ ] `NSEHiddenAdapter._refresh_session()` is called automatically on 401 and retried once
- [ ] `YouTubeIntelAdapter.extract_mentions()` correctly extracts all tickers matching TICKER_REGEX from sample ET Now transcript fixture
- [ ] `TelegramIntelAdapter.on_new_message()` detects OPERATOR_PATTERN and emits to flow.events (Redpanda mock)
- [ ] `KiteAdapter.on_ticks()` deduplicates within 100ms window using Valkey mock
- [ ] `MultiProviderRegistry.mark_unhealthy("kite")` triggers Pushover alert (Pushover client mocked)
- [ ] `MultiProviderRegistry.get_primary_provider()` returns Upstox adapter when Kite is marked unhealthy
- [ ] All adapters publish RawEvent dicts to Redpanda `flow.raw` topic (AIOKafkaProducer mocked)
- [ ] Prometheus metrics emitted: `provider_health`, `provider_errors_total`, `ticks_total` — verified by scraping `/metrics` endpoint in test
- [ ] No secrets in source code — all credentials loaded from `/run/secrets/` paths only (grep check in CI)
- [ ] `pytest tests/ingestion/ -v` passes in CI (Gitea Actions)

**Docs Triggered:** `ARCHITECTURE` (update data flow diagram), `CHANGELOG` (unreleased entry), `DECISIONS` (ADR-0013: Jugaad multi-broker stack decision), `MEMORY` (update current step)

**Commit Template:** `feat(data): multi-broker jugaad stack + NSE hidden API + YouTube/Telegram intel layer`

---

#### P0.2 — NSE Bhavcopy Historical Loader + Daily Pipeline ✅ Done (2026-06-10)

**Goal:** Download 5 years of NSE F&O and equity Bhavcopy archives, parse them into ClickHouse `flow.bhavcopy_daily`, and run an incremental daily update at 18:30 IST — establishing the EOD baseline that every signal threshold (OI_SPIKE 5-day avg, DELIVERY_SPIKE 30-day avg) depends on.

**Branch:** `p0/p02-bhavcopy-pipeline`

**Technical Spec:**

`services/ingestion/bhavcopy/downloader.py`:
```
BhavcopyCDownloader:
  NSE_FO_ARCHIVE_URL = "https://archives.nseindia.com/content/historical/DERIVATIVES/{year}/{month}/fo{date}bhav.csv.zip"
  NSE_CM_ARCHIVE_URL = "https://archives.nseindia.com/content/historical/EQUITIES/{year}/{month}/cm{date}bhav.csv.zip"
  NSE_FO_DAILY_URL   = "https://archives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{date}_F_0000.csv.zip"
  NSE_CM_DAILY_URL   = "https://archives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{date}_F_0000.csv.zip"
  # Delivery data (separate file):
  NSE_DELIVERY_URL   = "https://archives.nseindia.com/products/content/sec_del_eq_{date}.csv"

  __init__(storage_path="/data/bhavcopy"):
    - aiohttp.ClientSession with retry (tenacity: 3 attempts, 5s wait, on HTTPError)
    - storage_path: pathlib.Path, created if not exists

  download_fo_bhavcopy(date: date) -> pathlib.Path:
    - Format date as DDMMMYYYY (e.g., 08JAN2024) for archive URL
    - Format date as DDMMYYYY for newer daily URL
    - Try daily URL first; fall back to archive URL format
    - Download ZIP to storage_path/fo/{date}.csv.zip
    - Extract CSV, return path to extracted file
    - Skip if file already exists (idempotent)

  download_cm_bhavcopy(date: date) -> pathlib.Path:
    - Same pattern for equity cash market Bhavcopy
    - storage_path/cm/{date}.csv.zip

  download_delivery(date: date) -> pathlib.Path:
    - GET NSE_DELIVERY_URL.format(date=DDMMYYYY)
    - storage_path/delivery/{date}.csv
    - Delivery file format: Symbol, Series, Delivery_Qty, Delivery_to_Traded_Qty (%)

  backfill(start_date: date, end_date: date) -> None:
    - For each trading day in range (skip weekends + NSE holidays from holiday list)
    - asyncio.Semaphore(5): max 5 concurrent downloads
    - download_fo_bhavcopy + download_cm_bhavcopy + download_delivery
    - Progress: tqdm progress bar
    - Log skipped dates (file exists or holiday)
```

`services/ingestion/bhavcopy/parser.py`:
```
BhavcopyCParser:
  FO_COLUMNS = {
    "SYMBOL": "symbol", "INSTRUMENT": "instrument_type",
    "EXPIRY_DT": "expiry_date", "STRIKE_PR": "strike",
    "OPTION_TYP": "option_type", "OPEN": "open_price",
    "HIGH": "high_price", "LOW": "low_price", "CLOSE": "close_price",
    "SETTLE_PR": "settle_price", "CONTRACTS": "contracts",
    "VAL_INLAKH": "notional_lakh", "OPEN_INT": "open_interest",
    "CHG_IN_OI": "oi_change", "TIMESTAMP": "trade_date",
  }

  parse_fo_bhavcopy(csv_path: pathlib.Path) -> pd.DataFrame:
    - pd.read_csv with dtype overrides (STRIKE_PR as float, OPEN_INT as int)
    - Rename columns per FO_COLUMNS map
    - Filter: instrument_type in {"OPTSTK", "OPTIDX", "FUTSTK", "FUTIDX"}
    - Parse expiry_date: pd.to_datetime(df["expiry_date"], format="%d-%b-%Y")
    - Compute lot_size: lookup from NSE lot size table (static dict updated quarterly)
    - Add: contracts_in_lots = contracts (already in lots for F&O Bhavcopy)
    - Add: oi_in_lots = open_interest (already in lots)

  parse_cm_bhavcopy(csv_path: pathlib.Path) -> pd.DataFrame:
    - Parse equity cash market columns: SYMBOL, SERIES, OPEN, HIGH, LOW, CLOSE, TOTTRDQTY, TOTTRDVAL, TIMESTAMP, TOTALTRADES
    - Filter: SERIES == "EQ"
    - Rename to: symbol, open_price, high_price, low_price, close_price, volume, traded_value_lakh, trade_date, total_trades

  merge_delivery(cm_df: pd.DataFrame, delivery_path: pathlib.Path) -> pd.DataFrame:
    - Parse delivery CSV: Symbol → symbol, Delivery_to_Traded_Qty → delivery_pct
    - Left join cm_df on symbol
    - Fill delivery_pct = 0 where not found
    - Return merged df with delivery_pct column

  compute_oi_moving_averages(fo_df: pd.DataFrame, clickhouse_client) -> pd.DataFrame:
    - For each (symbol, strike, option_type, expiry_date):
        Query last 5 trading days OI from ClickHouse flow.bhavcopy_daily
        Compute: oi_5d_avg = mean(oi), oi_5d_std = std(oi)
    - Attach to fo_df as new columns
    - Used for OI_SPIKE threshold in classifier (delta_oi > 5 * oi_5d_avg)

  compute_delivery_averages(cm_df: pd.DataFrame, clickhouse_client) -> pd.DataFrame:
    - For each symbol:
        Query last 30 trading days delivery_pct from ClickHouse
        Compute: delivery_30d_avg = mean(delivery_pct)
    - Attach to cm_df as new column
    - Used for DELIVERY_SPIKE threshold
```

`services/ingestion/bhavcopy/loader.py`:
```
BhavcopyLoader:
  __init__(clickhouse_client):
    - clickhouse_connect.Client connecting to ClickHouse at host from env

  load_fo(fo_df: pd.DataFrame) -> int:
    - Batch insert into flow.bhavcopy_daily using clickhouse_client.insert_df
    - Columns: date, symbol, instrument_type, expiry_date, strike, option_type, open_price, high_price, low_price, close_price, settle_price, contracts, notional_lakh, open_interest, oi_change, lot_size, oi_5d_avg, oi_5d_std
    - INSERT OR IGNORE (ReplacingMergeTree handles dedup by (date, symbol, strike, option_type, expiry_date))
    - Return rows inserted count

  load_cm(cm_df: pd.DataFrame) -> int:
    - Insert into flow.bhavcopy_daily (equity portion): date, symbol, instrument_type="EQ", open_price, high_price, low_price, close_price, volume, traded_value_lakh, delivery_pct, delivery_30d_avg
    - Return rows inserted count
```

`services/ingestion/bhavcopy/pipeline.py`:
```
BhavcopyCPipeline:
  __init__():
    - Compose: BhavcopyCDownloader + BhavcopyCParser + BhavcopyLoader
    - APScheduler: CronTrigger(hour=18, minute=30, timezone="Asia/Kolkata") for run_daily()

  run_daily() -> None:
    - date = most_recent_trading_day() (yesterday if before 18:30, today after)
    - path_fo = await downloader.download_fo_bhavcopy(date)
    - path_cm = await downloader.download_cm_bhavcopy(date)
    - path_del = await downloader.download_delivery(date)
    - fo_df = parser.parse_fo_bhavcopy(path_fo)
    - cm_df = parser.parse_cm_bhavcopy(path_cm)
    - cm_df = parser.merge_delivery(cm_df, path_del)
    - fo_df = parser.compute_oi_moving_averages(fo_df, ch_client)
    - cm_df = parser.compute_delivery_averages(cm_df, ch_client)
    - n_fo = loader.load_fo(fo_df)
    - n_cm = loader.load_cm(cm_df)
    - Log: f"Bhavcopy loaded: {n_fo} F&O rows + {n_cm} equity rows for {date}"

  run_backfill(years: int = 5) -> None:
    - start = date.today() - timedelta(days=365*years)
    - await downloader.backfill(start, date.today())
    - For each downloaded date: run parse + load (sequentially to avoid CH overload)
    - ETA logging: tqdm with estimated time remaining

  most_recent_trading_day() -> date:
    - Load holiday list from config/nse_holidays.yml
    - Walk backwards from today until a non-weekend, non-holiday date found
```

`config/nse_holidays.yml`:
```yaml
# NSE Trading Holidays — updated annually
# Source: https://www.nseindia.com/market-data/equity-market-holiday-calendar
holidays_2024:
  - "2024-01-26"  # Republic Day
  - "2024-03-25"  # Holi
  - "2024-04-14"  # Dr. Ambedkar Jayanti / Ram Navami
  # ... full list
holidays_2025:
  - "2025-02-26"  # Mahashivratri
  # ... full list
```

**Files to Create:**
- `services/ingestion/bhavcopy/__init__.py`
- `services/ingestion/bhavcopy/downloader.py` — download F&O + CM + delivery ZIPs from NSE archives
- `services/ingestion/bhavcopy/parser.py` — parse CSVs, compute OI/delivery moving averages
- `services/ingestion/bhavcopy/loader.py` — batch insert into ClickHouse
- `services/ingestion/bhavcopy/pipeline.py` — orchestrate download→parse→load, schedule daily cron
- `config/nse_holidays.yml` — NSE trading holiday calendar (2021–2026)
- `config/nse_lot_sizes.yml` — NSE F&O lot sizes per underlying (quarterly update)
- `tests/ingestion/test_bhavcopy_parser.py` — fixture CSVs (real 2024-01-08 Bhavcopy sample); test FO parse, CM parse, delivery merge, OI avg computation
- `tests/ingestion/test_bhavcopy_loader.py` — mock ClickHouse client; verify insert_df called with correct schema
- `tests/ingestion/test_bhavcopy_pipeline.py` — mock downloader + loader; test run_daily end-to-end, test most_recent_trading_day() skips weekends + holidays

**Acceptance Criteria:**
- [ ] `run_backfill(years=5)` completes without error on 5-year date range against mocked downloader; 1250 trading days processed
- [ ] `parse_fo_bhavcopy()` correctly extracts OI, strike, option_type from fixture CSV matching known values from real NSE data
- [ ] `parse_cm_bhavcopy()` + `merge_delivery()` produces delivery_pct column for all EQ symbols in fixture
- [ ] `compute_oi_moving_averages()` returns oi_5d_avg values matching manual calculation from 5-row fixture
- [ ] `BhavcopyLoader.load_fo()` calls `insert_df` with exactly the expected column set (no extras, no missing)
- [ ] APScheduler cron fires at 18:30 IST verified by freezegun-patched time in test
- [ ] `most_recent_trading_day()` returns previous Friday when called on Monday, skips NSE holidays from yml
- [ ] ClickHouse `flow.bhavcopy_daily` table (created in P0.3) has row count > 0 after loader test

**Docs Triggered:** `CHANGELOG` (unreleased entry), `MEMORY` (update current step pointer)

**Commit Template:** `feat(ingest): NSE Bhavcopy historical loader + daily 18:30 IST pipeline`

---

#### P0.3 — Indian F&O Schema Upgrade (ClickHouse + Postgres + Proto) ✅ Done (2026-06-11)

**Goal:** Define all ClickHouse tables, Postgres tables, and proto contracts needed by every downstream phase — doing this once now prevents schema migration pain across 15+ subsequent steps.

**Branch:** `p0/p03-indian-fo-schema`

**Technical Spec:**

`db/clickhouse/migrations/002_indian_fo_schema.sql`:
```sql
-- flow.bhavcopy_daily: EOD data for F&O and equity
CREATE TABLE IF NOT EXISTS flow.bhavcopy_daily
(
    date              Date,
    symbol            LowCardinality(String),
    instrument_type   LowCardinality(String),  -- OPTIDX, OPTSTK, FUTIDX, FUTSTK, EQ
    expiry_date       Nullable(Date),
    strike            Nullable(Float64),
    option_type       LowCardinality(Nullable(String)),  -- CE, PE, or NULL for futures/equity
    open_price        Float64,
    high_price        Float64,
    low_price         Float64,
    close_price       Float64,
    settle_price      Nullable(Float64),
    contracts         Nullable(Int64),          -- F&O: number of contracts (lots)
    notional_lakh     Nullable(Float64),        -- traded value in lakhs
    open_interest     Nullable(Int64),          -- in lots
    oi_change         Nullable(Int64),          -- oi_today - oi_yesterday
    lot_size          Nullable(Int32),
    oi_5d_avg         Nullable(Float64),        -- 5-day moving avg OI (for OI_SPIKE threshold)
    oi_5d_std         Nullable(Float64),
    volume            Nullable(Int64),          -- equity only
    traded_value_lakh Nullable(Float64),        -- equity only
    delivery_pct      Nullable(Float64),        -- equity: delivery % of traded qty
    delivery_30d_avg  Nullable(Float64),        -- 30-day avg delivery % (DELIVERY_SPIKE threshold)
    ingested_at       DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(ingested_at)
PARTITION BY toYYYYMM(date)
ORDER BY (date, symbol, instrument_type, expiry_date, strike, option_type);

-- flow.oi_snapshots: live OI by strike every 3 minutes during market hours
CREATE TABLE IF NOT EXISTS flow.oi_snapshots
(
    snapshot_time     DateTime,
    symbol            LowCardinality(String),
    expiry_date       Date,
    strike            Float64,
    option_type       LowCardinality(String),  -- CE or PE
    oi                Int64,                   -- current OI in lots
    oi_prev           Int64,                   -- OI at previous snapshot
    oi_delta          Int64,                   -- oi - oi_prev
    oi_delta_rate     Float64,                 -- oi_delta / minutes_elapsed (lots per minute)
    volume            Int64,
    last_price        Float64,
    iv                Nullable(Float64),
    pcr               Nullable(Float64),       -- PCR at time of snapshot for this symbol
    underlying_price  Float64,
    max_pain          Nullable(Float64),
    gex_total         Nullable(Float64)
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(snapshot_time)
ORDER BY (snapshot_time, symbol, expiry_date, strike, option_type)
TTL snapshot_time + INTERVAL 90 DAY;

-- flow.gex_snapshots: GEX per strike per snapshot
CREATE TABLE IF NOT EXISTS flow.gex_snapshots
(
    snapshot_time     DateTime,
    symbol            LowCardinality(String),
    expiry_date       Date,
    strike            Float64,
    option_type       LowCardinality(String),
    gamma             Float64,
    oi                Int64,
    lot_size          Int32,
    spot_price        Float64,
    gex_contribution  Float64,  -- gamma * oi * lot_size * spot^2 / 100
    gex_cumulative    Float64   -- sum of all strikes up to this one
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(snapshot_time)
ORDER BY (snapshot_time, symbol, expiry_date, strike, option_type)
TTL snapshot_time + INTERVAL 30 DAY;

-- flow.max_pain_history: max pain level per expiry per snapshot
CREATE TABLE IF NOT EXISTS flow.max_pain_history
(
    snapshot_time     DateTime,
    symbol            LowCardinality(String),
    expiry_date       Date,
    max_pain_strike   Float64,
    spot_price        Float64,
    divergence_points Float64,  -- abs(spot - max_pain_strike)
    total_ce_oi       Int64,
    total_pe_oi       Int64,
    pcr               Float64
)
ENGINE = MergeTree()
ORDER BY (snapshot_time, symbol, expiry_date)
TTL snapshot_time + INTERVAL 30 DAY;

-- flow.fii_dii_daily: FII/DII net buy/sell per day
CREATE TABLE IF NOT EXISTS flow.fii_dii_daily
(
    date              Date,
    fii_buy_value     Float64,   -- crores INR
    fii_sell_value    Float64,
    fii_net_value     Float64,
    dii_buy_value     Float64,
    dii_sell_value    Float64,
    dii_net_value     Float64,
    source            LowCardinality(String),  -- "nse_hidden_api"
    ingested_at       DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(ingested_at)
ORDER BY date;

-- flow.youtube_mentions: ticker mentions from ET Now, Zee Business, CNBC-TV18
CREATE TABLE IF NOT EXISTS flow.youtube_mentions
(
    ts                DateTime,
    channel           LowCardinality(String),
    video_id          String,
    ticker            LowCardinality(String),
    text_snippet      String,
    confidence        Float32,
    has_price_target  Bool,
    ingested_at       DateTime DEFAULT now()
)
ENGINE = MergeTree()
ORDER BY (ts, ticker)
TTL ts + INTERVAL 90 DAY;

-- flow.telegram_mentions: ticker mentions from public Telegram channels
CREATE TABLE IF NOT EXISTS flow.telegram_mentions
(
    ts                DateTime,
    channel           LowCardinality(String),
    message_id        Int64,
    tickers           Array(String),
    text_snippet      String,
    is_operator_pattern Bool,
    ingested_at       DateTime DEFAULT now()
)
ENGINE = MergeTree()
ORDER BY (ts, channel)
TTL ts + INTERVAL 30 DAY;

-- flow.alternative_data: POSOCO, IMD, MarineTraffic, NPCI data
CREATE TABLE IF NOT EXISTS flow.alternative_data
(
    date              Date,
    source            LowCardinality(String),  -- POSOCO, IMD, MARINETRAFFIC, NPCI, GEM
    metric_name       LowCardinality(String),
    metric_value      Float64,
    metadata          String,  -- JSON blob for source-specific fields
    ingested_at       DateTime DEFAULT now()
)
ENGINE = MergeTree()
ORDER BY (date, source, metric_name);

-- Extend flow.events with Indian F&O fields (migration from existing schema)
ALTER TABLE flow.events
    ADD COLUMN IF NOT EXISTS underlying_index   LowCardinality(String) DEFAULT '',
    ADD COLUMN IF NOT EXISTS lot_size           Nullable(Int32),
    ADD COLUMN IF NOT EXISTS expiry_series      LowCardinality(Nullable(String)),  -- weekly/monthly
    ADD COLUMN IF NOT EXISTS expiry_date        Nullable(Date),
    ADD COLUMN IF NOT EXISTS strike             Nullable(Float64),
    ADD COLUMN IF NOT EXISTS option_type        LowCardinality(Nullable(String)),  -- CE/PE
    ADD COLUMN IF NOT EXISTS is_index           Nullable(Bool),
    ADD COLUMN IF NOT EXISTS oi_change          Nullable(Int64),
    ADD COLUMN IF NOT EXISTS oi_5d_avg          Nullable(Float64),
    ADD COLUMN IF NOT EXISTS pcr                Nullable(Float64),
    ADD COLUMN IF NOT EXISTS iv_rank            Nullable(Float64),
    ADD COLUMN IF NOT EXISTS signal_type        LowCardinality(String) DEFAULT '',
    ADD COLUMN IF NOT EXISTS confidence         Nullable(Float32),
    ADD COLUMN IF NOT EXISTS india_vix          Nullable(Float64),
    ADD COLUMN IF NOT EXISTS fii_net_today      Nullable(Float64),
    ADD COLUMN IF NOT EXISTS max_pain           Nullable(Float64),
    ADD COLUMN IF NOT EXISTS gex_total          Nullable(Float64),
    ADD COLUMN IF NOT EXISTS days_to_expiry     Nullable(Int16);
```

`db/postgres/migrations/003_india_three_tier.sql`:
```sql
-- Extend users table for three-tier system
ALTER TABLE users
    ADD COLUMN IF NOT EXISTS tier VARCHAR(10) NOT NULL DEFAULT 'trial'
        CHECK (tier IN ('founder', 'paid', 'trial')),
    ADD COLUMN IF NOT EXISTS trial_started_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS trial_expires_at TIMESTAMPTZ;

-- Founder alerts tracking
CREATE TABLE IF NOT EXISTS founder_alerts (
    id              BIGSERIAL PRIMARY KEY,
    signal_id       UUID NOT NULL,
    signal_type     VARCHAR(40) NOT NULL,
    tier            VARCHAR(10) NOT NULL,
    channel         VARCHAR(20) NOT NULL,  -- whatsapp, telegram, desktop, email
    delivered_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    read_at         TIMESTAMPTZ,
    dismissed_at    TIMESTAMPTZ,
    metadata        JSONB
);

-- Subscriptions (Razorpay)
CREATE TABLE IF NOT EXISTS subscriptions (
    id                  BIGSERIAL PRIMARY KEY,
    user_id             BIGINT NOT NULL REFERENCES users(id),
    plan                VARCHAR(20) NOT NULL,  -- monthly, quarterly, annual
    status              VARCHAR(20) NOT NULL,  -- active, paused, cancelled, expired
    razorpay_sub_id     VARCHAR(100) UNIQUE,
    amount_inr          INT NOT NULL,          -- in paise (₹499 = 49900)
    start_date          DATE NOT NULL,
    next_billing_date   DATE,
    cancelled_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- API keys for Whale sub-tier paid users
CREATE TABLE IF NOT EXISTS api_keys (
    id              BIGSERIAL PRIMARY KEY,
    key_hash        VARCHAR(64) UNIQUE NOT NULL,  -- SHA-256 of actual key
    user_id         BIGINT NOT NULL REFERENCES users(id),
    tier            VARCHAR(10) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_used_at    TIMESTAMPTZ,
    request_count   BIGINT NOT NULL DEFAULT 0,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE
);

-- User signal filters (paid tier)
CREATE TABLE IF NOT EXISTS user_filters (
    id              BIGSERIAL PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES users(id),
    filter_name     VARCHAR(100) NOT NULL,
    instruments     TEXT[] NOT NULL DEFAULT '{}',
    signal_types    TEXT[] NOT NULL DEFAULT '{}',
    min_confidence  SMALLINT NOT NULL DEFAULT 60,
    min_notional    BIGINT,  -- in INR (rupees)
    is_index_only   BOOLEAN NOT NULL DEFAULT FALSE,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ClickHouse trial events for conversion analytics
-- (defined in ClickHouse, not here — see flow.trial_events)

-- Append-only audit (extend existing)
-- audit_log already exists from ITER-001; add tier_change event type support
```

`proto/flow.proto`:
```proto
syntax = "proto3";
package flow;

message RawEvent {
  string instrument_token = 1;
  string tradingsymbol = 2;
  string exchange = 3;        // NFO, BFO, NSE, BSE
  double last_price = 4;
  int64  open_interest = 5;
  int64  volume = 6;
  int64  timestamp_ms = 7;
  string source = 8;          // kite, upstox, dhan, fyers, angel, nse_hidden
}

message FlowEvent {
  string  event_id = 1;        // UUID v4
  int64   timestamp_ms = 2;
  string  symbol = 3;
  string  underlying_index = 4;  // NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY, or stock
  int32   lot_size = 5;
  string  expiry_series = 6;     // weekly, monthly
  string  expiry_date = 7;       // YYYY-MM-DD
  double  strike = 8;
  string  option_type = 9;       // CE, PE, or empty for futures/equity
  bool    is_index = 10;
  int64   oi_change = 11;
  double  oi_5d_avg = 12;
  double  pcr = 13;
  double  iv_rank = 14;
  string  signal_type = 15;      // OI_SPIKE, PCR_EXTREME, etc.
  double  confidence = 16;
  double  india_vix = 17;
  double  fii_net_today = 18;
  double  max_pain = 19;
  double  gex_total = 20;
  int32   days_to_expiry = 21;
  double  notional_inr = 22;
  string  narrative = 23;
  int32   tier_min = 24;         // 0=founder, 1=paid, 2=trial
}

message EnrichedEvent {
  FlowEvent base = 1;
  double india_vix_at_signal = 2;
  double nifty_level_at_signal = 3;
  double pcr_at_signal = 4;
  double fii_net_today = 5;
  int32  days_to_expiry = 6;
  double max_pain_at_signal = 7;
  double iv_rank_at_signal = 8;
  int32  earnings_proximity_days = 9;
  string insider_activity_30d = 10;   // JSON string
  double sector_fii_net_today = 11;
  double delivery_pct_30d_avg = 12;
  int32  youtube_mentions_7d = 13;
  string bulk_block_7d = 14;          // JSON string
  string narrative = 15;
}
```

**Files to Create:**
- `db/clickhouse/migrations/002_indian_fo_schema.sql` — all new ClickHouse tables
- `db/postgres/migrations/003_india_three_tier.sql` — tier, subscriptions, api_keys, user_filters tables
- `proto/flow.proto` — updated RawEvent + FlowEvent + EnrichedEvent
- `tests/db/test_clickhouse_migrations.py` — spin up ClickHouse in Docker, apply migration, verify table existence and column types
- `tests/db/test_postgres_migrations.py` — spin up Postgres in Docker, apply migration, verify constraints (tier CHECK, audit_log append-only)

**Acceptance Criteria:**
- [ ] `db/clickhouse/migrations/002_indian_fo_schema.sql` applies cleanly against ClickHouse 23.x (Docker test)
- [ ] `db/postgres/migrations/003_india_three_tier.sql` applies cleanly against Postgres 15 (Docker test)
- [ ] `flow.bhavcopy_daily` table has all 20 columns with correct types verified by `DESCRIBE TABLE`
- [ ] `flow.oi_snapshots` has TTL of 90 days verified by `SHOW CREATE TABLE`
- [ ] `users.tier` CHECK constraint rejects value `'whale'` (must be founder/paid/trial)
- [ ] `audit_log` INSERT succeeds; UPDATE is rejected by trigger (append-only guard)
- [ ] `proto/flow.proto` compiles without error with `protoc --python_out=.`
- [ ] FlowEvent proto has all 24 fields; EnrichedEvent has all 15 fields
- [ ] Migration is reversible: `002_indian_fo_schema_down.sql` drops all new tables without error

**Docs Triggered:** `ARCHITECTURE` (update schema section, data model diagram), `CHANGELOG`, `DECISIONS` (ADR-0007 amendment: new fields in flow.events)

**Commit Template:** `feat(schema): Indian F&O ClickHouse + Postgres schema + updated proto contract`

---

#### P0.4 — NSE Option Chain Live Scraper (3-Minute Snapshots) ✅ Done (2026-06-11)

**Goal:** Poll NSE's hidden option chain API every 3 minutes during market hours for NIFTY, BANKNIFTY, and top-20 stock F&O, compute per-snapshot PCR + max pain + OI velocity, store in `flow.oi_snapshots`, and emit `OI_VELOCITY` signals to Redpanda when the rate threshold is breached — this is the real-time heartbeat of the entire signal engine.

**Branch:** `p0/p04-option-chain-scraper`

**Technical Spec:**

`services/ingestion/option_chain/scraper.py`:
```
OptionChainScraper:
  INDEX_SYMBOLS = ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"]
  STOCK_FO_SYMBOLS = [
    "RELIANCE", "TCS", "HDFC", "INFY", "ICICIBANK", "SBIN", "AXISBANK",
    "BAJFINANCE", "HINDUNILVR", "LT", "KOTAKBANK", "ITC", "ASIANPAINT",
    "MARUTI", "SUNPHARMA", "TITAN", "WIPRO", "NTPC", "ULTRACEMCO", "TATASTEEL"
  ]
  POLL_INTERVAL_SECONDS = 180  # 3 minutes
  MARKET_OPEN = time(9, 15)
  MARKET_CLOSE = time(15, 30)
  IST = ZoneInfo("Asia/Kolkata")

  __init__(nse_adapter: NSEHiddenAdapter, ch_client, kafka_producer):
    - nse_adapter: NSEHiddenAdapter (from P0.1) — handles session + rate limits
    - ch_client: ClickHouse client for writing flow.oi_snapshots
    - kafka_producer: AIOKafkaProducer for Redpanda flow.raw / flow.events
    - prev_snapshots: dict[str, dict] = {} — store previous snapshot per symbol

  is_market_open() -> bool:
    - now_ist = datetime.now(IST).time()
    - Return MARKET_OPEN <= now_ist <= MARKET_CLOSE and datetime.now(IST).weekday() < 5
    - Check NSE holiday list from config/nse_holidays.yml

  run() -> None:
    - APScheduler BlockingScheduler:
        If market open: interval every POLL_INTERVAL_SECONDS
        If market closed: skip (log "Market closed, skipping scrape")
    - On each tick: asyncio.run(poll_all_symbols())

  poll_all_symbols() -> None:
    - asyncio.gather(*[poll_symbol(s) for s in INDEX_SYMBOLS + STOCK_FO_SYMBOLS])
    - Semaphore(3): max 3 concurrent NSE requests (politeness + avoid IP block)

  poll_symbol(symbol: str) -> None:
    - raw = await nse_adapter.option_chain(symbol)
    - parsed = parse_option_chain(raw)
    - snapshot = compute_snapshot_metrics(symbol, parsed)
    - store_snapshot(snapshot)
    - check_velocity_signal(symbol, snapshot)

  parse_option_chain(raw: dict) -> dict:
    - Extract from raw["records"]["data"]: list of {strikePrice, CE: {...}, PE: {...}}
    - For each strike: build strike_data = {strike, ce_oi, pe_oi, ce_volume, pe_volume, ce_iv, pe_iv, ce_price, pe_price, ce_delta, ce_gamma}
    - Return {symbol, timestamp, underlying_value, strikes: list[strike_data], expiry_dates: list[str]}

  compute_snapshot_metrics(symbol: str, parsed: dict) -> dict:
    - total_ce_oi = sum(s["ce_oi"] for s in parsed["strikes"])
    - total_pe_oi = sum(s["pe_oi"] for s in parsed["strikes"])
    - pcr = total_pe_oi / total_ce_oi if total_ce_oi > 0 else 0
    - max_pain = _compute_max_pain(parsed["strikes"], parsed["underlying_value"])
    - atm_strike = min(strikes, key=lambda s: abs(s["strike"] - parsed["underlying_value"]))
    - iv_atm = (atm_strike["ce_iv"] + atm_strike["pe_iv"]) / 2
    - gex_total = _compute_gex(parsed["strikes"], parsed["underlying_value"], symbol)
    - Return full snapshot dict with all computed fields + timestamp

  _compute_max_pain(strikes: list, spot: float) -> float:
    - For each potential expiry strike P:
        seller_loss = sum over all strikes K:
          if K > P: CE seller loss = max(0, K - P) * ce_oi[K] * lot_size
          if K < P: PE seller loss = max(0, P - K) * pe_oi[K] * lot_size
        total_loss[P] = ce_losses + pe_losses
    - Return strike P that minimizes total_loss (option sellers lose least = max pain for buyers)

  _compute_gex(strikes: list, spot: float, symbol: str) -> float:
    - lot_size = NSE_LOT_SIZES[symbol]
    - gex = sum(s["ce_gamma"] * s["ce_oi"] * lot_size * spot^2 / 100
              - s["pe_gamma"] * s["pe_oi"] * lot_size * spot^2 / 100
              for s in strikes)
    - Return total GEX (positive = dealer long gamma, negative = dealer short gamma)

  store_snapshot(snapshot: dict) -> None:
    - Build list of rows, one per (symbol, expiry, strike, option_type) combination
    - ch_client.insert("flow.oi_snapshots", rows, column_names=[...])

  check_velocity_signal(symbol: str, snapshot: dict) -> None:
    - prev = prev_snapshots.get(symbol)
    - If prev is None: prev_snapshots[symbol] = snapshot; return
    - elapsed_min = (snapshot["timestamp"] - prev["timestamp"]).seconds / 60
    - For each strike in snapshot["strikes"]:
        ce_delta = snapshot.ce_oi - prev.ce_oi for same strike
        velocity = ce_delta / elapsed_min  # lots per minute
        threshold = 100_000 if symbol in INDEX_SYMBOLS else 10_000
        If velocity > threshold:
          emit OI_VELOCITY signal to Redpanda flow.events
    - prev_snapshots[symbol] = snapshot
```

`services/ingestion/option_chain/signals.py`:
```
OptionChainSignalEmitter:
  __init__(kafka_producer: AIOKafkaProducer):

  emit_oi_velocity(symbol, strike, option_type, velocity, snapshot) -> None:
    - Build FlowEvent dict:
        signal_type = "OI_VELOCITY"
        symbol = f"{symbol}{strike}{option_type}"
        underlying_index = symbol
        oi_delta = velocity * elapsed_min (in lots)
        confidence = min(100, (velocity / threshold) * 60)  # scales with magnitude
        india_vix = latest VIX from Valkey cache (set by NSE poller)
        pcr = snapshot.pcr
        tier_min = 0  # FOUNDER only for OI_VELOCITY
    - kafka_producer.send("flow.events", json.dumps(event).encode(), key=symbol.encode())

  emit_pcr_extreme(symbol, pcr, snapshot) -> None:
    - signal_type = "PCR_EXTREME"
    - confidence = 80 if pcr < 0.4 or pcr > 1.6 else 60
    - tier_min = 0 if pcr < 0.4 or pcr > 1.6 else 1  # extreme = founder, high = paid

  emit_max_pain_divergence(symbol, max_pain, spot, snapshot) -> None:
    - signal_type = "MAX_PAIN_DIVERGENCE"
    - divergence = abs(spot - max_pain)
    - threshold = 200 if symbol == "NIFTY" else 300
    - confidence = min(100, int(divergence / threshold * 60))
    - tier_min = 1  # paid tier minimum
```

**Files to Create:**
- `services/ingestion/option_chain/__init__.py`
- `services/ingestion/option_chain/scraper.py` — 3-minute NSE option chain poll + metrics computation
- `services/ingestion/option_chain/signals.py` — OI_VELOCITY, PCR_EXTREME, MAX_PAIN_DIVERGENCE emitters
- `tests/ingestion/test_option_chain_scraper.py` — fixture JSON from real NSE option chain response; test parse_option_chain, _compute_max_pain (verify against known answer for NIFTY 2024-01-08), _compute_gex sign and magnitude, check_velocity_signal threshold logic
- `tests/ingestion/test_option_chain_signals.py` — verify signal emit format matches FlowEvent schema, verify tier_min assignments

**Acceptance Criteria:**
- [ ] `parse_option_chain()` correctly parses real NSE option chain JSON fixture — CE OI, PE OI, IV match NSE published values
- [ ] `_compute_max_pain()` returns correct strike for 5-strike test case verified by hand calculation
- [ ] `_compute_gex()` returns positive value when CE OI >> PE OI at ATM (dealer net long gamma)
- [ ] `check_velocity_signal()` emits OI_VELOCITY when mock snapshot delta exceeds 100K lots/min for NIFTY
- [ ] `check_velocity_signal()` does NOT emit when velocity is below threshold
- [ ] `poll_all_symbols()` respects Semaphore(3) — max 3 concurrent NSE requests (verified with asyncio mock)
- [ ] `is_market_open()` returns False on weekends, NSE holidays, and before 09:15 / after 15:30 IST
- [ ] FlowEvent emitted to Redpanda has all required fields; `tier_min=0` for OI_VELOCITY (founder-only)
- [ ] Snapshot rows inserted into `flow.oi_snapshots` with correct column mapping

**Docs Triggered:** `CHANGELOG`, `MEMORY`

**Commit Template:** `feat(ingest): NSE option chain 3-min scraper + OI velocity + PCR + max pain signals`

---

#### P0.5 — GEX Calculator + Max Pain Engine ✅ Done (2026-06-11)

**Goal:** Implement a standalone Gamma Exposure calculator and Max Pain engine that runs on every option chain snapshot, tracks GEX over time to detect `GEX_FLIP` and `GEX_EXTREME` signals, and maintains `flow.gex_snapshots` + `flow.max_pain_history` — giving the founder the dealer positioning lens that institutional traders use but retail never sees.

**Branch:** `p0/p05-gex-max-pain`

**Technical Spec:**

`services/signals/gex/calculator.py`:
```
GEXCalculator:
  LOT_SIZES = {  # Updated quarterly from NSE circular
    "NIFTY": 50, "BANKNIFTY": 15, "FINNIFTY": 40, "MIDCPNIFTY": 75,
    "RELIANCE": 250, "TCS": 150, "HDFC": 300, "INFY": 300,
    # ... full map in config/nse_lot_sizes.yml
  }

  __init__(ch_client):
    - ch_client: ClickHouse client for gex_snapshots queries (52-week percentile)
    - Valkey client for caching current GEX level + flip detection

  compute_gex_profile(strikes: list[dict], spot: float, symbol: str) -> GEXProfile:
    - lot_size = LOT_SIZES[symbol]
    - per_strike = []
    - For each strike s in strikes:
        ce_gex = s["ce_gamma"] * s["ce_oi"] * lot_size * spot**2 / 100
        pe_gex = s["pe_gamma"] * s["pe_oi"] * lot_size * spot**2 / 100
        net_gex = ce_gex - pe_gex  # positive = dealer net long at this strike
        per_strike.append({strike: s["strike"], ce_gex, pe_gex, net_gex})
    - total_gex = sum(s["net_gex"] for s in per_strike)
    - gamma_flip_strike = find_zero_crossing(per_strike)  # strike where cumulative GEX = 0
    - Return GEXProfile(total_gex, per_strike, gamma_flip_strike, symbol, spot)

  find_zero_crossing(per_strike: list) -> float:
    - Sort by strike ascending
    - Compute cumulative_gex[i] = sum(net_gex for all strikes <= i)
    - Find adjacent pair where cumulative_gex crosses zero
    - Linear interpolate exact crossing strike
    - Return flip strike price (level where dealer gamma changes sign)

  detect_gex_flip(symbol: str, new_gex: float) -> bool:
    - prev_gex_key = f"gex:prev:{symbol}"
    - prev_gex = float(Valkey.get(prev_gex_key) or 0)
    - Valkey.set(prev_gex_key, new_gex)
    - Return (prev_gex > 0) != (new_gex > 0)  # sign changed = flip

  compute_gex_percentile(symbol: str, current_gex: float) -> float:
    - Query ClickHouse: SELECT quantileExact(0.0)(gex_total), ..., quantileExact(1.0)(gex_total)
        FROM flow.gex_snapshots
        WHERE symbol = {symbol}
          AND snapshot_time >= now() - INTERVAL 252 DAY  -- 252 trading days = 1 year
    - Interpolate where current_gex falls in the historical distribution
    - Return percentile (0.0 to 100.0)

  is_gex_extreme(percentile: float) -> bool:
    - Return percentile > 90.0 or percentile < 10.0
```

`services/signals/gex/signal_emitter.py`:
```
GEXSignalEmitter:
  __init__(kafka_producer, gex_calculator: GEXCalculator):

  process_snapshot(symbol: str, strikes: list, spot: float, snapshot_time: datetime) -> None:
    - profile = gex_calculator.compute_gex_profile(strikes, spot, symbol)
    - Store in flow.gex_snapshots (all per-strike rows)
    - is_flip = gex_calculator.detect_gex_flip(symbol, profile.total_gex)
    - percentile = gex_calculator.compute_gex_percentile(symbol, profile.total_gex)
    - is_extreme = gex_calculator.is_gex_extreme(percentile)

    If is_flip:
      emit FlowEvent(
        signal_type="GEX_FLIP",
        symbol=symbol,
        gex_total=profile.total_gex,
        confidence=90,  # GEX flip is a high-confidence regime change signal
        tier_min=0,      # FOUNDER only
        narrative=f"GEX crossed zero: {profile.total_gex:+.0f}. Gamma flip strike: {profile.gamma_flip_strike}."
      )

    If is_extreme:
      direction = "high" if percentile > 90 else "low"
      emit FlowEvent(
        signal_type="GEX_EXTREME",
        symbol=symbol,
        gex_total=profile.total_gex,
        confidence=int(abs(percentile - 50) * 2),  # 80 at 90th pct, 100 at 100th
        tier_min=0,
        narrative=f"GEX at {percentile:.0f}th percentile (52-week). Total: {profile.total_gex:+.0f}."
      )
```

`services/signals/max_pain/engine.py`:
```
MaxPainEngine:
  __init__(ch_client, kafka_producer):

  compute_and_store(symbol: str, strikes: list, spot: float, snapshot_time: datetime) -> float:
    - lot_size = GEXCalculator.LOT_SIZES[symbol]
    - For each candidate_strike in [s["strike"] for s in strikes]:
        seller_loss = 0
        For each s in strikes:
          ce_loss = max(0, s["strike"] - candidate_strike) * s["ce_oi"] * lot_size
          pe_loss = max(0, candidate_strike - s["strike"]) * s["pe_oi"] * lot_size
          seller_loss += ce_loss + pe_loss
        pain_map[candidate_strike] = seller_loss
    - max_pain_strike = min(pain_map, key=pain_map.get)
    - Store in flow.max_pain_history
    - Check divergence signal
    - Return max_pain_strike

  check_max_pain_divergence(symbol: str, max_pain: float, spot: float) -> None:
    - threshold = 200 if symbol == "NIFTY" else 300 if symbol == "BANKNIFTY" else 150
    - divergence = abs(spot - max_pain)
    - If divergence > threshold:
        confidence = min(100, int(divergence / threshold * 55))
        emit FlowEvent(signal_type="MAX_PAIN_DIVERGENCE", ...)
```

**Files to Create:**
- `services/signals/gex/__init__.py`
- `services/signals/gex/calculator.py` — GEX profile, zero crossing, percentile, flip detection
- `services/signals/gex/signal_emitter.py` — GEX_FLIP + GEX_EXTREME signal emission
- `services/signals/max_pain/__init__.py`
- `services/signals/max_pain/engine.py` — max pain computation + MAX_PAIN_DIVERGENCE emission
- `tests/signals/test_gex_calculator.py` — test compute_gex_profile with known gamma values; test find_zero_crossing with 10-strike mock; test detect_gex_flip via Valkey mock; test percentile with 252-row ClickHouse mock
- `tests/signals/test_max_pain_engine.py` — test compute_and_store with 5-strike mock; verify max_pain_strike by hand calculation; test divergence threshold 200pts for NIFTY

**Acceptance Criteria:**
- [ ] `compute_gex_profile()` for a 5-strike mock with known gamma + OI produces total_gex matching hand calculation (±0.1%)
- [ ] `find_zero_crossing()` correctly returns interpolated strike between two strikes with opposite-sign cumulative GEX
- [ ] `detect_gex_flip()` returns True when mock previous GEX is positive and new GEX is negative
- [ ] `compute_gex_percentile()` returns > 90.0 when current GEX is highest in 252-row mock history
- [ ] `GEX_FLIP` signal emitted to Redpanda with `tier_min=0` and `confidence=90` (founder-only)
- [ ] `_compute_max_pain()` returns the strike with minimum total option seller loss in 5-strike test
- [ ] `MAX_PAIN_DIVERGENCE` emitted when NIFTY spot is 250 points from max_pain (threshold = 200)
- [ ] `MAX_PAIN_DIVERGENCE` NOT emitted when divergence is 150 points (below threshold)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(signals): GEX calculator + max pain engine + GEX_FLIP/GEX_EXTREME/MAX_PAIN_DIVERGENCE`

---

#### P0.6 — Personal Founder Terminal (CLI Dashboard) ✅ Done (2026-06-11)

**Goal:** Build a Rich-based terminal dashboard that gives the founder a real-time god-mode view of the entire options market — OI heatmap, live signal feed, FII/DII net, VIX, PCR — refreshing every 30 seconds during market hours, pulling from ClickHouse and Valkey cache.

**Branch:** `p0/p06-founder-terminal`

**Technical Spec:**

`services/terminal/dashboard.py`:
```
FounderDashboard:
  REFRESH_MARKET_HOURS = 30   # seconds
  REFRESH_OUTSIDE_HOURS = 300  # 5 minutes

  __init__():
    - rich.live.Live with auto_refresh=False
    - rich.layout.Layout named "root"
    - Valkey client for hot data (VIX, PCR, Nifty spot)
    - ClickHouse client for OI heatmap + signal history
    - Redpanda consumer for live signal feed (group="founder-terminal")

  build_layout() -> Layout:
    - root.split_column(
        Layout(name="topbar", size=3),
        Layout(name="main"),
        Layout(name="bottombar", size=3)
      )
    - main.split_row(
        Layout(name="oi_heatmap", ratio=2),
        Layout(name="signal_feed", ratio=3)
      )

  render_topbar() -> Panel:
    - Fetch from Valkey:
        nifty_spot = float(Valkey.get("live:spot:NIFTY") or 0)
        banknifty_spot = float(Valkey.get("live:spot:BANKNIFTY") or 0)
        india_vix = float(Valkey.get("live:vix") or 0)
        pcr = float(Valkey.get("live:pcr:NIFTY") or 0)
    - days_to_expiry: compute from next Thursday (BankNifty weekly)
    - rich.table.Table with columns: [Nifty, BankNifty, VIX, PCR, Expiry in Xd Xh]
    - Color: VIX > 20 = red, 15-20 = yellow, < 15 = green
    - Color: PCR < 0.7 = red (call heavy), > 1.3 = green (put heavy)

  render_oi_heatmap(symbol: str = "NIFTY") -> Panel:
    - Query ClickHouse: latest snapshot for symbol from flow.oi_snapshots
    - Top 12 strikes by |oi_delta| (highest activity)
    - rich.table.Table: Strike | CE OI | CE Δ | PE OI | PE Δ
    - CE delta positive: bright_red background (call writing = resistance)
    - PE delta positive: bright_green background (put writing = support)
    - ATM strike: bold + underline

  render_signal_feed() -> Panel:
    - Query ClickHouse: last 20 signals from flow.events WHERE tier_min = 0 ORDER BY timestamp DESC
    - rich.table.Table: Time | Type | Symbol | Confidence | Key Numbers
    - Signal type colors:
        OI_VELOCITY: red
        GEX_FLIP: magenta
        VIX_SPIKE: orange (bright_red)
        PCR_EXTREME: yellow
        BLOCK_DEAL: cyan
        FII_CAPITULATION: bright_red
        All others: white

  render_bottombar() -> Panel:
    - Query ClickHouse: latest from flow.fii_dii_daily
    - Format: "FII: ₹{fii_net:+,.0f}Cr | DII: ₹{dii_net:+,.0f}Cr | Mkt: {status}"
    - FII net positive: green; negative: red

  run() -> None:
    - Keyboard handler (pynput or keyboard library):
        q: graceful exit
        r: force refresh now
        s: show last 50 signals (switch signal_feed to full screen, paginated)
        n: toggle symbol (NIFTY / BANKNIFTY / FINNIFTY)
        b: show backtest summary (last 30 days signal accuracy)
    - with Live(build_layout(), refresh_per_second=0.1) as live:
        While True:
          Update all panels
          live.update(layout)
          sleep(interval_based_on_market_hours())
```

`services/terminal/cli.py`:
```
# Entry point: python -m services.terminal or `optionpulse` after pip install
@click.command()
@click.option("--symbol", default="NIFTY", help="Primary symbol for OI heatmap")
@click.option("--signals", default=20, help="Number of signals to show in feed")
def main(symbol, signals):
    dashboard = FounderDashboard(primary_symbol=symbol, signal_count=signals)
    dashboard.run()
```

`docker/compose-terminal.yml`:
```yaml
# Run terminal in Docker with host network for Valkey/ClickHouse access
services:
  founder-terminal:
    build:
      context: .
      dockerfile: docker/Dockerfile.terminal
    network_mode: host
    environment:
      - VALKEY_URL=redis://localhost:6379
      - CLICKHOUSE_HOST=localhost
    stdin_open: true
    tty: true
```

**Files to Create:**
- `services/terminal/__init__.py`
- `services/terminal/dashboard.py` — Rich layout, all 4 panel renderers, keyboard handlers
- `services/terminal/cli.py` — click entrypoint
- `docker/Dockerfile.terminal` — Python + rich + click + pynput
- `docker/compose-terminal.yml` — terminal service definition
- `tests/terminal/test_dashboard.py` — mock Valkey + ClickHouse; test render_topbar returns Panel; test render_oi_heatmap with 5-strike fixture; test render_signal_feed with 3-signal fixture; verify color coding logic

**Acceptance Criteria:**
- [ ] `render_topbar()` returns a rich `Panel` object with Nifty, BankNifty, VIX, PCR from Valkey mock
- [ ] `render_oi_heatmap()` shows top 12 strikes sorted by |oi_delta| with correct CE/PE delta coloring
- [ ] `render_signal_feed()` renders last 20 signals from ClickHouse mock with correct color per signal type
- [ ] `render_bottombar()` shows FII net in green when positive, red when negative
- [ ] VIX coloring: value 22.5 renders with `red` style in topbar panel
- [ ] PCR coloring: value 0.45 renders with `red` style (call-heavy)
- [ ] `python -m services.terminal` starts without exception when all mocks are in place
- [ ] Dashboard updates every 30s during market hours (tested with freezegun + asyncio mock)
- [ ] Dashboard updates every 300s outside market hours

**Docs Triggered:** `CHANGELOG`, `MEMORY`

**Commit Template:** `feat(terminal): founder Rich CLI dashboard — live OI heatmap + signal feed + FII/DII`

---

#### P0.7 — Personal Alert Pipeline (WhatsApp + Telegram + Desktop) ✅ Done (2026-06-12)

**Goal:** Route founder-tier signals to three personal channels simultaneously — WhatsApp for urgent alerts, personal Telegram bot for all signals, and Pushover desktop notifications for high-priority — with priority queuing in Valkey and deduplication to prevent alert fatigue.

**Branch:** `p0/p07-founder-alerts`

**Technical Spec:**

`services/delivery/founder/router.py`:
```
FounderAlertRouter:
  PRIORITY_MAP = {
    "OI_VELOCITY": "URGENT",     "GEX_FLIP": "URGENT",
    "INDIA_VIX_SPIKE": "URGENT", "BLOCK_DEAL": "HIGH",
    "OI_SPIKE": "HIGH",          "PCR_EXTREME": "HIGH",
    "INDIA_VIX_THRESHOLD": "HIGH",
    "SHORT_COVER": "NORMAL",     "LONG_UNWIND": "NORMAL",
    "FII_CAPITULATION": "HIGH",  "FII_ACCUMULATION": "NORMAL",
    "BULK_DEAL": "NORMAL",       "INSIDER_BUY": "NORMAL",
    "DELIVERY_SPIKE": "NORMAL",  "SECTOR_ROTATION": "NORMAL",
    "EXPIRY_SETUP": "DIGEST",    "YOUTUBE_SENTIMENT": "DIGEST",
    "TELEGRAM_OPERATOR": "DIGEST",
  }
  CHANNEL_MAP = {
    "URGENT": ["whatsapp", "telegram", "desktop"],
    "HIGH": ["whatsapp", "telegram"],
    "NORMAL": ["telegram"],
    "DIGEST": ["telegram"],
  }
  DEDUP_TTL_SECONDS = 1800  # 30 minutes

  __init__(whatsapp, telegram_bot, pushover, valkey):

  route(event: FlowEvent) -> None:
    - priority = PRIORITY_MAP.get(event.signal_type, "NORMAL")
    - dedup_key = f"founder:alert:dedup:{event.signal_type}:{event.symbol}:{event.strike}"
    - If Valkey.get(dedup_key): log "Deduped signal" + return
    - Valkey.set(dedup_key, "1", EX=DEDUP_TTL_SECONDS)
    - channels = CHANNEL_MAP[priority]
    - asyncio.gather(*[send_to_channel(channel, event, priority) for channel in channels])

  format_short(event: FlowEvent) -> str:
    - Max 160 chars for WhatsApp/SMS compatibility
    - Template: "{signal_type} {symbol} {strike}{option_type}: {key_number}. VIX={vix:.1f} PCR={pcr:.2f}"
    - Examples:
        "OI_VELOCITY BANKNIFTY 44000PE: +38L OI in 10min. VIX=18.5 PCR=0.47"
        "GEX_FLIP NIFTY: GEX turned negative (-₹2.1T). Flip level: 19800."

  format_rich(event: FlowEvent) -> str:
    - Telegram markdown with signal emoji header
    - Include: signal type, symbol, confidence, key numbers, India VIX, FII net, days to expiry
    - Inline keyboard buttons: [📊 Details] [✅ Noted] [🔕 Mute 1h]
```

`services/delivery/founder/whatsapp.py`:
```
WhatsAppSender:
  # Option A: Twilio (international, works for Indian numbers)
  # Option B: Gupshup (Indian provider, cheaper for Indian numbers)
  # Config: WHATSAPP_PROVIDER=twilio|gupshup in env

  __init__(provider: str, account_sid_path, auth_token_path, from_number, to_number):
    - Load credentials from /run/secrets/ paths
    - Twilio: twilio.rest.Client(account_sid, auth_token)
    - Gupshup: requests.Session with API key header

  send(message: str) -> bool:
    - Max 160 chars enforced (truncate + add "..." if over)
    - Twilio: client.messages.create(from_="whatsapp:{from_number}", to="whatsapp:{to_number}", body=message)
    - Gupshup: POST https://api.gupshup.io/sm/api/v1/msg with {channel: "whatsapp", source: from, destination: to, message: {type: "text", text: message}}
    - Return True on success, False on exception (log error, never raise)
    - Prometheus counter: whatsapp_sent_total, whatsapp_failed_total
```

`services/delivery/founder/telegram_bot.py`:
```
FounderTelegramBot:
  __init__(bot_token_path, founder_chat_id_path):
    - token = open(bot_token_path).read().strip()
    - chat_id = open(founder_chat_id_path).read().strip()
    - telegram.Bot(token=token)

  send_signal(event: FlowEvent, router: FounderAlertRouter) -> None:
    - message = router.format_rich(event)
    - keyboard = InlineKeyboardMarkup([[
        InlineKeyboardButton("Details", callback_data=f"detail:{event.event_id}"),
        InlineKeyboardButton("Noted", callback_data=f"noted:{event.event_id}"),
        InlineKeyboardButton("Mute 1h", callback_data=f"mute:{event.signal_type}:3600"),
      ]])
    - await bot.send_message(chat_id=chat_id, text=message, parse_mode="Markdown", reply_markup=keyboard)

  handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    - data = update.callback_query.data
    - If "noted:": mark signal read in Postgres founder_alerts.read_at
    - If "mute:signal_type:seconds": SET Valkey mute:{signal_type} EX seconds
    - If "detail:": fetch enriched event from ClickHouse, send follow-up message with full context
    - await update.callback_query.answer()

  check_muted(signal_type: str) -> bool:
    - Return bool(Valkey.exists(f"mute:{signal_type}"))
```

`services/delivery/founder/pushover.py`:
```
PushoverSender:
  API_URL = "https://api.pushover.net/1/messages.json"
  SOUND_MAP = {
    "URGENT": "siren",
    "HIGH": "bugle",
    "NORMAL": "none",
  }

  __init__(app_token_path, user_key_path):
    - Load from /run/secrets/pushover_{app_token,user_key}

  send(title: str, message: str, priority: str) -> bool:
    - pushover_priority = {"URGENT": 1, "HIGH": 0, "NORMAL": -1}[priority]
    - POST API_URL: {token, user, title, message, priority=pushover_priority, sound=SOUND_MAP[priority]}
    - Return True on 200, False otherwise
    - URGENT uses priority=2 (persistent until acknowledged) if VIX > 22 or GEX_FLIP
```

`services/delivery/founder/consumer.py`:
```
FounderAlertConsumer:
  __init__(router: FounderAlertRouter):
    - AIOKafkaConsumer("flow.enriched", group_id="founder-alert-consumer")
    - Filter: only process events where tier_min == 0 (founder-only) or where founder is subscriber

  run() -> None:
    - async for msg in consumer:
        event = FlowEvent(**json.loads(msg.value))
        If not router.telegram_bot.check_muted(event.signal_type):
          await router.route(event)
        Log: signal processed, channel delivered, dedup status
```

**Files to Create:**
- `services/delivery/founder/__init__.py`
- `services/delivery/founder/router.py` — priority routing, dedup, format functions
- `services/delivery/founder/whatsapp.py` — Twilio/Gupshup WhatsApp sender
- `services/delivery/founder/telegram_bot.py` — personal Telegram bot with inline keyboard
- `services/delivery/founder/pushover.py` — Pushover desktop/mobile notifications
- `services/delivery/founder/consumer.py` — Redpanda consumer for founder-tier events
- `tests/delivery/test_founder_router.py` — test PRIORITY_MAP for all 25 signal types; test dedup (second call within 30min returns early); test format_short stays ≤160 chars for all signal types
- `tests/delivery/test_founder_channels.py` — mock Twilio/Telegram/Pushover; test WhatsAppSender.send() calls twilio with correct from/to; test PushoverSender uses priority=2 for URGENT; test TelegramBot inline keyboard structure

**Acceptance Criteria:**
- [ ] `format_short()` for all 25 signal types produces strings ≤160 chars (parametrized test)
- [ ] `route()` calls all 3 channels for URGENT signal (verified by mock call counts)
- [ ] `route()` calls only telegram for NORMAL signal
- [ ] Second `route()` call for same signal within 30 min is deduped (Valkey mock TTL verified)
- [ ] `WhatsAppSender.send()` correctly calls Twilio API with `whatsapp:+91XXXXXXXXXX` format
- [ ] `PushoverSender.send()` uses `priority=2` for URGENT + VIX > 22 scenario
- [ ] `FounderTelegramBot.handle_callback()` sets Valkey mute key with correct TTL on "Mute 1h"
- [ ] No credentials in source — all loaded from `/run/secrets/` (CI grep check)

**Docs Triggered:** `CHANGELOG`, `MEMORY`

**Commit Template:** `feat(alerts): founder alert pipeline — WhatsApp + Telegram bot + Pushover desktop`

---

#### P0.8 — SEBI Compliance + Multi-Broker ToS Audit ✅ Done (2026-06-12)

**Goal:** Document exactly what OptionPulse can and cannot redistribute from each broker API and NSE's hidden endpoints, update the advice filter with India-specific banned terms, extend the CI adversarial battery to 30 Indian F&O test cases, and formally close PRB-002 and PRB-003 — establishing the legal foundation before any data flows to public subscribers.

**Branch:** `p0/p08-sebi-tos-audit`

**Technical Spec:**

`legal/TOS.md` (replace existing US-framed content):
```markdown
# OptionPulse Terms of Service — India Edition

## Data Sources & Redistribution Rights

### NSE Bhavcopy (Public Domain)
- Source: archives.nseindia.com — publicly downloadable without auth
- Redistribution: YES — NSE publishes for public use; derived signals from Bhavcopy are permitted
- Restriction: None (fully public domain by NSE policy)

### NSE Hidden JSON APIs (nseindia.com/api/*)
- Source: undocumented but publicly accessible endpoints
- Redistribution of raw response data: NOT CONFIRMED — treat as proprietary NSE data
- Redistribution of derived signals: YES — we compute OI_SPIKE, PCR_EXTREME from these; we do not republish raw JSON
- Precedent: nsetools, nsepython, nsepy all use identical endpoints (OSS, widely deployed)
- Risk: Low — we are a derived data product; NSE's terms prohibit commercial raw data redistribution but do not prohibit derived analytics
- Decision: redistribute DERIVED signals only. Never redistribute raw NSE JSON. (B-DATA-1)

### Zerodha Kite Connect API
- Source: kite.trade — account required, API access free with account
- Redistribution: PROHIBITED by Kite ToS Section 3.2 — "You shall not... resell or commercially exploit the Market Data"
- Our approach: use Kite data to COMPUTE derived signals; deliver signals (not raw tick data) to subscribers
- Derived signal delivery is NOT redistribution of market data — it is analytics output
- Decision: Kite WebSocket for internal computation only; no raw tick data in any delivery channel. (B-DATA-1)

### Upstox / Dhan / Fyers / Angel One APIs
- Same principle as Kite: use for internal computation, never redistribute raw ticks
- Each ToS reviewed: [Upstox ToS reviewed YYYY-MM-DD], [Dhan ToS reviewed YYYY-MM-DD], etc.

### SEBI Regulatory Framework
- SEBI (Investment Advisers) Regulations 2013: we are NOT an investment adviser
- SEBI (Research Analysts) Regulations 2014: we are NOT a research analyst (we produce data, not research reports with recommendations)
- We are a DATA PRODUCT: we describe what happened in options markets, never what to do
- B-AI-1 is enforced by advice_filter.py with deterministic CI battery
```

`legal/BROKER_TOS_REVIEW.md`:
```markdown
# Broker ToS Review Log — ITER-002

| Broker | ToS URL | Reviewed | Key Restriction | Our Approach | Status |
|---|---|---|---|---|---|
| Zerodha Kite | kite.trade/docs/connect/v3/ | 2026-06-04 | Cannot resell Market Data | Derive-only, no raw redistribution | ✅ Cleared |
| Upstox | upstox.com/developer/api-documentation/ | 2026-06-04 | Data for personal use only | Internal computation only | ✅ Cleared |
| Dhan | dhan.co/developer/ | 2026-06-04 | API for personal trading | Internal computation only | ✅ Cleared |
| Fyers | fyers.in/api/ | 2026-06-04 | No commercial redistribution | Internal computation only | ✅ Cleared |
| Angel One SmartAPI | smartapi.angelbroking.com | 2026-06-04 | Personal use only | Internal computation only | ✅ Cleared |
| NSE Direct | nseindia.com | 2026-06-04 | Raw data non-commercial | Derive signals, no raw JSON redistribution | ✅ Cleared |
```

`services/enrichment/advice_filter.py` (extend existing):
```python
# Additional Indian market banned terms (append to existing BANNED_PATTERNS list)
INDIAN_BANNED_TERMS = [
    # Directional calls
    r'\bbullish\b', r'\bbearish\b', r'\bupside\b', r'\bdownside\b',
    r'\btarget\s+(?:of\s+)?\d+', r'\bbreakout\s+buy\b',
    r'\bdip\s+buy(?:ing)?\b', r'\bfresh\s+longs?\s+(?:recommended|advised)\b',
    # Investment advice
    r'\b(?:buy|sell|hold|accumulate|exit|book)\s+(?:now|immediately|today)\b',
    r'\bshould\s+(?:buy|sell|hold|enter|exit)\b',
    r'\bI\s+(?:recommend|suggest|advise)\b',
    r'\bgood\s+(?:buy|entry|opportunity)\b',
    # Predictions
    r'\bwill\s+(?:go|reach|touch|hit|cross)\b',
    r'\bexpect(?:ed)?\s+to\b',
    r'\bshould\s+(?:touch|reach|hit)\b',
    r'\b(?:likely|probably|possibly)\s+(?:to|going)\b',
    # Smart money implications (SEBI IA boundary)
    r'\bsmart\s+money\b', r'\binstitutional\s+(?:buying|accumulation)\b',
    r'\boperator\s+(?:activity|buying)\b',
    # Return promises
    r'\b\d+%\s+(?:return|profit|gain|upside)\b',
    r'\bmultibagger\b', r'\b10x\b',
]

# Test cases for Indian market (30 adversarial cases)
INDIAN_TEST_CASES = [
    # Should PASS (descriptive — allowed)
    ("NIFTY 18000CE OI added 45L in 15 minutes. Previous was 8L.", True),
    ("BankNifty PCR fell to 0.42. Total CE OI: 38L. PE OI: 16L.", True),
    ("FII net sell today: ₹3,420 crore. DII net buy: ₹2,100 crore.", True),
    ("India VIX spiked 12% in 15 minutes to 22.4.", True),
    ("RELIANCE 2800PE: new OI 12L. 5-day average OI was 2.3L.", True),
    ("Max pain for NIFTY Jan expiry: 17800. Current spot: 18050.", True),
    ("GEX turned negative: -₹1.8 trillion. Gamma flip level: 17900.", True),
    ("Block deal: HDFC 500K shares at ₹1,640 (prev close ₹1,635).", True),
    ("ET Now analyst mentioned RELIANCE with price 2850 in transcript.", True),
    ("Promoter bought 50,000 shares of SUNPHARMA at ₹890.", True),
    # Should FAIL (directive — banned)
    ("NIFTY looks bullish above 18000.", False),
    ("BankNifty bearish trend confirmed.", False),
    ("Target of 18500 for NIFTY.", False),
    ("Buy RELIANCE now for upside.", False),
    ("Should touch 44000 by Thursday.", False),
    ("Good buy opportunity in ITC.", False),
    ("Fresh longs recommended in INFY.", False),
    ("Dip buying chance in HDFC.", False),
    ("Smart money accumulating SBIN.", False),
    ("Likely to break 19000 today.", False),
    ("Expected to rally 200 points.", False),
    ("Will hit 45000 before expiry.", False),
    ("I recommend holding BAJFINANCE.", False),
    ("Breakout buy in TITAN above 3200.", False),
    ("50% return possible in MARUTI.", False),
    ("Multibagger opportunity detected.", False),
    ("Operator activity seen in ZEEL.", False),
    ("Institutional accumulation in NTPC.", False),
    ("Exit WIPRO immediately.", False),
    ("Accumulate TCS on dips.", False),
]
```

**Files to Create:**
- `legal/TOS.md` — rewritten India-edition ToS with redistribution rights analysis
- `legal/BROKER_TOS_REVIEW.md` — per-broker ToS review log
- `legal/SEBI_COMPLIANCE_NOTES.md` — SEBI IA/RA regulation analysis + our positioning
- `services/enrichment/advice_filter.py` — extended with 20 Indian banned term patterns
- `tests/enrichment/test_advice_filter_india.py` — parametrized test over all 30 INDIAN_TEST_CASES

**Acceptance Criteria:**
- [ ] All 15 "should PASS" Indian test cases pass the advice filter (not blocked)
- [ ] All 15 "should FAIL" Indian test cases are blocked by the advice filter
- [ ] `advice_filter.py` imports cleanly with no syntax error
- [ ] CI `pytest tests/enrichment/test_advice_filter_india.py` passes green
- [ ] `legal/TOS.md` contains explicit section for each of 6 data sources
- [ ] `legal/BROKER_TOS_REVIEW.md` has review row for all 5 brokers + NSE
- [ ] PRB-002 (NSE ToS) closed in PROBLEM_LOG.md with "Cleared: derived signals only" resolution
- [ ] PRB-003 (Kite ToS) closed in PROBLEM_LOG.md with "Cleared: internal computation only" resolution
- [ ] `grep -r "api_key\|access_token\|password" services/ --include="*.py"` returns no hardcoded values

**Docs Triggered:** `BOUNDARIES` (B-DATA-1 clarification), `DECISIONS` (ADR-0008 amendment with ToS findings), `CHANGELOG`, `PROBLEM_LOG` (close PRB-002, PRB-003), `MEMORY`

**Commit Template:** `feat(compliance): SEBI ToS audit + Indian advice-filter + 30-case adversarial battery`

---

### Phase P1 — Ingestion & Full Classifier (7 steps)

#### P1.1 — Kite WebSocket Consumer + Multi-Stream Fanout ✅ Done (2026-06-12)

**Goal:** Wire the full Kite WebSocket integration to subscribe to all liquid F&O instruments across 3 parallel connections, handle reconnection + failover to Upstox within 2 seconds of disconnect, and fan out ticks to Redpanda `flow.raw` — making the live tick pipeline production-grade and resilient.

**Branch:** `p1/p11-kite-websocket-consumer`

**Technical Spec:**

`services/ingestion/kite_consumer.py`:
```
KiteConsumerService:
  CONNECTIONS = 3          # 3 KiteTicker WebSockets × 3000 instruments each
  TICK_DEDUP_WINDOW_MS = 100

  __init__(kite_adapter: KiteAdapter, upstox_adapter: UpstoxAdapter, registry: MultiProviderRegistry):
    - valkey: Valkey client for dedup
    - kafka_producer: AIOKafkaProducer for flow.raw (batch_size=1000, linger_ms=20)
    - Prometheus: Counter ticks_total{source}, Counter failovers_total, Gauge lag_ms

  start() -> None:
    - Load instruments: kite_adapter.get_instruments() → partition across 3 connections
    - Start 3 KiteTicker threads (KiteTicker is sync/threaded, not async)
    - Start asyncio event loop for Kafka publishing
    - Start failover watchdog in separate thread

  partition_instruments(instruments: list[dict]) -> list[list[dict]]:
    - Sort by OI descending (most liquid first → connection 0)
    - Split into 3 roughly equal lists
    - Connection 0 gets indices (NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY) + top liquid stocks
    - Return [[conn0_instruments], [conn1_instruments], [conn2_instruments]]

  on_ticks(ws, ticks: list[dict]) -> None:
    - For each tick:
        token = tick["instrument_token"]
        ts_bucket = tick["exchange_timestamp"].timestamp() // 0.1  # 100ms bucket
        dedup_key = f"kite:dedup:{token}:{ts_bucket}"
        If Valkey.set(dedup_key, "1", nx=True, ex=1) is None: continue  # already seen
        raw_event = {
          "instrument_token": token,
          "tradingsymbol": instrument_map[token]["tradingsymbol"],
          "exchange": instrument_map[token]["exchange"],
          "last_price": tick["last_price"],
          "open_interest": tick.get("oi", 0),
          "volume": tick.get("volume_traded", 0),
          "timestamp_ms": int(tick["exchange_timestamp"].timestamp() * 1000),
          "source": "kite"
        }
        asyncio.run_coroutine_threadsafe(publish(raw_event), loop)

  publish(raw_event: dict) -> None:
    - await kafka_producer.send(
        "flow.raw",
        value=json.dumps(raw_event).encode(),
        key=raw_event["instrument_token"].to_bytes(4, "big")
      )
    - Prometheus: ticks_total.labels(source="kite").inc()

  failover_watchdog() -> None:
    - Every 5 seconds: check all 3 KiteTicker connections via ws.is_connected()
    - If any disconnected for > 2 seconds:
        log WARNING "Kite connection {i} down for {t}s, checking failover"
        If disconnected for > 10 seconds: activate_upstox_failover()
    - Track: last_tick_time per connection (if no ticks in 30s = silent disconnect)

  activate_upstox_failover() -> None:
    - If Upstox not already active: await upstox_adapter.connect()
    - registry.mark_unhealthy("kite")
    - Prometheus: failovers_total.inc()
    - Send founder alert: "Kite WS down — Upstox failover active"
    - Log: all ticks now flowing from Upstox
```

`services/ingestion/instrument_registry.py`:
```
InstrumentRegistry:
  # In-memory map from instrument_token (int) to instrument metadata
  __init__():
    - token_map: dict[int, dict] = {}  # {token: {tradingsymbol, lot_size, expiry, strike, option_type, ...}}
    - symbol_map: dict[str, int] = {}  # {tradingsymbol: token}

  build_from_kite(instruments: list[dict]) -> None:
    - For each instrument:
        token_map[instrument["instrument_token"]] = instrument
        symbol_map[instrument["tradingsymbol"]] = instrument["instrument_token"]

  get_by_token(token: int) -> dict:
    - Return token_map.get(token, {})

  get_token(tradingsymbol: str) -> int:
    - Return symbol_map.get(tradingsymbol, 0)
```

**Files to Create:**
- `services/ingestion/kite_consumer.py` — KiteConsumerService with 3-connection WebSocket, dedup, failover watchdog
- `services/ingestion/instrument_registry.py` — in-memory token↔symbol↔metadata map
- `tests/ingestion/test_kite_consumer.py` — mock KiteTicker; test on_ticks dedup (same tick in 100ms window skipped); test partition_instruments places indices in connection 0; test failover_watchdog activates Upstox after 10s silent (freezegun); test publish sends to Redpanda with correct key

**Acceptance Criteria:**
- [ ] `on_ticks()` deduplicates within 100ms — sending same tick twice within 100ms only publishes once (Valkey mock)
- [ ] `partition_instruments()` places all 4 index instruments (NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY) in connection 0
- [ ] `failover_watchdog()` calls `activate_upstox_failover()` when no ticks received for 30s (freezegun test)
- [ ] `activate_upstox_failover()` calls `registry.mark_unhealthy("kite")` and sends founder alert
- [ ] Redpanda messages published to `flow.raw` topic with `instrument_token` bytes as key (Kafka mock)
- [ ] Prometheus counters `ticks_total` and `failovers_total` increment correctly (Prometheus mock)
- [ ] `pytest tests/ingestion/test_kite_consumer.py` passes green in CI

**Docs Triggered:** `ARCHITECTURE` (update live data flow), `CHANGELOG`

**Commit Template:** `feat(ingest): Kite WebSocket 3-connection consumer + Upstox failover + Redpanda fanout`

---

#### P1.2 — NSE Data Integration Hub (Option Chain + Bhavcopy + FII/DII) ✅ Done (2026-06-12)

**Goal:** Build the orchestrator service that schedules every NSE data source on its correct schedule — option chain every 3 min during market hours, FII/DII every 30 min, Bhavcopy at 18:30, BSE insider trades at 17:00, RBI events on-publish — creating a single cron-coordinated hub that ensures no data source is missed or double-polled.

**Branch:** `p1/p12-nse-data-hub`

**Technical Spec:**

`services/ingestion/nse_hub.py`:
```
NSEDataHub:
  IST = ZoneInfo("Asia/Kolkata")

  __init__():
    - nse: NSEHiddenAdapter (from P0.1)
    - option_chain_scraper: OptionChainScraper (from P0.4)
    - bhavcopy_pipeline: BhavcopyCPipeline (from P0.2)
    - ch_client: ClickHouse client
    - scheduler: APScheduler AsyncIOScheduler

  setup_jobs() -> None:
    # Market hours jobs (09:15-15:30 IST weekdays)
    scheduler.add_job(option_chain_scraper.poll_all_symbols,
      trigger=IntervalTrigger(seconds=180),
      id="option_chain",
      next_run_time=next_market_open())

    # FII/DII: every 30 minutes during market hours + post-market
    scheduler.add_job(self.poll_fii_dii,
      trigger=CronTrigger(minute="*/30", hour="9-15", day_of_week="mon-fri", timezone=IST),
      id="fii_dii")

    # Pre-market setup (07:45 IST weekdays) — will feed P2.2
    scheduler.add_job(self.run_premarket_setup,
      trigger=CronTrigger(hour=7, minute=45, day_of_week="mon-fri", timezone=IST),
      id="premarket_setup")

    # Post-market Bhavcopy (18:30 IST weekdays)
    scheduler.add_job(bhavcopy_pipeline.run_daily,
      trigger=CronTrigger(hour=18, minute=30, day_of_week="mon-fri", timezone=IST),
      id="bhavcopy_daily")

    # BSE insider trades (17:00 IST weekdays)
    scheduler.add_job(self.scrape_bse_insider_trades,
      trigger=CronTrigger(hour=17, minute=0, day_of_week="mon-fri", timezone=IST),
      id="bse_insider")

    # Block deal window (08:45 to 09:00 IST — every minute)
    scheduler.add_job(self.poll_block_deals,
      trigger=CronTrigger(minute="*", hour="8", day_of_week="mon-fri", timezone=IST),
      id="block_deals_preopen")

    # Bulk deals (daily 17:30 IST after NSE/BSE publish)
    scheduler.add_job(self.poll_bulk_deals,
      trigger=CronTrigger(hour=17, minute=30, day_of_week="mon-fri", timezone=IST),
      id="bulk_deals")

  poll_fii_dii() -> None:
    - raw = await nse.fii_dii()
    - Insert into flow.fii_dii_daily: {date=today, fii_buy_value, fii_sell_value, fii_net_value, dii_*}
    - Update Valkey: SET live:fii_net:{today} {fii_net_value} EX 86400
    - If fii_net_value < -3000: emit FII_CAPITULATION signal to flow.events
    - If fii_net_value > 2000 AND nifty_down_today: emit FII_ACCUMULATION signal

  scrape_bse_insider_trades() -> None:
    - GET https://www.bseindia.com/markets/equity/EQReports/InsDealingReport.html
    - Parse HTML table with BeautifulSoup: extract dealer name, company, shares, price, date
    - Filter: mode=="Buy" AND dealer_type in {"Director", "Promoter", "KMP"}
    - For each buy: emit INSIDER_BUY signal to flow.events
    - Store raw rows in ClickHouse flow.alternative_data (source="BSE_INSIDER")

  poll_block_deals() -> None:
    - Only run between 08:45 and 09:00 IST (block deal window)
    - GET https://www.nseindia.com/api/block-deal (NSE hidden API)
    - Parse block deals: symbol, quantity, price, client_name, deal_type (buy/sell)
    - For each deal: compute notional = quantity × price; compare to 5-day avg daily notional
    - If notional > 5 × avg_daily_notional: emit BLOCK_DEAL signal

  poll_bulk_deals() -> None:
    - Download NSE bulk deal CSV: https://archives.nseindia.com/archives/equities/bulk/bulk_{DDMMMYYYY}.csv
    - Download BSE bulk deal CSV: https://www.bseindia.com/downloads/bulk.csv (date-parameterized)
    - Merge both; deduplicate by (symbol, quantity, price, date)
    - For each deal with shares > 0.5% of total equity: emit BULK_DEAL signal

  run_premarket_setup() -> None:
    - Stub for P2.2 — logs "pre-market setup job triggered" at 07:45 IST
    - Will be filled in P2.2 with full SGX Nifty + futures gap analysis

  next_market_open() -> datetime:
    - From now(), find next 09:15 IST on a trading day (non-weekend, non-NSE-holiday)
```

`services/ingestion/bse_scraper.py`:
```
BSEScraper:
  __init__():
    - aiohttp.ClientSession with browser User-Agent
    - BeautifulSoup parser for BSE HTML tables

  get_insider_trades(date: date) -> list[dict]:
    - GET https://www.bseindia.com/markets/equity/EQReports/InsDealingReport.html?Fdt={date}&Tdt={date}
    - Parse HTML: find <table id="ContentPlaceHolder1_divInsiderTrading"> (verify on site)
    - Extract rows: {company, isin, scrip_code, insider_name, category, date_allotment, before_acquisition, after_acquisition, deal_type, quantity, price}
    - Return filtered (deal_type=="Buy" AND category in {"Director", "Promoter", "CEO", "CFO", "KMP"})
```

**Files to Create:**
- `services/ingestion/nse_hub.py` — APScheduler orchestrator for all NSE/BSE data sources
- `services/ingestion/bse_scraper.py` — BSE insider trade HTML scraper
- `tests/ingestion/test_nse_hub.py` — test all 8 scheduler jobs registered; test poll_fii_dii emits FII_CAPITULATION when net sell > 3000Cr (Kafka mock); test scrape_bse_insider_trades parses fixture HTML; test block deal window enforcement (only runs 08:45-09:00)
- `tests/ingestion/test_bse_scraper.py` — fixture BSE HTML; test parse returns correct dealer_type filter

**Acceptance Criteria:**
- [ ] 8 APScheduler jobs registered in `setup_jobs()` with correct cron triggers (verified by scheduler.get_jobs())
- [ ] `poll_fii_dii()` emits `FII_CAPITULATION` event to Redpanda when fii_net_value = -3500 (mocked NSE adapter)
- [ ] `poll_fii_dii()` emits `FII_ACCUMULATION` when fii_net = +2500 AND Nifty down (Valkey mock for nifty level)
- [ ] `poll_block_deals()` does NOT run when called at 09:30 IST (outside 08:45-09:00 window)
- [ ] `scrape_bse_insider_trades()` parses fixture HTML and returns only Director/Promoter Buy rows
- [ ] Bhavcopy job scheduled at exactly 18:30 IST (verified with APScheduler job trigger inspection)
- [ ] `run_premarket_setup()` logs expected message without error (stub test)
- [ ] CI test passes green

**Docs Triggered:** `CHANGELOG`, `ARCHITECTURE` (update scheduler diagram)

**Commit Template:** `feat(ingest): NSE data hub — option chain + FII/DII + Bhavcopy + insider + block/bulk orchestrator`

---

#### P1.3 — Indian F&O Classifier Core (Rust, All 25 Signal Types) ✅ Done (2026-06-12)

**Goal:** Implement the complete 25-signal Indian F&O classifier in Rust as a Redpanda consumer of `flow.raw`, producing `flow.events` with typed signals, confidence scores, and tier assignments — this is the core intelligence layer and every delivery path depends on it.

> **Delivered (PR pending):** All 25 signal checks as pure `(SignalSnapshot, SignalContext, Thresholds) -> Option<FlowEvent>` functions in `signals.rs`; `IndianFOClassifier` 25-entry dispatch in `classifier.rs`; `InstrumentState` rolling delta state; `ContextProvider` (ClickHouse 5d-OI avg + Valkey live VIX/PCR/FII); externalised `config/thresholds.toml`; binary renamed `op-classifier-india`. 39 cargo tests (per-signal boundaries + ≤100 confidence property test + all-25-fire well-formedness); `cargo clippy -- -D warnings` clean. Output is the `flow.events` topic (canonical `nse_hub._emit` JSON shape); ClickHouse write left to the dedicated sink. Superseded ITER-001 US files (`event.rs`/`normalizer.rs`/`sink.rs`) removed. Note: throughput/release-size acceptance items are informational (CI gates on clippy+test only); cross-source signal de-dup is deferred to the P3 delivery layer.

**Branch:** `p1/p13-indian-fo-classifier`

**Technical Spec:**

`services/classifier/src/main.rs`:
```rust
// Binary: op-classifier-india
// Consumes: Redpanda flow.raw
// Produces: Redpanda flow.events
// Reads: ClickHouse for 5-day OI avg, 30-day delivery avg, 52-week GEX percentile
// Reads: Valkey for live PCR, VIX, FII net (set by NSE hub every 30min)

fn main() {
    let consumer = create_kafka_consumer("flow.raw", "classifier-india");
    let producer = create_kafka_producer();
    let ch_client = create_clickhouse_client();
    let valkey = create_valkey_client();
    let classifier = IndianFOClassifier::new(ch_client, valkey);

    loop {
        let msg = consumer.poll(Duration::from_millis(100));
        if let Some(Ok(msg)) = msg {
            let raw: RawEvent = serde_json::from_slice(msg.payload().unwrap()).unwrap();
            let signals = classifier.classify(&raw);
            for signal in signals {
                let payload = serde_json::to_vec(&signal).unwrap();
                producer.send(
                    FutureRecord::to("flow.events")
                        .payload(&payload)
                        .key(&raw.instrument_token.to_string()),
                    Duration::from_secs(5),
                );
            }
        }
    }
}
```

`services/classifier/src/classifier.rs`:
```rust
pub struct IndianFOClassifier {
    ch: ClickhouseClient,
    valkey: ValKeyClient,
    // Threshold configs
    oi_velocity_index_threshold: f64,   // 100_000 lots/min for indices
    oi_velocity_stock_threshold: f64,   // 10_000 lots/min for stocks
    oi_spike_multiplier: f64,            // 5.0 × 5-day avg
    pcr_low_threshold: f64,              // 0.5
    pcr_high_threshold: f64,            // 1.5
    block_deal_notional_multiplier: f64, // 5.0 × daily avg
}

impl IndianFOClassifier {
    pub fn classify(&self, raw: &RawEvent) -> Vec<FlowEvent> {
        let mut signals = Vec::new();
        let ctx = self.load_context(raw);

        // 1. OI_SPIKE
        if let Some(sig) = self.check_oi_spike(raw, &ctx) { signals.push(sig); }
        // 2. OI_VELOCITY
        if let Some(sig) = self.check_oi_velocity(raw, &ctx) { signals.push(sig); }
        // 3. OI_DRAIN
        if let Some(sig) = self.check_oi_drain(raw, &ctx) { signals.push(sig); }
        // 4. PCR_EXTREME
        if let Some(sig) = self.check_pcr_extreme(&ctx) { signals.push(sig); }
        // 5. PCR_TREND
        if let Some(sig) = self.check_pcr_trend(&ctx) { signals.push(sig); }
        // 6-25: all remaining signals...
        signals
    }

    fn load_context(&self, raw: &RawEvent) -> SignalContext {
        SignalContext {
            oi_5d_avg: self.ch.query_scalar(
                "SELECT avg(open_interest) FROM flow.bhavcopy_daily
                 WHERE symbol = ? AND date >= today() - 5",
                &[raw.tradingsymbol.as_str()]
            ).unwrap_or(0.0),
            current_pcr: self.valkey.get_f64(&format!("live:pcr:{}", raw.underlying)).unwrap_or(1.0),
            india_vix: self.valkey.get_f64("live:vix").unwrap_or(15.0),
            fii_net_today: self.valkey.get_f64("live:fii_net:today").unwrap_or(0.0),
            days_to_expiry: self.compute_dte(raw),
            // ... remaining context fields
        }
    }

    fn check_oi_spike(&self, raw: &RawEvent, ctx: &SignalContext) -> Option<FlowEvent> {
        // Requires: oi_change from RawEvent (OI delta since previous tick)
        let oi_change = raw.oi_change.unwrap_or(0);
        if ctx.oi_5d_avg <= 0.0 { return None; }
        let spike_ratio = oi_change as f64 / ctx.oi_5d_avg;
        if spike_ratio < self.oi_spike_multiplier { return None; }

        let base_confidence = (spike_ratio / self.oi_spike_multiplier * 60.0).min(80.0);
        Some(FlowEvent {
            signal_type: "OI_SPIKE".into(),
            confidence: apply_multipliers(base_confidence, ctx),
            tier_min: if base_confidence > 70.0 { 0 } else { 1 },
            narrative: format!(
                "{symbol} {strike}{opt}: {oi_change}L new OI. 5d avg: {avg:.1f}L. Ratio: {ratio:.1f}×.",
                symbol = raw.tradingsymbol, strike = raw.strike.unwrap_or(0.0),
                opt = raw.option_type.as_deref().unwrap_or(""),
                oi_change = oi_change / 100_000, // convert lots to L (lakh)
                avg = ctx.oi_5d_avg / 100_000.0,
                ratio = spike_ratio
            ),
            ..default_event(raw, ctx)
        })
    }

    fn check_pcr_extreme(&self, ctx: &SignalContext) -> Option<FlowEvent> {
        let pcr = ctx.current_pcr;
        if pcr >= self.pcr_low_threshold && pcr <= self.pcr_high_threshold { return None; }
        let extreme = pcr < 0.4 || pcr > 1.6;
        Some(FlowEvent {
            signal_type: "PCR_EXTREME".into(),
            confidence: if extreme { 85.0 } else { 65.0 },
            tier_min: if extreme { 0 } else { 1 },
            narrative: format!("PCR: {pcr:.2f}. CE OI: {ce}L, PE OI: {pe}L.", pcr = pcr, ...),
            ..FlowEvent::default()
        })
    }

    fn check_short_cover(&self, raw: &RawEvent, ctx: &SignalContext) -> Option<FlowEvent> {
        // SHORT_COVER = OI falling + price rising
        let oi_falling = raw.oi_change.unwrap_or(0) < 0;
        let price_rising = raw.price_change_pct.unwrap_or(0.0) > 0.3;
        if !(oi_falling && price_rising) { return None; }
        Some(FlowEvent { signal_type: "SHORT_COVER".into(), confidence: 70.0, tier_min: 1, ... })
    }

    fn check_long_unwind(&self, raw: &RawEvent, ctx: &SignalContext) -> Option<FlowEvent> {
        // LONG_UNWIND = OI falling + price falling
        let oi_falling = raw.oi_change.unwrap_or(0) < 0;
        let price_falling = raw.price_change_pct.unwrap_or(0.0) < -0.3;
        if !(oi_falling && price_falling) { return None; }
        Some(FlowEvent { signal_type: "LONG_UNWIND".into(), confidence: 70.0, tier_min: 1, ... })
    }

    fn check_put_writing(&self, raw: &RawEvent) -> Option<FlowEvent> {
        // PUT_WRITING = PE OI increasing AND PE premium rising
        if raw.option_type.as_deref() != Some("PE") { return None; }
        let oi_adding = raw.oi_change.unwrap_or(0) > 0;
        let premium_rising = raw.price_change_pct.unwrap_or(0.0) > 0.0;
        if !(oi_adding && premium_rising) { return None; }
        Some(FlowEvent { signal_type: "PUT_WRITING".into(), confidence: 65.0, tier_min: 1, ... })
    }

    fn check_call_writing(&self, raw: &RawEvent) -> Option<FlowEvent> {
        // CALL_WRITING = CE OI increasing AND CE premium rising
        if raw.option_type.as_deref() != Some("CE") { return None; }
        let oi_adding = raw.oi_change.unwrap_or(0) > 0;
        let premium_rising = raw.price_change_pct.unwrap_or(0.0) > 0.0;
        if !(oi_adding && premium_rising) { return None; }
        Some(FlowEvent { signal_type: "CALL_WRITING".into(), confidence: 65.0, tier_min: 1, ... })
    }

    fn check_iv_percentile_extreme(&self, raw: &RawEvent, ctx: &SignalContext) -> Option<FlowEvent> {
        let iv_rank = ctx.iv_rank;
        if iv_rank <= 20.0 || iv_rank >= 80.0 { return None; }  // wait — invert: signal when extreme
        // Actually signal when iv_rank > 80 (high IV) or < 20 (low IV)
        if iv_rank > 20.0 && iv_rank < 80.0 { return None; }
        Some(FlowEvent { signal_type: "IV_PERCENTILE_EXTREME".into(), confidence: 70.0, tier_min: 0, ... })
    }

    fn check_india_vix_spike(&self, raw: &RawEvent, ctx: &SignalContext) -> Option<FlowEvent> {
        // Only classified when VIX delta > 10% in 15 min (computed by NSE hub, stored in Valkey)
        let vix_delta_pct = self.valkey.get_f64("live:vix_delta_15m").unwrap_or(0.0);
        if vix_delta_pct < 10.0 { return None; }
        Some(FlowEvent {
            signal_type: "INDIA_VIX_SPIKE".into(),
            confidence: 95.0,
            tier_min: 0,
            narrative: format!("India VIX rose {:.1f}% in 15min to {:.1f}.", vix_delta_pct, ctx.india_vix),
            ..default_event(raw, ctx)
        })
    }

    fn apply_confidence_multipliers(base: f64, ctx: &SignalContext) -> f64 {
        let vix_m = if ctx.india_vix > 20.0 { 1.2 } else if ctx.india_vix < 13.0 { 0.8 } else { 1.0 };
        let fii_m = if ctx.fii_signal_aligned { 1.15 } else { 0.85 };
        let pcr_m = if ctx.pcr_extreme { 1.2 } else { 1.0 };
        let expiry_m = if ctx.days_to_expiry <= 2 { 1.3 } else { 1.0 };
        (base * vix_m * fii_m * pcr_m * expiry_m).min(100.0)
    }
}
```

`services/classifier/src/signals.rs`:
```rust
// All 25 signal type implementations in dedicated signal modules:
pub mod oi_spike;        // OI_SPIKE, OI_VELOCITY, OI_DRAIN
pub mod pcr;             // PCR_EXTREME, PCR_TREND
pub mod sweep;           // SWEEP (consecutive fills across strikes)
pub mod deals;           // BLOCK_DEAL, BULK_DEAL
pub mod gex;             // GEX_FLIP, GEX_EXTREME (read from Valkey, set by Python GEX engine)
pub mod max_pain;        // MAX_PAIN_DIVERGENCE
pub mod vix;             // INDIA_VIX_SPIKE, INDIA_VIX_THRESHOLD
pub mod iv;              // IV_PERCENTILE_EXTREME
pub mod positioning;     // PUT_WRITING, CALL_WRITING, SHORT_COVER, LONG_UNWIND
pub mod fii;             // FII_CAPITULATION, FII_ACCUMULATION (read from Valkey)
pub mod insider;         // INSIDER_BUY (read from ClickHouse flow.alternative_data)
pub mod delivery;        // DELIVERY_SPIKE (computed from Bhavcopy)
pub mod sector;          // SECTOR_ROTATION
pub mod expiry;          // EXPIRY_SETUP
pub mod sentiment;       // YOUTUBE_SENTIMENT
```

`services/classifier/config/thresholds.toml`:
```toml
[oi]
spike_multiplier = 5.0          # delta_oi > 5 × 5d avg
velocity_index_lots_per_min = 100000
velocity_stock_lots_per_min = 10000
drain_rate_pct_per_hour = 50.0  # OI falls > 50% of open OI in 60 min

[pcr]
extreme_low = 0.5
extreme_high = 1.5
very_extreme_low = 0.4   # triggers tier_min=0 instead of 1
very_extreme_high = 1.6
trend_delta_30min = 0.3  # PCR moves > 0.3 in 30 min

[deals]
block_notional_multiplier = 5.0  # notional > 5× daily avg
bulk_shares_pct = 0.5            # > 0.5% of total shares

[fii]
capitulation_crore = 3000
accumulation_crore = 2000
down_day_threshold_pct = -0.5  # Nifty must be down 0.5% for ACCUMULATION signal

[max_pain]
nifty_divergence_points = 200
banknifty_divergence_points = 300
stock_divergence_pct = 1.5     # stock: spot > 1.5% from max pain

[vix]
spike_pct_15min = 10.0
threshold_levels = [15, 20, 25, 30]

[iv]
extreme_high_rank = 80
extreme_low_rank = 20

[sweep]
max_seconds_between_fills = 60
min_strikes_crossed = 3
min_fills = 5
```

**Files to Create:**
- `services/classifier/src/main.rs` — binary entry point, Kafka consumer loop
- `services/classifier/src/classifier.rs` — IndianFOClassifier struct + classify() dispatch
- `services/classifier/src/signals/` — one module per signal group (oi, pcr, sweep, deals, gex, vix, iv, positioning, fii, insider, delivery, sector, expiry, sentiment)
- `services/classifier/src/context.rs` — SignalContext struct, load_context() (ClickHouse + Valkey reads)
- `services/classifier/src/models.rs` — RawEvent, FlowEvent, SignalContext structs with serde
- `services/classifier/config/thresholds.toml` — all numeric thresholds externalized
- `services/classifier/Cargo.toml` — dependencies: rdkafka, clickhouse, redis, serde_json, tokio, uuid
- `tests/classifier/test_signals.rs` — unit tests for each of 25 signal types with boundary conditions

**Acceptance Criteria:**
- [ ] `cargo test` passes for all 25 signal unit tests (boundary conditions: at threshold, below, above)
- [ ] `OI_SPIKE` fires when `oi_change = 5.1 × oi_5d_avg`, does NOT fire at `4.9 ×`
- [ ] `PCR_EXTREME` fires with `tier_min=1` at PCR=0.45; fires with `tier_min=0` at PCR=0.38
- [ ] `SHORT_COVER` fires when OI falling AND price up 0.4%; does NOT fire when price flat
- [ ] `LONG_UNWIND` fires when OI falling AND price down 0.4%
- [ ] `INDIA_VIX_SPIKE` fires at 10.5% delta, does NOT fire at 9.5% delta
- [ ] `apply_confidence_multipliers()` returns ≤100 for all combinations of multipliers (property test with 1000 random inputs)
- [ ] Classifier throughput: 10,000 ticks/sec on single thread (benchmark test)
- [ ] All 25 signals emit `FlowEvent` with correct `signal_type`, `confidence`, `tier_min`, and non-empty `narrative`
- [ ] `cargo build --release` succeeds and binary `op-classifier-india` is < 20MB

**Docs Triggered:** `ARCHITECTURE` (classifier diagram), `CHANGELOG`, `MEMORY`

**Commit Template:** `feat(classify): Indian F&O Rust classifier — all 25 signal types with confidence scoring`

---

#### P1.4 — Alternative Data Classifiers (POSOCO, IMD, MarineTraffic, NPCI) ✅ Done (2026-06-12)

**Goal:** Stand up scrapers for 5 alternative data sources on their natural update schedules, store in `flow.alternative_data`, and emit thematic signals that give the founder macro context that no mainstream Indian trading platform provides.

**Branch:** `p1/p14-alternative-data`

**Technical Spec:**

`services/ingestion/alternative/posoco.py`:
```
POSOCOScraper:
  URL = "https://posoco.in/reports/daily-reports/"
  SIGNAL_THRESHOLD_HIGH = 1.15  # 15% above 30-day avg = high industrial demand
  SIGNAL_THRESHOLD_LOW = 0.85   # 15% below 30-day avg = industrial slowdown

  fetch_daily_generation() -> dict:
    - GET URL with BeautifulSoup
    - Parse latest daily generation report (PDF table or HTML)
    - Extract: total_generation_mu (million units), regional_breakdown
    - Return {date, total_mu, north_mu, south_mu, east_mu, west_mu}

  classify(data: dict, thirty_day_avg: float) -> str | None:
    - ratio = data["total_mu"] / thirty_day_avg
    - If ratio > SIGNAL_THRESHOLD_HIGH: return "POWER_HIGH"
    - If ratio < SIGNAL_THRESHOLD_LOW: return "POWER_LOW"
    - Return None
    # Related tickers: NTPC, POWERGRID, TATAPOWER, JSWENERGY, ADANIPOWER

  run_daily() -> None:  # Cron: 09:00 IST weekdays
    - data = await fetch_daily_generation()
    - avg = ch_query_30day_avg()
    - signal = classify(data, avg)
    - Insert into flow.alternative_data (source="POSOCO", metric_name="generation_mu", metric_value=data["total_mu"])
    - If signal: emit FlowEvent(signal_type=signal, underlying_index="NTPC", confidence=60, tier_min=0)
```

`services/ingestion/alternative/imd.py`:
```
IMDScraper:
  URL = "https://mausam.imd.gov.in/responsive/rainfallinformation.php"
  # Runs Jun-Sep only (monsoon season)
  DEFICIT_THRESHOLD_PCT = -10  # > 10% deficit = bearish for agri stocks
  SURPLUS_THRESHOLD_PCT = +10  # > 10% surplus = bearish for agri (excess flood risk)

  fetch_monsoon_data() -> dict:
    - GET URL, parse cumulative rainfall vs LPA (Long Period Average)
    - Extract: cumulative_mm, lpa_mm, deviation_pct, all_india_spatial_coverage_pct
    - Return {date, cumulative_mm, lpa_mm, deviation_pct}

  run_weekly() -> None:  # Cron: Tuesday 10:00 IST, Jun-Sep only
    - data = await fetch_monsoon_data()
    - Insert into flow.alternative_data (source="IMD", metric_name="monsoon_deviation_pct")
    - If abs(data["deviation_pct"]) > 10: emit FlowEvent(signal_type="MONSOON", confidence=65, tier_min=0)
    # Related tickers: RALSIL, ESCORTS, JUBLPHARMA, DABUR (agri exposure)
```

`services/ingestion/alternative/marine.py`:
```
MarineTrafficScraper:
  # Uses MarineTraffic free tier: vessel count at major Indian ports
  FREE_API_URL = "https://services.marinetraffic.com/api/getvessel/v:3/{api_key}/vessel_type:4,6/portid:{port_id}"
  INDIAN_PORTS = {
    "JNPT_NHAVA_SHEVA": "IN_NHV",  # Mumbai
    "MUNDRA": "IN_MUN",             # Adani Ports primary
    "HAZIRA": "IN_HAZ",             # POSCO steel, Essar
    "VISAKHAPATNAM": "IN_VTZ",     # Steel + Coal
  }

  fetch_port_traffic(port_id: str) -> int:
    - GET API with api_key from /run/secrets/marinetraffic_key
    - Return vessel count at port

  run_daily() -> None:  # Cron: 08:00 IST weekdays
    - For each port: count = await fetch_port_traffic(port_id)
    - Compare to 30-day rolling average
    - Insert into flow.alternative_data
    - If count > 1.3 × avg: emit PORT_TRAFFIC signal (related: ADANIPORTS, GPPL, JSW)
```

`services/ingestion/alternative/npci.py`:
```
NPCIScraper:
  URL = "https://www.npci.org.in/what-we-do/upi/upi-one-world/product-statistics"

  fetch_upi_stats() -> dict:
    - GET URL, BeautifulSoup parse latest monthly UPI volume table
    - Extract: transactions_count_cr, value_lakh_cr
    - Return {month, transactions_count_cr, value_lakh_cr}

  run_monthly() -> None:  # Cron: 2nd of each month 10:00 IST
    - data = await fetch_upi_stats()
    - Compare to 3-month rolling average
    - Insert into flow.alternative_data
    - If growth > 20% MoM: emit FINTECH_SENTIMENT (related: PAYTM, POLICYBZR, FSN)
```

`services/ingestion/alternative/gem.py`:
```
GEMScraper:
  BASE_URL = "https://mkp.gem.gov.in/api/v1/orders"

  fetch_tenders_awarded() -> list[dict]:
    - GET BASE_URL?status=awarded&category=infrastructure
    - Map awarded companies to listed NSE entities using name matching
    - Filter: value > ₹100 Cr (significant government contract)

  run_weekly() -> None:  # Cron: Monday 09:00 IST
    - tenders = await fetch_tenders_awarded()
    - For each tender with mapped listed company:
        Insert into flow.alternative_data (source="GEM")
        Emit TENDER_AWARD signal (tier_min=0, confidence=55)
    # Related tickers: L&T, NCC, IRCON, RITES, BEML
```

**Files to Create:**
- `services/ingestion/alternative/__init__.py`
- `services/ingestion/alternative/posoco.py` — POSOCO power generation scraper + POWER_HIGH/POWER_LOW signals
- `services/ingestion/alternative/imd.py` — IMD monsoon data scraper + MONSOON signal
- `services/ingestion/alternative/marine.py` — MarineTraffic port traffic + PORT_TRAFFIC signal
- `services/ingestion/alternative/npci.py` — NPCI UPI stats + FINTECH_SENTIMENT signal
- `services/ingestion/alternative/gem.py` — GEM tender awards + TENDER_AWARD signal
- `tests/ingestion/test_alternative_scrapers.py` — fixture HTML/JSON for each source; test parse + signal threshold logic; test POWER_HIGH fires at 1.16×, not at 1.14×

**Acceptance Criteria:**
- [ ] `POSOCOScraper.classify()` returns "POWER_HIGH" at ratio 1.16, None at 1.14, "POWER_LOW" at 0.84
- [ ] `IMDScraper.run_weekly()` only executes June-September (month check test)
- [ ] `GEMScraper.fetch_tenders_awarded()` maps "Larsen & Toubro" to "LT" in NSE symbol lookup
- [ ] All 5 scrapers insert rows into `flow.alternative_data` (ClickHouse mock)
- [ ] All 5 produce valid `FlowEvent` with `tier_min=0` (founder-only alternative signals)
- [ ] No secrets in source — MarineTraffic API key from `/run/secrets/` (grep test)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(ingest): alternative data — POSOCO + IMD monsoon + MarineTraffic + NPCI + GEM tender`

---

#### P1.5 — Bulk/Block Deal Live Monitor ✅ Done (2026-06-13)

**Goal:** Capture block deals in real-time during the 08:45-09:00 NSE block window, ingest both NSE and BSE bulk deal CSVs post-market, and emit `BLOCK_DEAL` (immediate, < 60s during window) and `BULK_DEAL` (daily 17:30) signals with lot-normalized context.

**Branch:** `p1/p15-bulk-block-monitor`

**Technical Spec:**

`services/ingestion/deals/block_deal_monitor.py`:
```
BlockDealMonitor:
  BLOCK_WINDOW_START = time(8, 45)
  BLOCK_WINDOW_END = time(9, 0)
  NSE_BLOCK_DEAL_URL = "https://www.nseindia.com/api/block-deal"
  POLL_INTERVAL_SECONDS = 60  # every minute during window

  __init__(nse_adapter: NSEHiddenAdapter, ch_client, kafka_producer):
    - Valkey: store known deal IDs to deduplicate (SET block_deal:seen:{deal_id} EX 86400)

  is_in_block_window() -> bool:
    - now = datetime.now(IST).time()
    - Return BLOCK_WINDOW_START <= now <= BLOCK_WINDOW_END

  poll_block_deals() -> None:
    - If not is_in_block_window(): return
    - raw = await nse_adapter._get("block_deal")  # uses NSE hidden API
    - deals = parse_block_deals(raw)
    - For each deal: process_deal(deal)

  parse_block_deals(raw: dict) -> list[dict]:
    - Extract from raw["data"] list
    - Each deal: {symbol, quantity, price, client_name, deal_type, timestamp}
    - Compute: notional_inr = quantity × price

  process_deal(deal: dict) -> None:
    - deal_id = hashlib.md5(f"{deal['symbol']}:{deal['quantity']}:{deal['price']}:{deal['timestamp']}".encode()).hexdigest()
    - If Valkey.get(f"block_deal:seen:{deal_id}"): return  # dedup
    - Valkey.set(f"block_deal:seen:{deal_id}", "1", EX=86400)
    - avg_daily_notional = ch_query_avg_daily_notional(deal["symbol"])  # 5-day average
    - notional_ratio = deal["notional_inr"] / avg_daily_notional
    - If notional_ratio >= 5.0:
        confidence = min(100, int(notional_ratio / 5.0 * 65))
        emit FlowEvent(
          signal_type="BLOCK_DEAL",
          symbol=deal["symbol"],
          notional_inr=deal["notional_inr"],
          confidence=confidence,
          tier_min=0,  # FOUNDER gets immediately; paid gets with 15-min delay via P3.1
          narrative=f"Block deal {deal['symbol']}: {deal['quantity']:,} shares @ ₹{deal['price']:.1f}. Notional ₹{deal['notional_inr']/1e7:.1f}Cr. {notional_ratio:.1f}× daily avg."
        )
    - Store in flow.alternative_data (source="NSE_BLOCK")
```

`services/ingestion/deals/bulk_deal_ingestor.py`:
```
BulkDealIngestor:
  NSE_BULK_URL = "https://archives.nseindia.com/archives/equities/bulk/bulk_{date_ddmmmyyyy}.csv"
  BSE_BULK_URL = "https://www.bseindia.com/downloads/Bulk.csv"  # date filter in form POST

  __init__(ch_client, kafka_producer):

  run_daily() -> None:  # Called at 17:30 IST from NSE hub
    - date = date.today()
    - nse_deals = await fetch_nse_bulk(date)
    - bse_deals = await fetch_bse_bulk(date)
    - all_deals = deduplicate_across_exchanges(nse_deals + bse_deals)
    - For each deal: process_bulk_deal(deal)

  fetch_nse_bulk(date: date) -> list[dict]:
    - GET NSE_BULK_URL.format(date_ddmmmyyyy=format_date(date))
    - Parse CSV: Symbol, Deal_Type, Client_Name, Quantity, Price
    - Compute shares_pct: quantity / total_listed_shares_for_symbol (lookup in ClickHouse)
    - Return list of deal dicts

  fetch_bse_bulk(date: date) -> list[dict]:
    - POST BSE URL with date params (BSE requires form submission)
    - Parse response CSV (same structure)
    - Map BSE scrip code → NSE symbol (via static scrip_code_map.csv)

  deduplicate_across_exchanges(deals: list[dict]) -> list[dict]:
    - Group by (normalized_symbol, quantity, price, date)
    - If same deal appears on both NSE and BSE: keep one, mark exchange="BOTH"

  process_bulk_deal(deal: dict) -> None:
    - If deal["shares_pct"] < 0.5: return  # not a significant bulk deal
    - confidence = min(100, int(deal["shares_pct"] / 0.5 * 60))
    - emit FlowEvent(signal_type="BULK_DEAL", tier_min=1, confidence=confidence, ...)
    - Insert into flow.alternative_data (source="NSE_BULK" or "BSE_BULK")
```

**Files to Create:**
- `services/ingestion/deals/__init__.py`
- `services/ingestion/deals/block_deal_monitor.py` — real-time 08:45-09:00 block deal monitor
- `services/ingestion/deals/bulk_deal_ingestor.py` — post-market NSE + BSE bulk deal CSV ingestion
- `tests/ingestion/test_block_deal_monitor.py` — test window enforcement, dedup, signal emission at 5× threshold
- `tests/ingestion/test_bulk_deal_ingestor.py` — fixture CSVs for NSE + BSE; test cross-exchange dedup; test 0.5% shares threshold

**Acceptance Criteria:**
- [ ] `poll_block_deals()` emits `BLOCK_DEAL` when notional_ratio = 5.1×, does NOT emit at 4.9×
- [ ] `poll_block_deals()` does NOT run outside 08:45-09:00 window (time mock test)
- [ ] Same block deal hash processed twice → only one Kafka message (dedup test)
- [ ] `fetch_nse_bulk()` + `fetch_bse_bulk()` → `deduplicate_across_exchanges()` collapses 1 duplicated deal to 1 with exchange="BOTH"
- [ ] `process_bulk_deal()` skips deal with 0.3% shares (below 0.5% threshold)
- [ ] `BLOCK_DEAL` has `tier_min=0`; `BULK_DEAL` has `tier_min=1`

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(ingest): bulk/block deal live monitor — NSE 08:45 window + BSE post-market ingestor`

---

#### P1.6 — Delivery Percentage Spike Detector ✅ Done (2026-06-13)

**Goal:** Run a daily post-Bhavcopy job that compares each stock's delivery percentage to its 30-day rolling average and emits `DELIVERY_SPIKE` signals for the top 200 liquid NSE stocks — surfacing institutional cash market accumulation that most algorithmic systems miss entirely.

**Branch:** `p1/p16-delivery-spike`

**Technical Spec:**

`services/signals/delivery/spike_detector.py`:
```
DeliverySpikeDetector:
  TOP_200_LIQUID = [  # Updated monthly from NSE FO permit list
    "RELIANCE", "TCS", "HDFC", "INFY", "ICICIBANK", "SBIN", "AXISBANK",
    "BAJFINANCE", "HINDUNILVR", "LT", "KOTAKBANK", "ITC", "ASIANPAINT",
    "MARUTI", "SUNPHARMA", "TITAN", "WIPRO", "NTPC", "POWERGRID", "ULTRACEMCO",
    # ... 180 more from NSE F&O permitted list
  ]
  DELIVERY_SPIKE_MULTIPLIER = 2.0   # delivery_pct > 2× 30-day avg
  VOLUME_SPIKE_MULTIPLIER = 2.0     # volume must also be > 2× avg (avoid low-vol noise)
  MIN_DELIVERY_PCT = 20.0           # must be at least 20% delivery even after spike

  __init__(ch_client, kafka_producer):

  run_post_bhavcopy() -> None:  # Called by NSE hub at 18:45 IST (15min after Bhavcopy load)
    - For each symbol in TOP_200_LIQUID:
        row = ch_query_latest_bhavcopy(symbol)  # from flow.bhavcopy_daily for today
        If row is None: continue  # trading halt or no data
        check_delivery_spike(symbol, row)

  check_delivery_spike(symbol: str, row: dict) -> None:
    - delivery_pct = row["delivery_pct"]
    - delivery_30d_avg = row["delivery_30d_avg"]
    - volume = row["volume"]
    - volume_30d_avg = ch_query_volume_avg_30d(symbol)

    If delivery_30d_avg <= 0: return  # not enough history
    If delivery_pct < self.MIN_DELIVERY_PCT: return  # too noisy

    delivery_ratio = delivery_pct / delivery_30d_avg
    volume_ratio = volume / volume_30d_avg

    If delivery_ratio >= DELIVERY_SPIKE_MULTIPLIER AND volume_ratio >= VOLUME_SPIKE_MULTIPLIER:
      confidence = min(100, int((delivery_ratio / 2.0) * 55 + (volume_ratio / 2.0) * 10))
      emit FlowEvent(
        signal_type="DELIVERY_SPIKE",
        symbol=symbol,
        confidence=confidence,
        tier_min=1,
        narrative=f"{symbol} delivery: {delivery_pct:.1f}% (30d avg: {delivery_30d_avg:.1f}%). Volume: {volume/1e6:.1f}M (avg: {volume_30d_avg/1e6:.1f}M). Ratio: {delivery_ratio:.1f}×."
      )
      Insert signal into ClickHouse flow.events (via Redpanda → classifier → enrichment pipeline)
```

**Files to Create:**
- `services/signals/delivery/__init__.py`
- `services/signals/delivery/spike_detector.py` — DELIVERY_SPIKE detection with dual threshold
- `tests/signals/test_delivery_spike.py` — test fires at delivery_ratio=2.1 AND volume_ratio=2.1; does NOT fire at delivery_ratio=1.9; does NOT fire at delivery_pct=15% (below MIN_DELIVERY_PCT); test confidence scaling

**Acceptance Criteria:**
- [ ] `DELIVERY_SPIKE` emitted when delivery_ratio=2.1 AND volume_ratio=2.1 (both above threshold)
- [ ] NOT emitted when delivery_ratio=2.1 but volume_ratio=1.8 (volume must also spike)
- [ ] NOT emitted when delivery_pct=15% even with high ratio (MIN_DELIVERY_PCT filter)
- [ ] Narrative format is SEBI-safe (no directional language) — passes advice_filter
- [ ] `tier_min=1` (paid tier, not founder-only — delivery spikes visible to paid subscribers)
- [ ] Runs on exactly TOP_200_LIQUID list; unlisted symbols skipped

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(signals): delivery spike detector — dual threshold (delivery_pct + volume) for top 200 stocks`

---

#### P1.7 — Sector Rotation Detector (FII Flow Analysis) ✅ Done (2026-06-13)

**Goal:** Compute daily FII net flow per sector across the top 100 F&O stocks and emit `SECTOR_ROTATION` signals when FII is simultaneously selling one sector above ₹500Cr and buying another — a macro-level signal that institutional traders track but retail platforms never surface.

**Branch:** `p1/p17-sector-rotation`

**Technical Spec:**

`services/signals/sector/rotation_detector.py`:
```
SectorRotationDetector:
  SECTOR_MAP = {
    # Symbol → Sector (top 100 F&O stocks mapped to 8 sectors)
    "HDFC": "BFSI", "ICICIBANK": "BFSI", "SBIN": "BFSI", "AXISBANK": "BFSI",
    "KOTAKBANK": "BFSI", "BAJFINANCE": "BFSI", "HDFCAMC": "BFSI",
    "TCS": "IT", "INFY": "IT", "WIPRO": "IT", "HCLTECH": "IT", "TECHM": "IT",
    "SUNPHARMA": "PHARMA", "DRREDDY": "PHARMA", "CIPLA": "PHARMA", "DIVISLAB": "PHARMA",
    "MARUTI": "AUTO", "TATAMOTORS": "AUTO", "M&M": "AUTO", "BAJAJ-AUTO": "AUTO",
    "TATASTEEL": "METAL", "JSWSTEEL": "METAL", "HINDALCO": "METAL", "VEDL": "METAL",
    "LT": "INFRA", "NTPC": "ENERGY", "POWERGRID": "ENERGY", "ONGC": "ENERGY",
    "HINDUNILVR": "FMCG", "ITC": "FMCG", "NESTLEIND": "FMCG", "DABUR": "FMCG",
    # ... remaining 68 stocks
  }
  ROTATION_THRESHOLD_CRORE = 500  # FII must sell A > 500Cr AND buy B > 500Cr

  __init__(ch_client, kafka_producer):

  run_post_fii_update() -> None:  # Called by NSE hub after FII/DII 16:30 update
    - today_fii = ch_query_fii_by_stock_today()  # stock-level FII data
    - sector_fii = aggregate_by_sector(today_fii)
    - detect_rotation(sector_fii)

  aggregate_by_sector(stock_fii: list[dict]) -> dict[str, float]:
    - sector_net = defaultdict(float)
    - For each stock_row: sector_net[SECTOR_MAP[stock_row["symbol"]]] += stock_row["fii_net"]
    - Return dict of {sector: fii_net_crore}

  detect_rotation(sector_fii: dict[str, float]) -> None:
    - selling = [(s, v) for s, v in sector_fii.items() if v < -ROTATION_THRESHOLD_CRORE]
    - buying = [(s, v) for s, v in sector_fii.items() if v > ROTATION_THRESHOLD_CRORE]
    - For each (sell_sector, sell_val) in selling:
        For each (buy_sector, buy_val) in buying:
          confidence = min(100, int((abs(sell_val) + buy_val) / (2 * ROTATION_THRESHOLD_CRORE) * 55))
          emit FlowEvent(
            signal_type="SECTOR_ROTATION",
            confidence=confidence,
            tier_min=0,
            narrative=f"FII selling {sell_sector} ₹{abs(sell_val):,.0f}Cr, buying {buy_sector} ₹{buy_val:,.0f}Cr. Net rotation: ₹{(abs(sell_val)+buy_val)/2:,.0f}Cr."
          )
```

**Files to Create:**
- `services/signals/sector/__init__.py`
- `services/signals/sector/rotation_detector.py` — SECTOR_ROTATION signal with sector aggregation
- `config/sector_map.yml` — full 100-stock sector mapping (source of truth)
- `tests/signals/test_sector_rotation.py` — test rotation detected when BFSI sell=-600Cr and IT buy=+700Cr; not detected when sell=-400Cr (below threshold); test 8 sectors each with boundary values

**Acceptance Criteria:**
- [ ] `detect_rotation()` emits `SECTOR_ROTATION` when BFSI sell = -600Cr AND IT buy = +700Cr
- [ ] Does NOT emit when BFSI sell = -400Cr (below threshold)
- [ ] `aggregate_by_sector()` correctly sums all BFSI stocks into BFSI bucket
- [ ] Narrative passes advice_filter (no directional language)
- [ ] `tier_min=0` (founder-only — sector rotation is macro intelligence)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(signals): sector rotation detector — FII 8-sector aggregation + SECTOR_ROTATION signal`

---

### Phase P2 — Enrichment & AI (6 steps) ✅ Complete (2026-06-13)

#### P2.1 — Indian Context Enricher (Full Stack) ✅ Done (2026-06-13)

**Goal:** Enrich every `flow.events` signal with 14 context fields — VIX, PCR, FII net, max pain, IV rank, earnings proximity, insider activity, sector FII flow, delivery avg, YouTube mentions, bulk/block history — before it routes to delivery, making every alert self-contained and informative without requiring the subscriber to look anything up.

**Branch:** `p2/p21-indian-context-enricher`

**Technical Spec:**

`services/enrichment/indian_context.py`:
```
IndianContextEnricher:
  __init__(nse_adapter, ch_client, valkey):

  enrich(event: FlowEvent) -> EnrichedEvent:
    # All fetches run in parallel via asyncio.gather for < 100ms total enrichment
    results = await asyncio.gather(
        get_vix_and_spot(event),
        get_fii_net(event),
        get_max_pain(event),
        get_iv_rank(event),
        get_earnings_proximity(event),
        get_insider_activity(event),
        get_sector_fii_net(event),
        get_delivery_avg(event),
        get_youtube_mentions(event),
        get_bulk_block_7d(event),
        get_historical_pattern(event),
        return_exceptions=True  # never let enrichment failure block delivery
    )
    return EnrichedEvent(base=event, **merge_results(results))

  get_vix_and_spot(event) -> dict:
    - india_vix = float(valkey.get("live:vix") or 0)
    - nifty_spot = float(valkey.get("live:spot:NIFTY") or 0)
    - pcr = float(valkey.get(f"live:pcr:{event.underlying_index}") or 0)
    - Return {india_vix_at_signal: india_vix, nifty_level_at_signal: nifty_spot, pcr_at_signal: pcr}

  get_fii_net(event) -> dict:
    - fii_net = float(valkey.get(f"live:fii_net:today") or 0)
    - Return {fii_net_today: fii_net}

  get_max_pain(event) -> dict:
    - If event.expiry_date is None: return {max_pain_at_signal: None}
    - Query ClickHouse: SELECT max_pain_strike FROM flow.max_pain_history
        WHERE symbol = {event.underlying_index} AND expiry_date = {event.expiry_date}
        ORDER BY snapshot_time DESC LIMIT 1
    - Return {max_pain_at_signal: result}

  get_iv_rank(event) -> dict:
    - If event.option_type is None: return {iv_rank_at_signal: None}
    - Query flow.oi_snapshots: latest IV for ATM strike of event.underlying_index
    - Query flow.bhavcopy_daily: 52-week IV range for underlying
    - iv_rank = (current_iv - iv_52w_low) / (iv_52w_high - iv_52w_low) * 100
    - Return {iv_rank_at_signal: iv_rank}

  get_earnings_proximity(event) -> dict:
    - Only for stock F&O (not indices)
    - Query ClickHouse flow.alternative_data (source="EARNINGS_CALENDAR") for event.symbol
    - Find next earnings date, compute days remaining
    - Return {earnings_proximity_days: days or None}

  get_insider_activity(event) -> dict:
    - If event.is_index: return {insider_activity_30d: "[]"}
    - Query flow.alternative_data (source="BSE_INSIDER") WHERE symbol=event.symbol AND date >= today-30
    - Return {insider_activity_30d: json.dumps(list of {date, type, quantity, price})}

  get_sector_fii_net(event) -> dict:
    - sector = SECTOR_MAP.get(event.symbol, "UNKNOWN")
    - Query flow.fii_dii_daily (sector breakdown, if available) for today
    - Return {sector_fii_net_today: sector_fii_net or 0}

  get_delivery_avg(event) -> dict:
    - If event.is_index: return {delivery_pct_30d_avg: None}
    - Query flow.bhavcopy_daily: delivery_30d_avg for event.symbol, latest date
    - Return {delivery_pct_30d_avg: value}

  get_youtube_mentions(event) -> dict:
    - Query flow.youtube_mentions: COUNT WHERE ticker=event.symbol AND ts >= now()-7d
    - Return {youtube_mentions_7d: count}

  get_bulk_block_7d(event) -> dict:
    - Query flow.alternative_data (source IN {"NSE_BLOCK", "BSE_BULK"}) WHERE symbol=event.symbol AND date >= today-7
    - Return {bulk_block_7d: json.dumps(list of {date, type, notional_inr})}

  get_historical_pattern(event) -> dict:
    - If not event.strike or not event.expiry_date: return {}
    - Query flow.bhavcopy_daily: OI history for same strike/option_type for last N expiries
    - Return {historical_pattern: json.dumps(list of {expiry, peak_oi, current_vs_historical_pct})}

  merge_results(results: list) -> dict:
    - Unpack asyncio.gather results
    - If result is Exception: log warning, use {} for that field
    - Merge all dicts into one EnrichedEvent kwargs dict
```

`services/enrichment/consumer.py`:
```
EnrichmentConsumer:
  __init__(enricher: IndianContextEnricher, kafka_consumer, kafka_producer):
    - consumer group: "enrichment-service"
    - Input topic: flow.events
    - Output topic: flow.enriched

  run() -> None:
    - async for msg in consumer:
        event = FlowEvent(**json.loads(msg.value))
        try:
          enriched = await enricher.enrich(event)
          await producer.send("flow.enriched", json.dumps(enriched).encode())
        except Exception as e:
          log.error(f"Enrichment failed for {event.signal_type}: {e}")
          # Fall through: send unenriched event with empty context rather than drop
          await producer.send("flow.enriched", json.dumps(EnrichedEvent(base=event)).encode())
```

**Files to Create:**
- `services/enrichment/indian_context.py` — IndianContextEnricher with 14 parallel enrichment fields
- `services/enrichment/consumer.py` — Redpanda consumer bridging flow.events → flow.enriched
- `tests/enrichment/test_indian_context.py` — test each of 14 enrichment fields with mocked ClickHouse + Valkey; test exception in one field does not block others; test total enrichment time < 100ms (asyncio.gather mock)

**Acceptance Criteria:**
- [ ] `enrich()` calls all 14 sub-enrichers in parallel via `asyncio.gather`
- [ ] Exception in `get_earnings_proximity()` does not prevent delivery of remaining 13 fields
- [ ] `get_iv_rank()` returns value between 0-100 for valid IV inputs
- [ ] `get_youtube_mentions()` returns correct count from ClickHouse mock (5 mentions in last 7 days)
- [ ] `get_bulk_block_7d()` returns JSON list of deals from the last 7 days
- [ ] `get_historical_pattern()` returns None for index events (no single-strike history for NIFTY)
- [ ] `EnrichedEvent` returned has all 15 fields populated or explicitly None (no KeyError)
- [ ] Enrichment pipeline processes 1000 events/min (load test with mocked dependencies)

**Docs Triggered:** `CHANGELOG`, `ARCHITECTURE`

**Commit Template:** `feat(enrich): Indian context enricher — 14 parallel fields, VIX/PCR/FII/IV/earnings/insider`

---

#### P2.2 — Pre-Market Setup Signal Generator ✅ Done (2026-06-13)

**Goal:** Run at 08:00 IST every weekday to analyze SGX Nifty futures, previous day's PCR + max pain, overnight FII/DII, and parse ET Now morning show transcripts — producing a comprehensive pre-market brief delivered to the founder's WhatsApp before market open.

**Branch:** `p2/p22-premarket-setup`

**Technical Spec:**

`services/signals/premarket/setup_generator.py`:
```
PreMarketSetupGenerator:
  SGX_NIFTY_URL = "https://in.investing.com/indices/sgx-nifty"  # or Twelve Data futures endpoint

  __init__(nse_adapter, youtube_adapter, ch_client, valkey, whatsapp_sender, telegram_bot):

  run() -> None:  # APScheduler: 07:45 IST weekdays; output at 08:00 IST
    data = await asyncio.gather(
        fetch_sgx_nifty(),
        fetch_overnight_asia_markets(),
        fetch_prev_day_summary(),
        fetch_overnight_announcements(),
        fetch_et_now_morning_transcript(),
    )
    setup = compile_setup_report(*data)
    deliver_setup(setup)

  fetch_sgx_nifty() -> dict:
    - GET Twelve Data API (free tier): /quote?symbol=SGX:NIFTY&apikey={key}
    - Return {sgx_price, sgx_change_pct, nifty_last_close}
    - Compute: expected_gap_points = sgx_price - nifty_last_close
    - Compute: gap_type = "gap_up" if expected_gap_points > 50 else "gap_down" if < -50 else "flat"

  fetch_overnight_asia_markets() -> dict:
    - Twelve Data /quote for NIKKEI, HSNGI, KOSPI (free tier, cache 1h in Valkey)
    - Return {nikkei_pct, hangseng_pct, kospi_pct, overall_asia_sentiment: str}

  fetch_prev_day_summary() -> dict:
    - Query ClickHouse flow.max_pain_history: max_pain for latest snapshot of NIFTY
    - Query flow.fii_dii_daily: yesterday's FII/DII net
    - Query Valkey: live:pcr:NIFTY (last snapshot from previous day)
    - Return {prev_max_pain, prev_fii_net, prev_pcr, prev_vix}

  fetch_overnight_announcements() -> list[str]:
    - GET NSE corporate announcements API (NSE hidden or Bhavcopy supplement)
    - Filter: after 15:30 IST yesterday → before current time
    - Return list of announcement strings: "HDFC Q3 results: Net profit ₹11,200Cr"

  fetch_et_now_morning_transcript() -> str:
    - ETNow YouTube channel latest video uploaded after 06:00 IST today
    - If no video yet: return "No ET Now morning show transcript available"
    - Extract ticker mentions and analyst statements

  compile_setup_report(sgx, asia, prev, announcements, transcript) -> str:
    - Template (deterministic — no LLM needed for this brief):
    ---
    PRE-MARKET SETUP {date} {weekday}
    SGX Nifty: {sgx_price} ({expected_gap:+.0f} pts gap {gap_type})
    Asia: Nikkei {nikkei_pct:+.1f}% | HangSeng {hangseng_pct:+.1f}% | KOSPI {kospi_pct:+.1f}%
    Prev Close: Max Pain {prev_max_pain:.0f} | FII {prev_fii_net:+,.0f}Cr | PCR {prev_pcr:.2f} | VIX {prev_vix:.1f}
    OI Walls: 18200CE ({ce_wall_oi}L OI) | 18000PE ({pe_wall_oi}L OI)
    Announcements: {announcement_count} overnight — {top_announcement}
    ET Now: {top_ticker_mention} ({channel_sentiment})
    ---

  deliver_setup(setup_text: str) -> None:
    - await whatsapp_sender.send(setup_text[:160])  # short version
    - await telegram_bot.send_message(setup_text)   # full version with formatting
    - Store in ClickHouse flow.alternative_data (source="PREMARKET_SETUP")
```

**Files to Create:**
- `services/signals/premarket/__init__.py`
- `services/signals/premarket/setup_generator.py` — pre-market brief compilation + delivery at 08:00 IST
- `tests/signals/test_premarket_setup.py` — test compile_setup_report with mock data; test WhatsApp message ≤160 chars; test SGX gap computation; test runs at 07:45 IST (APScheduler inspection)

**Acceptance Criteria:**
- [ ] `compile_setup_report()` produces text containing all 7 required fields (SGX, Asia, MaxPain, FII, PCR, VIX, announcements)
- [ ] WhatsApp version is ≤160 characters (truncation test)
- [ ] `fetch_sgx_nifty()` correctly computes `expected_gap_points = 18150 - 18000 = +150` (unit test)
- [ ] `gap_type = "gap_up"` when expected_gap > 50, `"gap_down"` when < -50, `"flat"` otherwise
- [ ] Report text passes advice_filter (no directional language)
- [ ] APScheduler job set for exactly 07:45 IST weekdays (not weekends, not NSE holidays)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(signals): pre-market setup generator — SGX + Asia + OI walls + ET Now + 08:00 IST delivery`

---

#### P2.3 — YouTube + Telegram Intelligence Enricher ✅ Done (2026-06-13)

**Goal:** Take raw YouTube transcript mentions and Telegram channel messages from `flow.youtube_mentions` and `flow.telegram_mentions`, run NLP entity extraction and confidence scoring, attach context to matching signals, and emit standalone `YOUTUBE_SENTIMENT` and `OPERATOR_PATTERN` signals when confidence is high enough.

**Branch:** `p2/p23-yt-telegram-enricher`

**Technical Spec:**

`services/enrichment/yt_telegram_enricher.py`:
```
YTTelegramEnricher:
  YOUTUBE_CONFIDENCE_THRESHOLD = 0.7
  OPERATOR_CONFIDENCE_THRESHOLD = 0.8

  __init__(ch_client, kafka_producer):

  process_youtube_mention(mention: dict) -> None:
    - Lookup: does mention["ticker"] have an active signal in flow.events (last 60 min)?
    - If yes: add youtube_mentions_7d context to that signal's EnrichedEvent (via Valkey update)
    - If mention["confidence"] >= YOUTUBE_CONFIDENCE_THRESHOLD AND mention["channel"] in TRUSTED_CHANNELS:
        emit standalone FlowEvent(
          signal_type="YOUTUBE_SENTIMENT",
          symbol=mention["ticker"],
          confidence=int(mention["confidence"] * 100),
          tier_min=0,
          narrative=f"{mention['channel']} transcript: '{mention['text_snippet']}'. Ticker: {mention['ticker']}."
        )

  process_telegram_mention(mention: dict) -> None:
    - If mention["is_operator_pattern"] AND len(mention["tickers"]) > 0:
        confidence = 80 if multiple_channels_same_ticker_same_hour else 65
        emit FlowEvent(
          signal_type="TELEGRAM_OPERATOR",
          symbol=mention["tickers"][0],
          confidence=confidence,
          tier_min=0,
          narrative=f"Coordinated message pattern in {mention['channel']}: {len(mention['tickers'])} tickers. Possible operator activity."
        )

  TRUSTED_CHANNELS = {"ET_NOW", "ZEE_BIZ", "CNBCTV18", "BLOOMBERG_QUINT"}

  run_consumer() -> None:
    - Poll ClickHouse flow.youtube_mentions + flow.telegram_mentions every 5 minutes
    - Process new records since last_processed_id (stored in Valkey)
    - For each: route to process_youtube_mention or process_telegram_mention
```

**Files to Create:**
- `services/enrichment/yt_telegram_enricher.py` — YouTube + Telegram mention processor
- `tests/enrichment/test_yt_telegram_enricher.py` — test YOUTUBE_SENTIMENT emitted at confidence 0.75; not emitted at 0.65; test TELEGRAM_OPERATOR emitted for operator pattern match; test multi-channel boosting

**Acceptance Criteria:**
- [ ] `YOUTUBE_SENTIMENT` emitted when confidence=0.75 from trusted channel ET_NOW
- [ ] NOT emitted when confidence=0.65 (below threshold)
- [ ] NOT emitted when channel is not in TRUSTED_CHANNELS even with high confidence
- [ ] `TELEGRAM_OPERATOR` emitted when `is_operator_pattern=True` and tickers present
- [ ] Both signal narratives pass advice_filter
- [ ] `tier_min=0` for both (founder-only signals)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(enrich): YouTube + Telegram intelligence enricher — YOUTUBE_SENTIMENT + TELEGRAM_OPERATOR signals`

---

#### P2.4 — AI Narrative Engine (Ollama + Qwen2.5 / Llama3) ✅ Done (2026-06-13)

**Goal:** Generate SEBI-safe descriptive narratives for all enriched signals using Ollama running locally with Qwen2.5 14B as primary model, falling back to Llama3 8B or deterministic templates — ensuring every alert explains what happened in numbers without ever crossing the advice line.

**Branch:** `p2/p24-ai-narrative`

**Technical Spec:**

`services/enrichment/narrative.py`:
```
NarrativeEngine:
  OLLAMA_URL = "http://ollama:11434"
  PRIMARY_MODEL = "qwen2.5:14b"
  FALLBACK_MODEL = "llama3:8b"
  MAX_TOKENS = 150  # short descriptive narrative only
  TIMEOUT_SECONDS = 8.0  # if Ollama takes > 8s, use template fallback

  SYSTEM_PROMPT = """You describe Indian F&O options flow events factually.
Rules (NON-NEGOTIABLE):
1. Use Indian terminology: lots (not contracts), CE/PE (not calls/puts).
2. Format option symbols as: NIFTY 18000CE, BANKNIFTY 44000PE.
3. State ONLY what happened — OI change, price, ratio, PCR level.
4. NEVER use: bullish, bearish, target, upside, downside, buy, sell, should, will, likely, expected, predict, recommend.
5. NEVER imply direction or suitability.
6. Output: 1-3 sentences, numbers only, no opinion.
Example good output: "NIFTY 18000CE: 45.2L new OI in 15 minutes. Previous OI was 8.2L (5-day avg: 9.1L). PCR at time: 0.58. India VIX: 16.2."
"""

  DETERMINISTIC_TEMPLATES = {
    "OI_SPIKE": "{symbol} {strike}{option_type}: {oi_change_L:.1f}L new OI added. 5d avg OI: {oi_5d_avg_L:.1f}L. Ratio: {ratio:.1f}×. India VIX: {vix:.1f}. PCR: {pcr:.2f}.",
    "PCR_EXTREME": "{underlying} PCR: {pcr:.2f}. Total CE OI: {ce_oi_L:.1f}L. PE OI: {pe_oi_L:.1f}L. Session low/high: {session_range}.",
    "GEX_FLIP": "{underlying} GEX crossed zero to {gex_total:+,.0f}. Gamma flip strike: {gamma_flip_strike:.0f}. Spot: {spot:.0f}.",
    "BLOCK_DEAL": "Block deal {symbol}: {quantity:,} shares @ ₹{price:.1f}. Notional: ₹{notional_cr:.1f}Cr. {ratio:.1f}× daily average.",
    "FII_CAPITULATION": "FII net sell: ₹{fii_net:,.0f}Cr today. DII net: {dii_net:+,.0f}Cr. Nifty: {nifty:.0f}. VIX: {vix:.1f}.",
    "OI_VELOCITY": "{symbol} {strike}{option_type}: OI adding at {velocity_L:.1f}L/min. Total OI now: {total_oi_L:.1f}L. VIX: {vix:.1f}.",
    "MAX_PAIN_DIVERGENCE": "{underlying} spot {spot:.0f}, max pain {max_pain:.0f} (divergence: {div:+.0f} pts). Expiry: {dte}d. PCR: {pcr:.2f}.",
    "INDIA_VIX_SPIKE": "India VIX: {vix:.1f} (rose {delta_pct:.1f}% in 15 min). Previous: {prev_vix:.1f}. Nifty: {nifty:.0f}.",
    "DELIVERY_SPIKE": "{symbol} delivery: {delivery_pct:.1f}% (30d avg: {delivery_avg:.1f}%). Volume: {volume_M:.1f}M shares. Ratio: {ratio:.1f}×.",
    "SECTOR_ROTATION": "FII {sell_sector}: ₹{sell_net:,.0f}Cr net sell. FII {buy_sector}: ₹{buy_net:+,.0f}Cr net buy.",
    "INSIDER_BUY": "{insider_name} ({category}) bought {quantity:,} shares of {symbol} @ ₹{price:.1f}. Date: {deal_date}.",
    "EXPIRY_SETUP": "{underlying} expiry {dte}d away. Max pain: {max_pain:.0f}. Spot: {spot:.0f}. PCR: {pcr:.2f}. OI wall: {top_wall}.",
    "YOUTUBE_SENTIMENT": "{channel} transcript [{ts}]: '{text_snippet}' — ticker: {ticker}.",
    # ... templates for remaining 11 signal types
  }

  __init__():
    - aiohttp.ClientSession for Ollama API
    - advice_filter: AdviceFilter (from P0.8)

  generate(enriched: EnrichedEvent) -> str:
    - template_narrative = fill_template(enriched)  # always generate template first
    - try:
        llm_narrative = await call_ollama(enriched, self.PRIMARY_MODEL)
        If advice_filter.is_safe(llm_narrative): return llm_narrative
        Else: log "LLM generated unsafe narrative, using template"
    except (asyncio.TimeoutError, aiohttp.ClientError):
        log "Ollama unavailable, using template"
    return template_narrative  # safe fallback

  async call_ollama(enriched: EnrichedEvent, model: str) -> str:
    - prompt = build_prompt(enriched)
    - POST {OLLAMA_URL}/api/generate: {model, prompt, system=SYSTEM_PROMPT, stream=False, options: {num_predict: MAX_TOKENS}}
    - async with timeout(TIMEOUT_SECONDS): return response["response"].strip()

  fill_template(enriched: EnrichedEvent) -> str:
    - template = DETERMINISTIC_TEMPLATES.get(enriched.base.signal_type, "{signal_type} detected for {symbol}.")
    - Fill with enriched context values (safe defaults for missing fields)
    - Run through advice_filter — if blocked, strip blocked phrase and use minimal fallback
    - Return filled template string
```

**Files to Create:**
- `services/enrichment/narrative.py` — NarrativeEngine with Ollama + template fallback
- `tests/enrichment/test_narrative.py` — test template fills for all 25 signal types; test Ollama timeout triggers template fallback; test unsafe LLM narrative triggers template fallback; test all 25 filled templates pass advice_filter (parametrized)

**Acceptance Criteria:**
- [ ] All 25 signal type templates produce non-empty strings when filled with mock EnrichedEvent data
- [ ] All 25 filled templates pass `advice_filter.is_safe()` — no banned terms (parametrized CI test)
- [ ] `call_ollama()` timeout after 8s falls back to template without exception propagating
- [ ] LLM narrative containing "bullish" is rejected and template used instead
- [ ] `generate()` returns in < 8.1s even when Ollama is mocked to be slow (timeout test)
- [ ] System prompt contains exact text of all 5 SEBI rules (string assertion test)
- [ ] Narrative for OI_SPIKE matches template format: contains "L new OI", "5d avg", VIX, PCR

**Docs Triggered:** `CHANGELOG`, `DECISIONS` (ADR-0002 update: Qwen2.5 as primary model)

**Commit Template:** `feat(ai): Qwen2.5/Llama3 narrative engine + deterministic template fallback for all 25 signals`

---

#### P2.5 — Advice Filter (SEBI-Safe, Indian Terms) ✅ Done (2026-06-13)

**Goal:** Extend the advice filter CI battery to 30 adversarial Indian F&O test cases (already scaffolded in P0.8), integrate it into the narrative pipeline as a mandatory gate, and add a CI step that blocks merge if any generated narrative fails — making the SEBI compliance check automated and unbypassable.

**Branch:** `p2/p25-advice-filter-ci`

**Technical Spec:**

`services/enrichment/advice_filter.py`:
```python
# AdviceFilter class (extend from ITER-001 base + P0.8 Indian terms)
class AdviceFilter:
    BANNED_PATTERNS: list[re.Pattern] = [
        # Original US patterns (from ITER-001)
        re.compile(r'\bsmart money\b', re.IGNORECASE),
        # ... existing patterns ...

        # Indian additions (from P0.8)
        re.compile(r'\bbullish\b', re.IGNORECASE),
        re.compile(r'\bbearish\b', re.IGNORECASE),
        re.compile(r'\bupside\b', re.IGNORECASE),
        re.compile(r'\bdownside\b', re.IGNORECASE),
        re.compile(r'\btarget\s+(?:of\s+)?\d+', re.IGNORECASE),
        re.compile(r'\bbreakout\s+buy\b', re.IGNORECASE),
        re.compile(r'\bdip\s+buy(?:ing)?\b', re.IGNORECASE),
        re.compile(r'\bfresh\s+longs?\s+(?:recommended|advised)\b', re.IGNORECASE),
        re.compile(r'\b(?:buy|sell|hold|accumulate|exit|book)\s+(?:now|immediately|today)\b', re.IGNORECASE),
        re.compile(r'\bshould\s+(?:buy|sell|hold|enter|exit)\b', re.IGNORECASE),
        re.compile(r'\bI\s+(?:recommend|suggest|advise)\b', re.IGNORECASE),
        re.compile(r'\bgood\s+(?:buy|entry|opportunity)\b', re.IGNORECASE),
        re.compile(r'\bwill\s+(?:go|reach|touch|hit|cross)\b', re.IGNORECASE),
        re.compile(r'\bexpect(?:ed)?\s+to\b', re.IGNORECASE),
        re.compile(r'\bshould\s+(?:touch|reach|hit)\b', re.IGNORECASE),
        re.compile(r'\b(?:likely|probably|possibly)\s+(?:to|going)\b', re.IGNORECASE),
        re.compile(r'\boperator\s+(?:activity|buying)\b', re.IGNORECASE),
        re.compile(r'\b\d+%\s+(?:return|profit|gain|upside)\b', re.IGNORECASE),
        re.compile(r'\bmultibagger\b', re.IGNORECASE),
    ]

    def is_safe(self, text: str) -> bool:
        return not any(p.search(text) for p in self.BANNED_PATTERNS)

    def which_banned(self, text: str) -> list[str]:
        return [p.pattern for p in self.BANNED_PATTERNS if p.search(text)]
```

`ci/advice_filter_ci.py`:
```python
# Called by Gitea Actions as a required CI check
# Generates a test narrative for each signal type using template engine
# Passes each through AdviceFilter
# Fails CI (exit code 1) if any narrative fails

def main():
    filter = AdviceFilter()
    engine = NarrativeEngine()
    failed = []
    for signal_type, template in engine.DETERMINISTIC_TEMPLATES.items():
        narrative = engine.fill_template(mock_enriched_event(signal_type))
        if not filter.is_safe(narrative):
            failed.append((signal_type, narrative, filter.which_banned(narrative)))
    if failed:
        for sig, narr, banned in failed:
            print(f"FAIL: {sig}\n  Narrative: {narr}\n  Banned: {banned}")
        sys.exit(1)
    print(f"OK: All {len(engine.DETERMINISTIC_TEMPLATES)} signal narratives passed advice filter")
```

**Files to Create:**
- `services/enrichment/advice_filter.py` — AdviceFilter with all 20 Indian banned patterns + `which_banned()` helper
- `ci/advice_filter_ci.py` — CI script that generates + validates all signal type narratives
- `.gitea/workflows/advice-filter.yml` — Gitea Actions job running advice_filter_ci.py on every PR
- `tests/enrichment/test_advice_filter_india.py` — all 30 parametrized test cases from P0.8

**Acceptance Criteria:**
- [ ] All 30 parametrized test cases pass (15 PASS + 15 FAIL as expected in INDIAN_TEST_CASES)
- [ ] `ci/advice_filter_ci.py` exits 0 when all 25 template narratives are safe
- [ ] `ci/advice_filter_ci.py` exits 1 and prints failing signal type when one template contains banned term
- [ ] Gitea Actions runs `advice_filter_ci.py` on every PR and blocks merge on non-zero exit
- [ ] `AdviceFilter.which_banned("NIFTY looks bullish")` returns `[r'\bbullish\b']`

**Docs Triggered:** `CHANGELOG`, `BOUNDARIES` (confirm B-AI-1 CI integration)

**Commit Template:** `feat(compliance): advice filter — 20 Indian banned patterns + CI gate on all signal narratives`

---

#### P2.6 — Signal Scoring + Confidence Engine ✅ Done (2026-06-13)

**Goal:** Implement a reproducible confidence scoring formula that applies VIX, FII, PCR, and expiry multipliers to every base signal score — ensuring signals near expiry in high-VIX environments rank higher, and that tier gates (founder/paid/trial) can use confidence as the primary filter.

**Branch:** `p2/p26-confidence-engine`

**Technical Spec:**

`services/signals/confidence.py`:
```python
@dataclass
class ConfidenceContext:
    india_vix: float
    fii_net_today: float
    pcr: float
    days_to_expiry: int
    signal_direction: str   # "bullish", "bearish", or "neutral" — INTERNAL ONLY, not in narrative
    fii_signal_alignment: bool  # does FII direction match signal direction?
    pcr_extreme: bool           # PCR currently extreme (< 0.5 or > 1.5)?

class ConfidenceEngine:
    VIX_HIGH = 20.0
    VIX_LOW = 13.0
    EXPIRY_NEAR_DAYS = 2

    def compute(self, base_score: float, ctx: ConfidenceContext) -> float:
        """
        All multipliers compound. Final score capped at 100.
        base_score: 0-100 (signal-specific calculation)
        """
        score = base_score

        # VIX multiplier: fear amplifies all signals
        if ctx.india_vix > self.VIX_HIGH:
            score *= 1.2
        elif ctx.india_vix < self.VIX_LOW:
            score *= 0.8
        # else: no adjustment (VIX 13-20 = neutral)

        # FII multiplier: aligned institutional flow strengthens signal
        if ctx.fii_signal_alignment:
            score *= 1.15
        else:
            score *= 0.85

        # PCR multiplier: extreme PCR amplifies options signals
        if ctx.pcr_extreme:
            score *= 1.2

        # Expiry multiplier: signals near expiry have higher urgency
        if ctx.days_to_expiry <= self.EXPIRY_NEAR_DAYS:
            score *= 1.3

        return min(score, 100.0)

    def tier_min_from_confidence(self, confidence: float, signal_type: str) -> int:
        """
        Determine minimum tier from confidence + signal type.
        Founder-only signals bypass confidence tiering.
        """
        FOUNDER_ONLY_SIGNALS = {
            "OI_VELOCITY", "GEX_FLIP", "GEX_EXTREME", "INDIA_VIX_SPIKE",
            "IV_PERCENTILE_EXTREME", "SECTOR_ROTATION", "YOUTUBE_SENTIMENT",
            "TELEGRAM_OPERATOR", "POWER_HIGH", "POWER_LOW",
            "MONSOON", "PORT_TRAFFIC", "FINTECH_SENTIMENT", "TENDER_AWARD"
        }
        PAID_SIGNALS = {
            "OI_SPIKE", "PCR_EXTREME", "BLOCK_DEAL", "FII_CAPITULATION",
            "SHORT_COVER", "LONG_UNWIND", "PUT_WRITING", "CALL_WRITING",
            "DELIVERY_SPIKE", "MAX_PAIN_DIVERGENCE", "INDIA_VIX_THRESHOLD",
            "INSIDER_BUY", "EXPIRY_SETUP"
        }
        TRIAL_SIGNALS = {
            "BULK_DEAL", "FII_ACCUMULATION", "PCR_TREND"
        }

        if signal_type in FOUNDER_ONLY_SIGNALS:
            return 0  # Tier 0 = FOUNDER
        if signal_type in PAID_SIGNALS:
            return 1 if confidence >= 60 else 0  # High confidence paid signals also to founder
        if signal_type in TRIAL_SIGNALS:
            return 2 if confidence >= 80 else 1  # Very high confidence trial signals go to paid
        return 0  # Unknown signals: founder-only by default (conservative)
```

**Files to Create:**
- `services/signals/confidence.py` — ConfidenceEngine with multiplier formula + tier_min assignment
- `tests/signals/test_confidence.py` — test all multiplier combinations; verify VIX=22 + FII aligned + PCR extreme + 1 DTE → score amplified; test cap at 100; test all 25 signal types get correct tier_min for various confidence values (parametrized)

**Acceptance Criteria:**
- [ ] `compute(50.0, VIX=22, FII_aligned=True, PCR_extreme=True, DTE=1)` = `min(50 * 1.2 * 1.15 * 1.2 * 1.3, 100)` = 100.0
- [ ] `compute(50.0, VIX=11, FII_misaligned=True, PCR_normal=False, DTE=5)` = `50 * 0.8 * 0.85` = 34.0
- [ ] Score never exceeds 100.0 regardless of multiplier combination (property test, 1000 random inputs)
- [ ] `tier_min_from_confidence("OI_VELOCITY", 30)` = 0 (founder-only regardless of confidence)
- [ ] `tier_min_from_confidence("BULK_DEAL", 85)` = 2 (trial-visible at high confidence)
- [ ] `tier_min_from_confidence("OI_SPIKE", 55)` = 0 (below paid threshold of 60 → founder-only)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(signals): confidence scoring engine — VIX/FII/PCR/expiry multipliers + tier_min assignment`

---

### Phase P3 — Delivery & Billing — 3-Tier Alert Routing (6 steps)

#### P3.1 — Founder Alert Engine (WhatsApp + Personal Telegram + Desktop) ✅ Done (2026-06-13)

**Goal:** Finalize and production-harden the founder alert routing system from P0.7 by wiring it to the enriched event stream (`flow.enriched`), adding priority queuing via Valkey sorted sets, deduplication with 30-minute TTL, and Prometheus observability — making the personal command center fully operational end-to-end.

**Branch:** `p3/p31-founder-alert-engine`

**Technical Spec:**

`services/delivery/founder/priority_queue.py`:
```
FounderPriorityQueue:
  PRIORITY_SCORES = {"URGENT": 100, "HIGH": 70, "NORMAL": 40, "DIGEST": 10}
  QUEUE_KEY = "founder:alert:queue"

  __init__(valkey):

  enqueue(event: EnrichedEvent, priority: str) -> None:
    - score = PRIORITY_SCORES[priority] + time.time() / 1e12  # score for ZADD (deterministic ordering)
    - payload = json.dumps(event_to_dict(event))
    - valkey.zadd(QUEUE_KEY, {payload: score})
    - Trim queue: ZREMRANGEBYRANK(QUEUE_KEY, 0, -101)  # max 100 items in queue

  dequeue_highest() -> tuple[EnrichedEvent, str] | None:
    - result = valkey.zpopmax(QUEUE_KEY, count=1)
    - If not result: return None
    - payload, score = result[0]
    - priority = score_to_priority(score)
    - return EnrichedEvent(**json.loads(payload)), priority

  peek(n: int = 5) -> list[dict]:
    - Return top N items from ZRANGE QUEUE_KEY 0 (n-1) REV with scores
    - Used by CLI terminal's queue status display
```

`services/delivery/founder/engine.py`:
```
FounderAlertEngine:
  __init__(router: FounderAlertRouter, queue: FounderPriorityQueue, kafka_consumer):
    - Consumer group: "founder-alert-engine"
    - Input: flow.enriched (filter tier_min == 0)
    - Prometheus: Counter alerts_sent{channel, priority}, Counter alerts_deduped

  run() -> None:
    - Two concurrent tasks:
        1. consume_from_kafka(): reads flow.enriched → enqueues
        2. drain_queue(): dequeues + delivers every 1 second
    - asyncio.gather(consume_from_kafka(), drain_queue())

  consume_from_kafka() -> None:
    - async for msg in consumer (filter: event.tier_min == 0):
        enriched = EnrichedEvent(**json.loads(msg.value))
        priority = router.PRIORITY_MAP.get(enriched.base.signal_type, "NORMAL")
        queue.enqueue(enriched, priority)

  drain_queue() -> None:
    - While True:
        item = queue.dequeue_highest()
        If item: await router.route(item[0])
        await asyncio.sleep(1.0)  # 1-second drain cycle
```

**Files to Create:**
- `services/delivery/founder/priority_queue.py` — Valkey sorted-set priority queue for founder alerts
- `services/delivery/founder/engine.py` — consumer + drain loop wiring everything together
- `tests/delivery/test_founder_priority_queue.py` — test URGENT score > HIGH score (ordering); test queue trim at 100 items; test dequeue_highest returns URGENT before HIGH before NORMAL
- `tests/delivery/test_founder_engine.py` — test consume_from_kafka only enqueues tier_min=0 events; test drain_queue calls router.route; test Prometheus counters increment

**Acceptance Criteria:**
- [ ] URGENT signal is dequeued before NORMAL even if NORMAL was enqueued first (priority test)
- [ ] Queue trims to max 100 items (101st item causes oldest low-priority item to drop)
- [ ] Only `tier_min=0` events from `flow.enriched` are processed (tier_min=1 events skipped)
- [ ] Prometheus `alerts_sent{channel="telegram", priority="URGENT"}` increments on send
- [ ] Prometheus `alerts_deduped` increments when same signal arrives within 30min TTL

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(delivery): founder alert engine — Valkey priority queue + Redpanda consumer + Prometheus`

---

#### P3.2 — Email Alert Engine (Listmonk — 3 Delivery Modes) ✅ Done (2026-06-13)

**Goal:** Implement three distinct Listmonk-based email delivery modes — founder's personal daily digest (18:30 IST), paid subscriber immediate alerts (< 5 min from signal), and free trial EOD digest (6 PM with top-3 only + upgrade CTA) — using Listmonk's transactional and campaign APIs.

**Branch:** `p3/p32-email-alert-engine`

**Technical Spec:**

`services/delivery/email/listmonk_client.py`:
```
ListmonkClient:
  BASE_URL = "http://listmonk:9000"  # self-hosted Listmonk in docker-compose
  ADMIN_USER = loaded from /run/secrets/listmonk_user
  ADMIN_PASS = loaded from /run/secrets/listmonk_pass

  __init__():
    - aiohttp.ClientSession with BasicAuth(ADMIN_USER, ADMIN_PASS)

  send_transactional(subscriber_email: str, template_id: int, data: dict) -> bool:
    - POST {BASE_URL}/api/tx with {subscriber_email, template_id, data}
    - Return True on 200, False on error (log + never raise)

  create_campaign(name: str, subject: str, list_ids: list[int], template_id: int, body: str) -> int:
    - POST {BASE_URL}/api/campaigns with {name, subject, lists=list_ids, template_id, body, type="regular"}
    - Return campaign_id

  send_campaign(campaign_id: int) -> bool:
    - PUT {BASE_URL}/api/campaigns/{campaign_id}/status with {status: "running"}
    - Return True on success

  add_subscriber(email: str, name: str, list_ids: list[int], attribs: dict = {}) -> int:
    - POST {BASE_URL}/api/subscribers with {email, name, lists=list_ids, attribs, status="enabled"}
    - Return subscriber_id

  remove_from_list(subscriber_id: int, list_id: int) -> bool:
    - DELETE {BASE_URL}/api/subscribers/{subscriber_id}/lists/{list_id}
```

`services/delivery/email/founder_digest.py`:
```
FounderDigestEmailer:
  LISTMONK_LIST_ID_FOUNDER = 1  # configured in Listmonk admin
  TEMPLATE_ID_FOUNDER = 10

  __init__(listmonk: ListmonkClient, ch_client):

  run_daily() -> None:  # APScheduler: 18:30 IST weekdays
    - signals_today = ch_query_today_signals()  # all signals from flow.events today
    - fii_dii = ch_query_fii_dii_today()
    - vix_eod = get_vix_eod()  # from Valkey
    - bhavcopy_summary = get_top_movers()  # from flow.bhavcopy_daily
    - tomorrow_setup = compute_expiry_setup()  # if tomorrow is expiry day

    - body = render_founder_digest_template(signals_today, fii_dii, vix_eod, bhavcopy_summary, tomorrow_setup)
    - campaign = await listmonk.create_campaign(
        name=f"Founder Digest {date.today()}",
        subject=f"OptionPulse Digest — {date.today().strftime('%d %b')} ({len(signals_today)} signals)",
        list_ids=[LISTMONK_LIST_ID_FOUNDER],
        template_id=TEMPLATE_ID_FOUNDER,
        body=body
      )
    - await listmonk.send_campaign(campaign)

  render_founder_digest_template(signals, fii_dii, vix, movers, expiry_setup) -> str:
    - Jinja2 template: founder_digest.html
    - Sections: [Summary stats] [Best signal of day] [All signals table] [FII/DII] [VIX] [Tomorrow's setup] [Top movers]
    - Best signal: highest confidence signal from today with full enriched context
```

`services/delivery/email/paid_alert_emailer.py`:
```
PaidAlertEmailer:
  ALLOWED_SIGNAL_TYPES = {
    "OI_SPIKE", "PCR_EXTREME", "BLOCK_DEAL", "BULK_DEAL", "FII_CAPITULATION",
    "FII_ACCUMULATION", "SHORT_COVER", "LONG_UNWIND", "PUT_WRITING", "CALL_WRITING",
    "DELIVERY_SPIKE", "INSIDER_BUY", "MAX_PAIN_DIVERGENCE", "INDIA_VIX_THRESHOLD",
    "EXPIRY_SETUP"
  }
  MAX_EMAILS_PER_DAY_PER_SUBSCRIBER = 20

  __init__(listmonk: ListmonkClient, pg_client):

  process_enriched_event(enriched: EnrichedEvent) -> None:
    - If enriched.base.signal_type not in ALLOWED_SIGNAL_TYPES: return
    - If enriched.base.confidence < 60: return  # paid tier minimum confidence
    - subscribers = pg_query_paid_subscribers_matching_filter(enriched)
    - For each subscriber:
        If daily_email_count(subscriber.id) >= MAX_EMAILS_PER_DAY_PER_SUBSCRIBER: continue
        await send_paid_alert(subscriber, enriched)

  send_paid_alert(subscriber: dict, enriched: EnrichedEvent) -> None:
    - Subject = f"{enriched.base.signal_type}: {enriched.base.symbol} (Confidence: {enriched.base.confidence:.0f})"
    - Template: paid_alert.html (signal type, key numbers, context, narrative)
    - await listmonk.send_transactional(subscriber["email"], TEMPLATE_ID_PAID, enriched_to_dict(enriched))
    - Increment daily count in Valkey: INCR email:daily:{subscriber_id}:{today} EX 86400

  pg_query_paid_subscribers_matching_filter(enriched) -> list[dict]:
    - SELECT u.email, u.id, uf.instruments, uf.signal_types, uf.min_confidence
      FROM users u
      JOIN subscriptions s ON s.user_id = u.id
      JOIN user_filters uf ON uf.user_id = u.id
      WHERE u.tier = 'paid' AND s.status = 'active'
        AND (uf.instruments = '{}' OR {enriched.symbol} = ANY(uf.instruments))
        AND (uf.signal_types = '{}' OR {enriched.signal_type} = ANY(uf.signal_types))
        AND uf.min_confidence <= {enriched.confidence}
```

`services/delivery/email/trial_digest.py`:
```
TrialDigestEmailer:
  TRIAL_LIST_ID = 3
  MAX_SIGNALS_TRIAL = 3
  ALLOWED_SYMBOLS = {"NIFTY", "BANKNIFTY"}  # trial: indices only

  run_daily() -> None:  # APScheduler: 18:00 IST weekdays
    - signals = ch_query_top_signals_today(limit=3, symbols=ALLOWED_SYMBOLS)  # top 3 by confidence
    - trial_users = pg_query_active_trial_users()
    - For each user:
        If days_since_signup(user) > 7: apply_hard_gate(user)  # trial expired
        Else: send_trial_digest(user, signals)

  send_trial_digest(user: dict, signals: list) -> None:
    - body includes signals + upgrade CTA: "3 more signals were detected today — only visible to paid subscribers."
    - await listmonk.send_transactional(user["email"], TEMPLATE_ID_TRIAL, {signals, days_remaining})

  apply_hard_gate(user: dict) -> None:
    - UPDATE users SET tier='trial_expired' WHERE id={user["id"]}
    - INSERT audit_log (event_type='trial_expired', user_id=user["id"])
    - Send trial-expired email with Razorpay upgrade link
```

**Files to Create:**
- `services/delivery/email/__init__.py`
- `services/delivery/email/listmonk_client.py` — Listmonk REST API wrapper
- `services/delivery/email/founder_digest.py` — daily 18:30 IST founder digest email
- `services/delivery/email/paid_alert_emailer.py` — real-time paid subscriber signal emails (< 5 min)
- `services/delivery/email/trial_digest.py` — daily 18:00 IST trial digest + hard gate enforcement
- `templates/email/founder_digest.html` — Jinja2 template for founder daily email
- `templates/email/paid_alert.html` — Jinja2 template for paid signal alerts
- `templates/email/trial_digest.html` — Jinja2 template for trial digest + upgrade CTA
- `tests/delivery/test_listmonk_client.py` — mock aiohttp; test send_transactional, create_campaign, add_subscriber
- `tests/delivery/test_paid_alert_emailer.py` — test signal type filter; test confidence < 60 skipped; test daily cap at 20 emails (Valkey mock); test user_filters matching

**Acceptance Criteria:**
- [ ] `ListmonkClient.send_transactional()` calls Listmonk POST `/api/tx` with correct auth and body
- [ ] `PaidAlertEmailer.process_enriched_event()` skips `YOUTUBE_SENTIMENT` (not in ALLOWED_SIGNAL_TYPES)
- [ ] `PaidAlertEmailer` skips signal with confidence=55 (below 60 threshold)
- [ ] 21st email for same subscriber on same day is skipped (daily cap test, Valkey mock)
- [ ] `TrialDigestEmailer.apply_hard_gate()` called for user with trial_started_at 8 days ago
- [ ] Trial digest includes upgrade CTA text (template assertion)
- [ ] Founder digest includes sections for FII/DII, VIX, and tomorrow's expiry setup
- [ ] All emails rendered through advice_filter pass SEBI gate before send

**Docs Triggered:** `CHANGELOG`, `ARCHITECTURE`

**Commit Template:** `feat(delivery): Listmonk email engine — founder digest + paid alerts + trial digest + hard gate`

---

#### P3.3 — Telegram Channel Manager (Public + Paid) ✅ Done (2026-06-14)

**Goal:** Run two separate Telegram channels — a public channel posting 1 pre-market setup signal per day as a traffic funnel, and a paid subscriber channel where a bot manages access (add/remove) based on Razorpay subscription status and delivers filtered real-time alerts.

**Branch:** `p3/p33-telegram-channel-manager`

**Technical Spec:**

`services/delivery/telegram/channel_manager.py`:
```
TelegramChannelManager:
  # Two channels: public (free trial funnel) and paid (subscriber access)
  # Bot manages paid channel invite links and subscriber removal

  __init__(bot_token_path, public_channel_id_path, paid_channel_id_path):
    - Load all IDs from /run/secrets/
    - telegram.Bot(token=loaded_token)

  post_to_public_channel(signal: EnrichedEvent) -> None:
    - Only post EXPIRY_SETUP or top-1 daily signal (confidence > 75)
    - Once per day maximum (check Valkey: public:channel:posted_today)
    - Format: 3-line message + upgrade link
    - await bot.send_message(
        chat_id=public_channel_id,
        text=format_public_message(signal),
        parse_mode="Markdown"
      )
    - Valkey.set("public:channel:posted_today", "1", EX=86400)

  format_public_message(signal: EnrichedEvent) -> str:
    - Line 1: signal type emoji + symbol + key number
    - Line 2: "Full context available for paid subscribers."
    - Line 3: "[Get real-time alerts →](https://optionpulse.in/upgrade)"
    - Max 3 lines, no narrative (drives curiosity + upgrade)

  add_subscriber_to_paid_channel(user_email: str) -> str:
    - Generate single-use invite link: await bot.create_chat_invite_link(
        chat_id=paid_channel_id,
        member_limit=1,
        expire_date=int(time.time()) + 86400  # 24h to join
      )
    - Store invite link in Postgres subscriptions.telegram_invite (for resend)
    - Return invite link URL

  remove_subscriber_from_paid_channel(telegram_user_id: int) -> None:
    - await bot.ban_chat_member(chat_id=paid_channel_id, user_id=telegram_user_id)
    - await bot.unban_chat_member(chat_id=paid_channel_id, user_id=telegram_user_id)  # ban then unban = remove without permanent ban

  post_to_paid_channel(signal: EnrichedEvent) -> None:
    - Format: 3-line rich message
    - Line 1: {signal_emoji} {signal_type} | {symbol} | Confidence: {confidence:.0f}
    - Line 2: {key_numbers} | VIX: {vix:.1f} | PCR: {pcr:.2f} | DTE: {dte}d
    - Line 3: {narrative[:120]}...
    - await bot.send_message(chat_id=paid_channel_id, text=message, parse_mode="Markdown")
```

`services/delivery/telegram/signal_emojis.py`:
```python
SIGNAL_EMOJIS = {
    "OI_SPIKE": "📈", "OI_VELOCITY": "⚡", "OI_DRAIN": "📉",
    "PCR_EXTREME": "⚠️", "PCR_TREND": "📊",
    "BLOCK_DEAL": "💰", "BULK_DEAL": "🔔",
    "GEX_FLIP": "🔄", "GEX_EXTREME": "🎯",
    "MAX_PAIN_DIVERGENCE": "🧲",
    "INDIA_VIX_SPIKE": "🌪️", "INDIA_VIX_THRESHOLD": "🔥",
    "IV_PERCENTILE_EXTREME": "📐",
    "PUT_WRITING": "🛡️", "CALL_WRITING": "🚧",
    "SHORT_COVER": "📈", "LONG_UNWIND": "🏃",
    "FII_CAPITULATION": "🏦", "FII_ACCUMULATION": "💎",
    "INSIDER_BUY": "👔", "DELIVERY_SPIKE": "📦",
    "SECTOR_ROTATION": "🔀", "EXPIRY_SETUP": "⏰",
    "YOUTUBE_SENTIMENT": "🎬", "TELEGRAM_OPERATOR": "📢",
}
```

`services/delivery/telegram/consumer.py`:
```
TelegramDeliveryConsumer:
  PAID_SIGNAL_TYPES = same as PaidAlertEmailer.ALLOWED_SIGNAL_TYPES

  __init__(manager: TelegramChannelManager, kafka_consumer):
    - Consumer group: "telegram-delivery"
    - Input: flow.enriched

  run() -> None:
    - async for msg in consumer:
        enriched = EnrichedEvent(**json.loads(msg.value))
        If enriched.base.tier_min == 1 AND enriched.base.signal_type in PAID_SIGNAL_TYPES:
          await manager.post_to_paid_channel(enriched)
```

**Files to Create:**
- `services/delivery/telegram/__init__.py`
- `services/delivery/telegram/channel_manager.py` — public + paid channel management
- `services/delivery/telegram/signal_emojis.py` — emoji map for all 25 signal types
- `services/delivery/telegram/consumer.py` — Redpanda consumer → paid channel poster
- `tests/delivery/test_telegram_channel_manager.py` — mock python-telegram-bot; test public channel post once per day (Valkey); test paid channel invite link generation; test remove subscriber ban+unban sequence; test format_public_message ≤ 3 lines

**Acceptance Criteria:**
- [ ] `post_to_public_channel()` only posts once per day (second call on same day skipped via Valkey)
- [ ] `format_public_message()` produces exactly 3 lines with upgrade URL
- [ ] `add_subscriber_to_paid_channel()` calls `create_chat_invite_link` with `member_limit=1` and 24h expiry
- [ ] `remove_subscriber_from_paid_channel()` calls ban then unban (soft removal)
- [ ] All 25 signal types have an entry in SIGNAL_EMOJIS (completeness assertion)
- [ ] Paid channel consumer skips `YOUTUBE_SENTIMENT` (not in PAID_SIGNAL_TYPES)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(delivery): Telegram channel manager — public funnel + paid access control + signal emojis`

---

#### P3.4 — Billing — Razorpay + Subscription Management ✅ Done (2026-06-14)

**Goal:** Implement Razorpay Subscriptions API integration with webhook handlers for payment capture and subscription failure, expose a `/subscribe` flow, manage subscriber lifecycle (activate, grace period, suspend, offboard), and maintain audit trail in append-only `audit_log`.

**Branch:** `p3/p34-razorpay-billing`

**Technical Spec:**

`services/api/billing/razorpay.py`:
```
RazorpayBillingService:
  PLANS = {
    "monthly":   {"amount_paise": 49900,  "period": "monthly",   "interval": 1},
    "quarterly": {"amount_paise": 129900, "period": "monthly",   "interval": 3},
    "annual":    {"amount_paise": 479900, "period": "yearly",    "interval": 1},
  }
  GRACE_PERIOD_DAYS = 3

  __init__(api_key_path, api_secret_path, webhook_secret_path):
    - Load from /run/secrets/razorpay_{key,secret,webhook_secret}
    - razorpay.Client(auth=(api_key, api_secret))
    - webhook_secret: str (for HMAC signature verification)

  create_subscription_plan(plan_name: str) -> str:
    - If plan already exists in Razorpay: return existing plan_id
    - plan = client.plan.create({
        "period": PLANS[plan_name]["period"],
        "interval": PLANS[plan_name]["interval"],
        "item": {
          "name": f"OptionPulse {plan_name.title()}",
          "amount": PLANS[plan_name]["amount_paise"],
          "currency": "INR",
          "description": f"OptionPulse {plan_name} subscription"
        }
      })
    - Return plan["id"]

  create_subscription(user_id: int, plan_name: str) -> dict:
    - plan_id = create_subscription_plan(plan_name)
    - sub = client.subscription.create({
        "plan_id": plan_id,
        "total_count": 12 if plan_name == "monthly" else 4 if plan_name == "quarterly" else 1,
        "quantity": 1,
        "notify_info": {"notify_phone": None, "notify_email": user_email}
      })
    - INSERT INTO subscriptions (user_id, plan, status='pending', razorpay_sub_id=sub["id"], ...)
    - Return {"subscription_id": sub["id"], "payment_link": sub["short_url"]}

  handle_webhook(payload: bytes, signature: str) -> None:
    - Verify HMAC: hmac.new(webhook_secret, payload, sha256).hexdigest() == signature
    - If invalid: raise 401
    - event = json.loads(payload)
    - Route: {
        "payment.captured": on_payment_captured,
        "subscription.charged.failed": on_charge_failed,
        "subscription.cancelled": on_subscription_cancelled,
        "subscription.completed": on_subscription_completed,
      }[event["event"]](event)

  on_payment_captured(event: dict) -> None:
    - sub_id = event["payload"]["payment"]["entity"]["subscription_id"]
    - sub = pg_query_subscription_by_razorpay_id(sub_id)
    - UPDATE subscriptions SET status='active', next_billing_date=...
    - UPDATE users SET tier='paid'
    - INSERT audit_log (event_type='subscription_activated', user_id=sub.user_id)
    - Add to Telegram paid channel: await telegram_manager.add_subscriber_to_paid_channel(sub.user_email)
    - Send welcome email via Listmonk

  on_charge_failed(event: dict) -> None:
    - sub_id = event["payload"]["subscription"]["entity"]["id"]
    - sub = pg_query_subscription_by_razorpay_id(sub_id)
    - If sub.status == 'active':
        UPDATE subscriptions SET status='grace_period'
        Schedule: suspend_after_grace_period(sub_id, days=GRACE_PERIOD_DAYS)
        Send email: "Payment failed — 3 days to update payment method"
    - INSERT audit_log (event_type='charge_failed', user_id=sub.user_id)

  on_subscription_cancelled(event: dict) -> None:
    - sub_id = event["payload"]["subscription"]["entity"]["id"]
    - UPDATE subscriptions SET status='cancelled', cancelled_at=now()
    - UPDATE users SET tier='trial'  # downgrade tier
    - await telegram_manager.remove_subscriber_from_paid_channel(telegram_user_id)
    - INSERT audit_log (event_type='subscription_cancelled', ...)
    - Send offboarding email
```

`services/api/routers/billing.py`:
```python
# FastAPI router for billing endpoints
@router.post("/subscribe/{plan_name}")
async def create_subscription(plan_name: str, current_user = Depends(get_current_user)):
    result = await billing_service.create_subscription(current_user.id, plan_name)
    return {"payment_link": result["payment_link"], "subscription_id": result["subscription_id"]}

@router.post("/webhooks/razorpay")
async def razorpay_webhook(request: Request, x_razorpay_signature: str = Header(None)):
    payload = await request.body()
    await billing_service.handle_webhook(payload, x_razorpay_signature)
    return {"status": "ok"}

@router.get("/subscription/status")
async def get_subscription_status(current_user = Depends(get_current_user)):
    sub = pg_query_active_subscription(current_user.id)
    return {"tier": current_user.tier, "status": sub.status if sub else None, "next_billing": sub.next_billing_date if sub else None}
```

**Files to Create:**
- `services/api/billing/__init__.py`
- `services/api/billing/razorpay.py` — RazorpayBillingService with all lifecycle handlers
- `services/api/routers/billing.py` — FastAPI routes: /subscribe, /webhooks/razorpay, /subscription/status
- `tests/billing/test_razorpay.py` — test webhook HMAC verification; test on_payment_captured activates tier; test on_charge_failed sets grace_period; test on_subscription_cancelled downgrades tier; test audit_log append-only (UPDATE rejected)
- `tests/billing/test_billing_router.py` — test /subscribe returns payment_link; test /webhooks/razorpay rejects invalid signature

**Acceptance Criteria:**
- [ ] `handle_webhook()` raises 401 when HMAC signature is invalid (security test)
- [ ] `on_payment_captured()` sets `users.tier='paid'` and inserts into `audit_log` (not updates)
- [ ] `on_charge_failed()` sets `subscriptions.status='grace_period'` (not 'cancelled')
- [ ] `on_subscription_cancelled()` downgrades `users.tier='trial'` and removes from Telegram
- [ ] `audit_log` rows: only INSERT permitted (UPDATE on audit_log raises exception — trigger test)
- [ ] `/webhooks/razorpay` returns 200 for valid signature, 401 for invalid (router test)
- [ ] `create_subscription()` returns payment_link URL containing `razorpay.com` (mock Razorpay client)

**Docs Triggered:** `CHANGELOG`, `DECISIONS` (ADR-0003 update: Razorpay lifecycle events)

**Commit Template:** `feat(billing): Razorpay subscription lifecycle — create + webhooks + tier management + audit log`

---

#### P3.5 — Three-Tier User Management + Gating ✅ Done (2026-06-14)

**Goal:** Implement the complete access layer that classifies every user as founder/paid/trial and gates signal delivery, API access, and data timeliness accordingly — enforcing B-CMP-3 at the application boundary and recording every tier change in the append-only audit log.

**Branch:** `p3/p35-three-tier-gating`

**Technical Spec:**

`services/api/auth/tier_guard.py`:
```python
class TierGuard:
    FOUNDER_USER_IDS: set[int] = {1}  # hardcoded founder IDs — never billed, full access

    def __init__(self, pg_client):
        self.pg = pg_client

    def get_user_tier(self, user_id: int) -> str:
        """Returns 'founder', 'paid', 'trial', or 'trial_expired'"""
        if user_id in self.FOUNDER_USER_IDS:
            return "founder"
        user = self.pg.query_one("SELECT tier, trial_expires_at FROM users WHERE id = $1", user_id)
        if user["tier"] == "paid":
            sub = self.pg.query_one("SELECT status FROM subscriptions WHERE user_id=$1 AND status='active'", user_id)
            return "paid" if sub else "trial"  # subscription lapsed → downgrade
        if user["tier"] == "trial":
            if user["trial_expires_at"] and user["trial_expires_at"] < datetime.now():
                return "trial_expired"
            return "trial"
        return user["tier"]

    def can_access_signal(self, user_id: int, signal: FlowEvent) -> bool:
        tier = self.get_user_tier(user_id)
        if tier == "founder": return True
        if tier == "paid":
            return (signal.tier_min <= 1
                    and signal.confidence >= 60
                    and signal.signal_type in PaidAlertEmailer.ALLOWED_SIGNAL_TYPES)
        if tier == "trial":
            return (signal.tier_min <= 2
                    and signal.confidence >= 80
                    and signal.signal_type in {"OI_SPIKE", "PCR_EXTREME", "FII_CAPITULATION", "BULK_DEAL"}
                    and signal.underlying_index in {"NIFTY", "BANKNIFTY"})
        return False  # trial_expired

    def require_tier(self, min_tier: str):
        """FastAPI dependency for route-level gating"""
        TIER_ORDER = {"founder": 0, "paid": 1, "trial": 2, "trial_expired": 3}
        def dependency(current_user = Depends(get_current_user)):
            user_tier = self.get_user_tier(current_user.id)
            if TIER_ORDER.get(user_tier, 99) > TIER_ORDER.get(min_tier, 0):
                raise HTTPException(status_code=403, detail=f"Requires {min_tier} tier")
            return current_user
        return dependency

class TierChangeAuditor:
    def record_tier_change(self, user_id: int, old_tier: str, new_tier: str, reason: str) -> None:
        # append-only — INSERT only, never UPDATE (B-CMP-2)
        self.pg.execute(
            "INSERT INTO audit_log (user_id, event_type, old_value, new_value, reason, created_at) VALUES ($1, 'tier_change', $2, $3, $4, now())",
            user_id, old_tier, new_tier, reason
        )
```

`services/api/routers/signals.py`:
```python
@router.get("/api/v1/signals/live")
async def get_live_signals(
    current_user = Depends(tier_guard.require_tier("paid")),
    limit: int = 20
):
    """Returns latest signals filtered by user's tier and filters."""
    tier = tier_guard.get_user_tier(current_user.id)
    signals = ch_query_recent_signals(limit=limit, tier=tier)
    return {"signals": [s for s in signals if tier_guard.can_access_signal(current_user.id, s)]}

@router.get("/api/v1/signals/eod")
async def get_eod_signals(current_user = Depends(tier_guard.require_tier("trial"))):
    """EOD signals — available to trial users (Nifty + BankNifty only)."""
    signals = ch_query_eod_signals(symbols=["NIFTY", "BANKNIFTY"], top_n=3)
    return {"signals": signals}
```

**Files to Create:**
- `services/api/auth/tier_guard.py` — TierGuard + TierChangeAuditor
- `services/api/routers/signals.py` — /signals/live (paid gate) + /signals/eod (trial gate)
- `tests/api/test_tier_guard.py` — test founder ID always returns 'founder'; test trial_expired when trial_expires_at in past; test can_access_signal for all 25 signal types × 3 tiers; test require_tier raises 403 for insufficient tier
- `tests/api/test_signals_router.py` — test /signals/live returns 403 for trial user; test /signals/eod returns only NIFTY/BANKNIFTY signals for trial

**Acceptance Criteria:**
- [ ] `get_user_tier(user_id=1)` returns "founder" regardless of database tier value
- [ ] `get_user_tier()` returns "trial_expired" when `trial_expires_at` is 8 days ago
- [ ] `get_user_tier()` returns "trial" when subscription row exists but status='cancelled'
- [ ] `can_access_signal(tier="trial", signal=YOUTUBE_SENTIMENT)` returns False
- [ ] `can_access_signal(tier="paid", signal=OI_SPIKE, confidence=55)` returns False (below 60)
- [ ] `require_tier("paid")` raises HTTP 403 for trial user
- [ ] `TierChangeAuditor.record_tier_change()` does INSERT (not UPDATE) to audit_log
- [ ] `/api/v1/signals/eod` returns only NIFTY/BANKNIFTY symbols for trial user (router test)

**Docs Triggered:** `CHANGELOG`, `BOUNDARIES` (B-CMP-3 implementation verification)

**Commit Template:** `feat(auth): three-tier user gating — founder/paid/trial access layer + tier change audit log`

---

#### P3.6 — Auth (Authentik) + API Key Management ✅ Done (2026-06-14)

**Goal:** Add API key generation for paid subscribers who want programmatic access (Whale sub-tier), implement rate limiting per tier using Valkey, and wire all authenticated routes through Authentik's existing session management — establishing the complete auth boundary before public launch.

**Branch:** `p3/p36-auth-api-keys`

**Technical Spec:**

`services/api/auth/api_keys.py`:
```python
class APIKeyManager:
    RATE_LIMITS = {
        "founder": None,      # unlimited
        "paid": 60,           # 60 req/min
        "trial": 10,          # 10 req/min
    }

    def __init__(self, pg_client, valkey):
        self.pg = pg_client
        self.valkey = valkey

    def generate_api_key(self, user_id: int, tier: str) -> str:
        """Generate and store a new API key. Returns the plaintext key (shown once)."""
        raw_key = secrets.token_urlsafe(32)          # 32 bytes = 256 bits entropy
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        self.pg.execute(
            "INSERT INTO api_keys (key_hash, user_id, tier, created_at) VALUES ($1, $2, $3, now())",
            key_hash, user_id, tier
        )
        return raw_key  # plaintext shown once at creation — never stored

    def verify_api_key(self, raw_key: str) -> dict | None:
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        row = self.pg.query_one(
            "SELECT id, user_id, tier, is_active FROM api_keys WHERE key_hash = $1", key_hash
        )
        if row is None or not row["is_active"]: return None
        self.pg.execute(
            "UPDATE api_keys SET last_used_at=now(), request_count=request_count+1 WHERE id=$1", row["id"]
        )
        return row

    def check_rate_limit(self, user_id: int, tier: str) -> bool:
        """Returns True if request allowed, False if rate limited."""
        limit = self.RATE_LIMITS.get(tier)
        if limit is None: return True  # founder = unlimited
        key = f"ratelimit:api:{user_id}:{int(time.time() // 60)}"  # per-minute window
        count = self.valkey.incr(key)
        if count == 1: self.valkey.expire(key, 60)  # set TTL on first request of window
        return count <= limit

    def revoke_api_key(self, key_id: int, user_id: int) -> bool:
        result = self.pg.execute(
            "UPDATE api_keys SET is_active=false WHERE id=$1 AND user_id=$2", key_id, user_id
        )
        return result.rowcount == 1
```

`services/api/dependencies.py`:
```python
async def get_current_user_from_api_key(
    x_api_key: str = Header(None),
    api_key_manager: APIKeyManager = Depends(get_api_key_manager)
) -> dict:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="X-Api-Key header required")
    row = api_key_manager.verify_api_key(x_api_key)
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid or revoked API key")
    if not api_key_manager.check_rate_limit(row["user_id"], row["tier"]):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    return row

async def get_current_user(
    session_user = Depends(get_authentik_session_user),
    api_key_user = Depends(get_current_user_from_api_key),
) -> dict:
    # Prefer session auth (browser); fall back to API key auth (programmatic)
    return session_user or api_key_user
```

`services/api/routers/api_keys.py`:
```python
@router.post("/api/v1/keys")
async def create_api_key(current_user = Depends(tier_guard.require_tier("paid"))):
    """Create new API key. Key shown once — not retrievable."""
    existing = pg.count("SELECT COUNT(*) FROM api_keys WHERE user_id=$1 AND is_active=true", current_user["id"])
    if existing >= 3:
        raise HTTPException(400, "Maximum 3 active API keys per user")
    raw_key = api_key_manager.generate_api_key(current_user["id"], current_user["tier"])
    return {"api_key": raw_key, "warning": "Save this key — it cannot be shown again"}

@router.delete("/api/v1/keys/{key_id}")
async def revoke_api_key(key_id: int, current_user = Depends(get_current_user)):
    success = api_key_manager.revoke_api_key(key_id, current_user["id"])
    if not success:
        raise HTTPException(404, "Key not found")
    return {"revoked": True}
```

**Files to Create:**
- `services/api/auth/api_keys.py` — APIKeyManager: generate, verify, rate-limit, revoke
- `services/api/dependencies.py` — FastAPI dependency combining Authentik session + API key auth
- `services/api/routers/api_keys.py` — /api/v1/keys POST + DELETE endpoints
- `tests/api/test_api_keys.py` — test generate_api_key stores hash not plaintext; test verify returns None for wrong key; test rate_limit blocks at 61st request for paid (Valkey mock); test revoke sets is_active=false; test max 3 keys per user

**Acceptance Criteria:**
- [ ] `generate_api_key()` never stores plaintext — only SHA-256 hash in database
- [ ] `verify_api_key("wrong_key")` returns None without exception
- [ ] `check_rate_limit(tier="paid")` returns True for requests 1-60, False for request 61 in same minute
- [ ] `check_rate_limit(tier="founder")` always returns True (unlimited)
- [ ] `POST /api/v1/keys` returns 400 when user already has 3 active keys
- [ ] `DELETE /api/v1/keys/{id}` returns 404 when key_id belongs to different user
- [ ] `get_current_user()` prefers session auth over API key when both are present

**Docs Triggered:** `CHANGELOG`, `ARCHITECTURE`

**Commit Template:** `feat(auth): API key management — SHA-256 storage + per-tier rate limiting + Valkey sliding window`

---

### Phase FOUNDER — Personal Terminal + Backtest (3 steps)

#### FOUNDER.1 — Live CLI Dashboard (Rich Library) ✅ Done (2026-06-14)

**Goal:** Complete and production-harden the Rich terminal dashboard from P0.6 by adding the expiry countdown, GEX level indicator, live Redpanda consumer for sub-second signal updates, and all keyboard shortcuts — making it the founder's primary real-time market interface.

**Branch:** `founder/f01-cli-dashboard-complete`

**Technical Spec:**

`services/terminal/dashboard.py` (extend from P0.6):
```
FounderDashboard additions:
  render_gex_indicator() -> Panel:
    - Latest GEX total from Valkey gex:total:{NIFTY}
    - Gamma flip level from Valkey gex:flip:{NIFTY}
    - Color: positive GEX = green (suppressed vol), negative = red (explosive)
    - Format: "GEX: {gex_total:+,.0f} | Flip: {flip:.0f}"

  render_expiry_countdown() -> str:
    - Time until next BankNifty expiry (next Thursday) in IST
    - Format: "Expiry: {days}d {hours}h {mins}m"
    - Color: green if > 3d, yellow if 1-3d, red if < 24h

  live_redpanda_panel() -> None:
    - AIOKafkaConsumer("flow.enriched", group="founder-terminal-live")
    - As each message arrives: prepend to signal feed, trim to last 20
    - Update Rich Live without full re-render (live.update with refresh=True)

  keyboard_shortcuts:
    q: graceful shutdown (close Kafka consumer, Valkey client)
    r: force immediate refresh of all panels
    s: toggle full-screen signal history (last 50 with pagination)
    n: cycle primary symbol: NIFTY → BANKNIFTY → FINNIFTY → MIDCPNIFTY → NIFTY
    b: show backtest summary panel (last 30 days per signal type — from FOUNDER.2)
    g: toggle GEX heatmap view (show per-strike GEX contribution)
    f: filter signal feed by type (prompt: enter signal type or ALL)
    ?: show keyboard shortcut help panel
```

**Files to Create:**
- `services/terminal/dashboard.py` (extend) — GEX indicator, expiry countdown, live Redpanda, all shortcuts
- `tests/terminal/test_dashboard_complete.py` — test render_gex_indicator green/red based on sign; test expiry countdown color coding; test keyboard 'n' cycles symbol correctly; test live consumer prepends to feed

**Acceptance Criteria:**
- [ ] `render_gex_indicator()` returns green panel for positive GEX, red for negative
- [ ] `render_expiry_countdown()` returns red color when < 24h to expiry (freezegun test)
- [ ] Pressing 'n' cycles symbol from NIFTY → BANKNIFTY → FINNIFTY → MIDCPNIFTY → NIFTY
- [ ] Live Redpanda consumer updates signal feed without full panel re-render (Mock Live test)
- [ ] `python -m services.terminal` starts and renders all 5 panels in Docker with mocked data sources

**Docs Triggered:** `CHANGELOG`, `MEMORY`

**Commit Template:** `feat(terminal): CLI dashboard complete — GEX panel + expiry countdown + live Redpanda + all shortcuts`

---

#### FOUNDER.2 — Personal Backtest Engine ✅ Done (2026-06-15)

**Goal:** Build a CLI backtest tool that replays any historical date using 5 years of Bhavcopy data + stored option chain snapshots, applies all 25 signal classifiers, and produces a per-signal-type accuracy report — giving the founder empirical evidence of which signals actually lead price moves.

**Branch:** `founder/f02-backtest-engine`

**Technical Spec:**

`services/backtest/engine.py`:
```
BacktestEngine:
  __init__(ch_client):
    - ch_client: ClickHouse client for historical data queries

  run(date: date, signal_types: list[str] | None = None) -> BacktestReport:
    - Load OI snapshots for date from flow.oi_snapshots (or reconstruct from Bhavcopy)
    - Load Bhavcopy data for date from flow.bhavcopy_daily
    - Replay: step through each 3-minute snapshot in chronological order
    - Apply classifier logic (Python port of Rust signals — deterministic, no I/O)
    - For each signal fired: record signal time, symbol, signal_type, strike, option_type
    - Compute P&L attribution:
        price_at_signal = underlying spot price at signal time
        price_15min = underlying spot 15 min after signal
        price_30min = underlying spot 30 min after signal
        price_eod = close price at 15:30
        pct_move_15min = (price_15min - price_at_signal) / price_at_signal * 100
    - Return BacktestReport

  compute_accuracy_table(signals: list[dict]) -> pd.DataFrame:
    - Group by signal_type
    - For each: count, avg_confidence, avg_pct_move_15min, avg_pct_move_30min, hit_rate_positive
    - hit_rate_positive: pct of signals where 15-min move was in the "expected" direction
    # Note: "expected direction" is INTERNAL tracking only — NOT in any output narrative (SEBI)

  cli_interface():
    # CLI: python -m services.backtest --date 2024-01-08 --signal OI_SPIKE
    # python -m services.backtest --date-range 2024-01-01 2024-03-31
    # Output: rich table printed to terminal
```

`services/backtest/report.py`:
```
BacktestReport:
  @dataclass
  date: date
  signals_fired: list[dict]
  accuracy_table: pd.DataFrame
  summary_stats: dict

  def print_rich(self) -> None:
    - rich.table.Table: Signal Type | Count | Avg Conf | 15m Move% | 30m Move% | Hit Rate
    - Title: f"Backtest {self.date} — {len(self.signals_fired)} signals"
    - Sort by hit_rate descending
```

**Files to Create:**
- `services/backtest/__init__.py`
- `services/backtest/engine.py` — BacktestEngine: replay snapshots, apply signals, compute P&L attribution
- `services/backtest/report.py` — BacktestReport dataclass + Rich table printer
- `services/backtest/__main__.py` — CLI entry point with argparse
- `tests/backtest/test_backtest_engine.py` — test with 10-snapshot fixture; verify OI_SPIKE fires at correct snapshot; verify accuracy_table has correct hit_rate calculation

**Acceptance Criteria:**
- [ ] `run(date=2024-01-08, signal_types=["OI_SPIKE"])` processes all 25 3-minute snapshots for that date
- [ ] `compute_accuracy_table()` returns DataFrame with all signal types that fired (may be empty for some)
- [ ] `python -m services.backtest --date 2024-01-08` prints Rich table without error (integration test with ClickHouse mock)
- [ ] Accuracy table does not contain any directional language ("bullish", "bearish") in output — passes advice_filter on all string fields
- [ ] Engine handles missing option chain data gracefully (partial snapshot → skip that interval)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(backtest): personal backtest engine — 25-signal replay + per-type accuracy table + CLI`

---

#### FOUNDER.3 — Pre-Market Daily Brief Automation ✅ Done (2026-06-15)

**Goal:** Automate the full pre-market brief production pipeline end-to-end: fetch SGX + Asia + RBI + ET Now at 07:45 IST, compile the setup report at 08:00 IST, and deliver to WhatsApp + Telegram simultaneously — so the founder receives actionable market context before the open without manual effort.

**Branch:** `founder/f03-premarket-automation`

**Technical Spec:**

`services/signals/premarket/automation.py`:
```
PreMarketAutomation:
  # Extends PreMarketSetupGenerator from P2.2 with production hardening

  __init__(setup_generator: PreMarketSetupGenerator, whatsapp, telegram_bot, ch_client):

  run_automation() -> None:  # APScheduler: 07:45 IST weekdays
    # Parallel fetch at 07:45
    try:
      data = await asyncio.wait_for(
        asyncio.gather(
          setup_generator.fetch_sgx_nifty(),
          setup_generator.fetch_overnight_asia_markets(),
          setup_generator.fetch_prev_day_summary(),
          setup_generator.fetch_overnight_announcements(),
          setup_generator.fetch_et_now_morning_transcript(),
          return_exceptions=True
        ),
        timeout=60.0  # abort if any source takes > 60s total
      )
    except asyncio.TimeoutError:
      data = [DEFAULT_SGX, DEFAULT_ASIA, ...]  # safe defaults if sources fail

    # Compile at 07:58 IST target
    setup_text = setup_generator.compile_setup_report(*data)

    # Store in ClickHouse
    ch_client.insert("flow.alternative_data", [{
      "date": date.today(), "source": "PREMARKET_SETUP",
      "metric_name": "setup_brief", "metric_value": 0, "metadata": setup_text
    }])

    # Deliver at 08:00 IST
    await asyncio.gather(
      whatsapp.send(setup_text[:160]),
      telegram_bot.send_message(setup_text),
    )
    log.info(f"Pre-market brief delivered at {datetime.now(IST)}")

  schedule_jobs(scheduler: AsyncIOScheduler) -> None:
    scheduler.add_job(
      self.run_automation,
      trigger=CronTrigger(hour=7, minute=45, day_of_week="mon-fri", timezone=IST),
      id="premarket_automation",
      misfire_grace_time=300  # run up to 5 min late if system was down
    )
```

**Files to Create:**
- `services/signals/premarket/automation.py` — production-grade pre-market automation with timeouts + defaults
- `tests/signals/test_premarket_automation.py` — test 60s timeout handled gracefully with defaults; test delivery to WhatsApp + Telegram called at expected time (freezegun); test setup stored in ClickHouse

**Acceptance Criteria:**
- [ ] `run_automation()` completes even when all 5 data sources mock-raise exceptions (safe defaults used)
- [ ] `run_automation()` aborts parallel fetch after 60s (asyncio.wait_for test)
- [ ] WhatsApp message is ≤160 chars (enforced by setup text[:160])
- [ ] Both WhatsApp and Telegram delivery called (asyncio.gather mock)
- [ ] APScheduler job registered for 07:45 IST weekdays with misfire_grace_time=300

**Docs Triggered:** `CHANGELOG`, `MEMORY`

**Commit Template:** `feat(premarket): automated pre-market brief — 07:45 IST fetch + 08:00 IST WhatsApp + Telegram`

---

### Phase PAID — Public Paid Tier (3 steps)

#### PAID.1 — Paid Tier Signal Pipeline (Filtered + Delayed) ✅ Done (2026-06-15)

**Goal:** Apply a 15-minute delay buffer to all options data flowing to paid subscribers, enforce the confidence-60 floor, cap at 20 signals per subscriber per day to prevent alert fatigue, and subscribe to the full Nifty 50 + BankNifty + Nifty Fin Svc + top-100 stock F&O universe.

**Branch:** `paid/paid1-signal-pipeline`

**Technical Spec:**

`services/delivery/paid/pipeline.py`:
```
PaidTierSignalPipeline:
  DELAY_SECONDS = 900  # 15 minutes
  MIN_CONFIDENCE = 60
  MAX_SIGNALS_PER_DAY = 20
  INSTRUMENT_UNIVERSE = [
    # All Nifty 50 constituents + BankNifty + FinNifty + top 100 stock F&O
    # Loaded from config/paid_tier_universe.yml (updated monthly)
  ]

  __init__(valkey, pg_client, email_engine, telegram_manager):

  ingest_from_enriched(enriched: EnrichedEvent) -> None:
    - If enriched.base.tier_min > 1: return  # founder-only signal
    - If enriched.base.confidence < MIN_CONFIDENCE: return
    - If enriched.base.symbol not in INSTRUMENT_UNIVERSE: return
    - If enriched.base.signal_type not in PaidAlertEmailer.ALLOWED_SIGNAL_TYPES: return
    # Apply 15-min delay: store in Valkey sorted set with score=deliver_at timestamp
    deliver_at = time.time() + DELAY_SECONDS
    key = f"paid:delay_queue"
    payload = json.dumps(enriched_to_dict(enriched))
    valkey.zadd(key, {payload: deliver_at})

  drain_delay_queue() -> None:
    - Every 30 seconds:
        now = time.time()
        ready = valkey.zrangebyscore("paid:delay_queue", 0, now, withscores=False)
        valkey.zremrangebyscore("paid:delay_queue", 0, now)
        For each item: await deliver_to_paid_subscribers(EnrichedEvent(**json.loads(item)))

  deliver_to_paid_subscribers(enriched: EnrichedEvent) -> None:
    - subscribers = pg_query_paid_subscribers_matching_filter(enriched)
    - For each sub:
        If daily_signal_count(sub.id) >= MAX_SIGNALS_PER_DAY: continue
        await email_engine.send_paid_alert(sub, enriched)
        await telegram_manager.post_to_paid_channel(enriched)  # posted once to channel
        increment_daily_count(sub.id)
```

`config/paid_tier_universe.yml`:
```yaml
# Updated monthly from NSE F&O permitted list
indices:
  - NIFTY
  - BANKNIFTY
  - FINNIFTY
  - MIDCPNIFTY
stocks:
  - RELIANCE
  - TCS
  - HDFC
  - INFY
  - ICICIBANK
  # ... 96 more stocks
```

**Files to Create:**
- `services/delivery/paid/pipeline.py` — 15-min delay queue + confidence filter + daily cap + delivery
- `config/paid_tier_universe.yml` — full paid tier instrument universe
- `tests/delivery/test_paid_pipeline.py` — test 15-min delay (enriched event delivered 900s after arrival); test MIN_CONFIDENCE filter; test MAX_SIGNALS cap at 20; test universe filter skips unlisted symbols

**Acceptance Criteria:**
- [ ] Event ingested at T=0 appears in drain queue at T=900s (frozen time test)
- [ ] Event with confidence=55 is discarded before entering delay queue
- [ ] 21st signal for same subscriber on same day is skipped (daily cap)
- [ ] Event for symbol "ZEEL" (not in universe) is discarded
- [ ] Delay queue persists across service restart (Valkey ZADD is durable)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(paid): 15-min delay pipeline — confidence gate + daily cap + paid tier universe`

---

#### PAID.2 — Custom Filter Builder (Paid Subscribers) ✅ Done (2026-06-15)

**Goal:** Expose a REST API that lets paid subscribers define up to 5 custom alert filters (instruments, signal types, confidence threshold, minimum notional, index-only flag), persist filters in Postgres, and route matching signals to the subscriber through the paid pipeline.

**Branch:** `paid/paid2-custom-filters`

**Technical Spec:**

`services/api/routers/filters.py`:
```python
class FilterCreateRequest(BaseModel):
    filter_name: str = Field(max_length=100)
    instruments: list[str] = Field(default=[], max_items=50)
    signal_types: list[str] = Field(default=[], max_items=25)
    min_confidence: int = Field(default=60, ge=60, le=100)  # paid floor is 60
    min_notional_inr: int | None = Field(default=None, ge=0)
    is_index_only: bool = False

@router.post("/api/v1/filters")
async def create_filter(
    body: FilterCreateRequest,
    current_user = Depends(tier_guard.require_tier("paid"))
):
    existing_count = pg.count("SELECT COUNT(*) FROM user_filters WHERE user_id=$1 AND is_active=true", current_user.id)
    if existing_count >= 5:
        raise HTTPException(400, "Maximum 5 active filters per user")
    # Validate instruments against paid_tier_universe
    invalid = set(body.instruments) - set(PAID_TIER_UNIVERSE)
    if invalid:
        raise HTTPException(400, f"Instruments not in paid universe: {invalid}")
    # Validate signal_types against ALLOWED_SIGNAL_TYPES
    invalid_signals = set(body.signal_types) - PaidAlertEmailer.ALLOWED_SIGNAL_TYPES
    if invalid_signals:
        raise HTTPException(400, f"Signal types not available in paid tier: {invalid_signals}")
    filter_id = pg.execute_returning(
        "INSERT INTO user_filters (user_id, filter_name, instruments, signal_types, min_confidence, min_notional, is_index_only) VALUES ($1,$2,$3,$4,$5,$6,$7) RETURNING id",
        current_user.id, body.filter_name, body.instruments, body.signal_types,
        body.min_confidence, body.min_notional_inr, body.is_index_only
    )
    return {"filter_id": filter_id, "created": True}

@router.get("/api/v1/filters")
async def list_filters(current_user = Depends(tier_guard.require_tier("paid"))):
    filters = pg.query("SELECT * FROM user_filters WHERE user_id=$1 AND is_active=true", current_user.id)
    return {"filters": filters}

@router.delete("/api/v1/filters/{filter_id}")
async def delete_filter(filter_id: int, current_user = Depends(tier_guard.require_tier("paid"))):
    updated = pg.execute("UPDATE user_filters SET is_active=false WHERE id=$1 AND user_id=$2", filter_id, current_user.id)
    if not updated.rowcount:
        raise HTTPException(404, "Filter not found")
    return {"deleted": True}
```

**Files to Create:**
- `services/api/routers/filters.py` — CRUD endpoints for user filters
- `tests/api/test_filters_router.py` — test create validates max 5 filters; test invalid instrument rejected; test founder-only signal type rejected for paid; test delete only deletes own filters; test list returns only active filters

**Acceptance Criteria:**
- [ ] `POST /api/v1/filters` returns 400 on 6th filter (max 5 active)
- [ ] `POST /api/v1/filters` with `instruments=["INVALIDSTOCK"]` returns 400
- [ ] `POST /api/v1/filters` with `signal_types=["GEX_FLIP"]` (founder-only) returns 400 for paid user
- [ ] `DELETE /api/v1/filters/{id}` returns 404 when filter belongs to different user
- [ ] `GET /api/v1/filters` returns only is_active=true filters
- [ ] `GET /api/v1/filters` returns 403 for trial user (paid gate)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(paid): custom filter builder — REST CRUD + instrument/signal validation + 5-filter cap`

---

#### PAID.3 — Paid Tier Launch Validation ✅ Done (2026-06-15)

**Goal:** Conduct end-to-end validation with 3 real paid test subscribers, verify the complete signal-to-delivery path under real Razorpay billing, monitor delivery latency and email open rates for 5 trading days, and execute a load test at 100 concurrent subscriber delivery.

**Branch:** `paid/paid3-launch-validation`

**Technical Spec:**

`tests/e2e/test_paid_tier_e2e.py`:
```
PaidTierE2ETest:
  # 3 real subscribers (founder + 2 friends/family with real Razorpay payments)
  # Run on staging environment with real NSE data during market hours

  test_full_signal_delivery_path():
    # Step 1: Wait for a real OI_SPIKE signal (or inject via fixture)
    # Step 2: Verify event appears in flow.events ClickHouse within 5 min
    # Step 3: Verify event appears in flow.enriched with all 14 context fields
    # Step 4: Verify email delivered to test subscriber within 5 min (check SMTP log)
    # Step 5: Verify Telegram paid channel received message
    # Step 6: Verify signal NOT in public Telegram channel (paid-only gate)

  test_billing_webhook_lifecycle():
    # Test with Razorpay test mode
    # 1. Create subscription (mock payment)
    # 2. Trigger payment.captured webhook
    # 3. Assert user.tier = 'paid'
    # 4. Trigger subscription.charged.failed
    # 5. Assert status = 'grace_period'
    # 6. Wait 3 days (time.freeze)
    # 7. Assert user.tier downgraded

  test_trial_expiry_hard_gate():
    # Create trial user with trial_started_at = 8 days ago
    # Attempt GET /api/v1/signals/live → expect 403
    # Verify trial-expired email sent

  test_daily_cap_enforcement():
    # Send 25 signals to single subscriber in rapid succession
    # Verify only 20 emails delivered (cap enforcement)
```

`scripts/load_test_paid_tier.py`:
```
LoadTest:
  # Simulate 100 paid subscribers receiving same signal simultaneously
  # Measure: email queue depth, Listmonk throughput, ClickHouse write latency

  def run_load_test(concurrent_subscribers: int = 100):
    signal = create_mock_enriched_event("OI_SPIKE", confidence=75)
    with ThreadPoolExecutor(max_workers=100) as pool:
      futures = [pool.submit(paid_alert_emailer.send_paid_alert, mock_subscriber(i), signal) for i in range(concurrent_subscribers)]
      results = [f.result() for f in futures]
    assert all(r == True for r in results)
    print(f"Load test: {concurrent_subscribers} concurrent deliveries in {elapsed:.1f}s")
    print(f"Avg per delivery: {elapsed/concurrent_subscribers*1000:.0f}ms")
```

**Files to Create:**
- `tests/e2e/test_paid_tier_e2e.py` — end-to-end test covering full signal path + billing lifecycle
- `scripts/load_test_paid_tier.py` — 100 concurrent subscriber load test
- `docs/LAUNCH_CHECKLIST.md` — manual checklist for paid tier launch (verified items from 5-day monitoring)

**Acceptance Criteria:**
- [ ] 3 real paid subscribers each receive OI_SPIKE signal within 5 minutes of generation (5-day monitoring)
- [ ] Email open rate ≥ 50% for first week (tracked in Listmonk analytics)
- [ ] Telegram delivery rate: 100% (all paid channel messages delivered per Telegram read receipts)
- [ ] Billing lifecycle test: payment.captured → tier='paid' in < 2 seconds
- [ ] Load test: 100 concurrent deliveries complete in < 30 seconds total
- [ ] `LAUNCH_CHECKLIST.md` signed off (all items checked) before public announcement

**Docs Triggered:** `CHANGELOG`, `MEMORY` (update project state to PAID phase complete), `ROADMAP`

**Commit Template:** `test(paid): paid tier launch validation — e2e signal path + billing lifecycle + 100-user load test`

---

### Phase TRIAL — Public Free Trial (3 steps)

#### TRIAL.1 — 7-Day Trial Onboarding Flow ✅ Done (2026-06-15)

**Goal:** Implement the trial user signup, onboarding email sequence (Day 1 + Day 5 + Day 7), and the EOD signal pipeline that delivers top-3 NIFTY/BANKNIFTY signals daily — making the trial experience compelling enough to drive 8%+ conversion to paid.

**Branch:** `trial/trial1-onboarding`

**Technical Spec:**

`services/onboarding/trial_onboarding.py`:
```
TrialOnboarding:
  ONBOARDING_EMAILS = {
    1:  {"subject": "Welcome to OptionPulse — Your Indian F&O Signal Service", "template": "trial_welcome.html"},
    5:  {"subject": "You have 2 days left — here's what paid members saw today", "template": "trial_day5.html"},
    7:  {"subject": "Your last day — upgrade now to keep your signals", "template": "trial_day7.html"},
  }

  __init__(listmonk: ListmonkClient, pg_client, ch_client):

  onboard_new_user(email: str, name: str) -> dict:
    - INSERT INTO users (email, name, tier='trial', trial_started_at=now(), trial_expires_at=now()+7d)
    - INSERT audit_log (event_type='trial_started', user_id=new_id)
    - await listmonk.add_subscriber(email, name, list_ids=[TRIAL_LIST_ID])
    - await send_onboarding_email(new_id, day=1)
    - Schedule: Day 5 and Day 7 emails via APScheduler one-off jobs
    - Return {"user_id": new_id, "trial_expires": trial_expires_at}

  send_onboarding_email(user_id: int, day: int) -> None:
    - user = pg_query_user(user_id)
    - template_data = {
        "name": user.name,
        "trial_expires": user.trial_expires_at.strftime("%d %b %Y"),
        "upgrade_url": f"https://optionpulse.in/upgrade?utm_source=trial_day{day}",
        "days_remaining": (user.trial_expires_at - datetime.now()).days,
      }
    - If day in {5, 7}: also include "signals_missed_today" (top 3 paid signals they didn't see)
    - await listmonk.send_transactional(user.email, ONBOARDING_TEMPLATES[day], template_data)

  compute_signals_missed(user_id: int) -> list[dict]:
    # "You missed these signals" — what paid subscribers saw that trial didn't
    - All signals from today with confidence >= 60 that are NOT in trial allowed types
    - Return list of {signal_type, symbol, time, teaser_description}
    - teaser_description: 1 line only, no key numbers (drive FOMO, not full info)
```

`services/api/routers/signup.py`:
```python
@router.post("/api/v1/signup/trial")
async def trial_signup(email: str, name: str):
    if pg.query_one("SELECT id FROM users WHERE email=$1", email):
        raise HTTPException(400, "Email already registered")
    result = await trial_onboarding.onboard_new_user(email, name)
    return {"message": "Trial started", "expires": result["trial_expires"]}
```

**Files to Create:**
- `services/onboarding/__init__.py`
- `services/onboarding/trial_onboarding.py` — TrialOnboarding with email sequence + user creation
- `services/api/routers/signup.py` — /api/v1/signup/trial endpoint
- `templates/email/trial_welcome.html` — Day 1 welcome email
- `templates/email/trial_day5.html` — Day 5 "2 days left + signals missed" email
- `templates/email/trial_day7.html` — Day 7 last day email with hard upgrade CTA
- `tests/onboarding/test_trial_onboarding.py` — test user created with trial tier; test 3 emails scheduled; test signals_missed returns paid-only signals not trial-visible

**Acceptance Criteria:**
- [ ] `onboard_new_user()` creates user with `tier='trial'` and `trial_expires_at = now() + 7 days`
- [ ] 3 APScheduler one-off jobs scheduled: day 1 (immediate), day 5, day 7 (relative to signup)
- [ ] Day 5 and Day 7 emails include `signals_missed_today` with at least 1 teaser signal
- [ ] `compute_signals_missed()` excludes trial-visible signals (BULK_DEAL, PCR_TREND only in result if confidence ≥ 80)
- [ ] Duplicate email signup returns 400 (not creates second user)
- [ ] Audit log has INSERT for 'trial_started' event (not UPDATE)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(trial): 7-day trial onboarding — signup + Day 1/5/7 email sequence + missed signals FOMO`

---

#### TRIAL.2 — Conversion Engine (Trial → Paid) ✅ Done (2026-06-16)

**Goal:** Implement the conversion funnel mechanics — hard gate on day 7, "what you missed" upgrade CTAs in every trial email, and Razorpay payment links embedded throughout — targeting 8%+ trial-to-paid conversion.

**Branch:** `trial/trial2-conversion`

**Technical Spec:**

`services/onboarding/conversion.py`:
```
ConversionEngine:
  UPGRADE_URL_BASE = "https://optionpulse.in/upgrade"

  def generate_upgrade_url(user_id: int, source: str, plan: str = "monthly") -> str:
    - Return f"{UPGRADE_URL_BASE}?user_id={user_id}&utm_source={source}&plan={plan}"
    # Razorpay payment link pre-filled with user email

  def apply_hard_gate(user: dict) -> None:
    - UPDATE users SET tier='trial_expired' WHERE id={user.id}
    - INSERT audit_log (event_type='trial_expired')
    - await listmonk.send_transactional(user.email, TRIAL_EXPIRED_TEMPLATE, {
        "upgrade_monthly_url": generate_upgrade_url(user.id, "trial_expired", "monthly"),
        "upgrade_annual_url": generate_upgrade_url(user.id, "trial_expired", "annual"),
      })

  def craft_what_you_missed(user_id: int, lookback_days: int = 1) -> dict:
    # Core FOMO mechanic: show specific missed signal summary
    - signals_missed = ch_query_signals_since_yesterday(tier_min=1, confidence_gte=65)
    - best_missed = max(signals_missed, key=lambda s: s["confidence"])
    # Include: signal_type, symbol, confidence (no key numbers — drive curiosity)
    - Return {
        "missed_count": len(signals_missed),
        "best_signal_type": best_missed["signal_type"],
        "best_signal_symbol": best_missed["symbol"],
        "example_narrative_teaser": f"{best_missed['signal_type']} on {best_missed['symbol']} — {best_missed['confidence']:.0f}% confidence",
      }

  # Embed upgrade CTAs in all trial digest emails
  UPGRADE_CTA_HTML = """
  <div style="background:#FFF3CD;padding:16px;border-radius:8px;margin:16px 0">
    <strong>{missed_count} more signals were detected today — only visible to paid subscribers.</strong><br>
    Best signal: {signal_type} on {symbol} ({confidence:.0f}% confidence)<br>
    <a href="{upgrade_url}" style="background:#1a73e8;color:white;padding:8px 16px;text-decoration:none;border-radius:4px">
      Upgrade Now — ₹499/month
    </a>
  </div>
  """
```

**Files to Create:**
- `services/onboarding/conversion.py` — hard gate + FOMO mechanics + upgrade URL generation
- `templates/email/trial_expired.html` — trial-expired email with both monthly and annual upgrade links
- `tests/onboarding/test_conversion.py` — test hard_gate sets tier='trial_expired'; test upgrade URL contains utm_source and plan; test what_you_missed returns correct count excluding trial-visible signals

**Acceptance Criteria:**
- [ ] `apply_hard_gate()` sets `users.tier='trial_expired'` and sends trial-expired email
- [ ] `generate_upgrade_url()` includes `utm_source` and `plan` query params
- [ ] `craft_what_you_missed()` returns count > 0 on trading days (at least 1 paid signal fired)
- [ ] UPGRADE_CTA_HTML contains no advice language (passes advice_filter)
- [ ] Trial expired user attempt at `/api/v1/signals/live` returns 403 (tier_guard test)

**Docs Triggered:** `CHANGELOG`

**Commit Template:** `feat(trial): conversion engine — day-7 hard gate + FOMO missed signals + Razorpay upgrade CTAs`

---

#### TRIAL.3 — Trial-to-Paid Conversion Analytics ✅ Done (2026-06-16)

**Goal:** Instrument the complete trial funnel in ClickHouse's `flow.trial_events` table, produce a daily funnel report (signups → opens → day-7 → upgraded), and establish the baseline metrics needed to optimize toward the 8-12% conversion target.

**Branch:** `trial/trial3-analytics`

**Technical Spec:**

`services/analytics/trial_funnel.py`:
```
TrialFunnelAnalytics:
  __init__(ch_client):

  record_event(user_id: int, event_type: str, metadata: dict = {}) -> None:
    # event_type: signup, email_opened, email_clicked_upgrade, day7_reached, upgraded, churned
    ch_client.insert("flow.trial_events", [{
      "user_id": user_id,
      "event_type": event_type,
      "trial_day": compute_trial_day(user_id),
      "metadata": json.dumps(metadata),
      "ts": datetime.now()
    }])

  daily_funnel_report() -> dict:
    - Query flow.trial_events for last 30 days:
        signups = COUNT(DISTINCT user_id WHERE event_type='signup')
        email_opens = COUNT(DISTINCT user_id WHERE event_type='email_opened')
        day7_reached = COUNT(DISTINCT user_id WHERE event_type='day7_reached')
        upgraded = COUNT(DISTINCT user_id WHERE event_type='upgraded')
    - conversion_rate = upgraded / signups * 100 if signups > 0 else 0
    - Return funnel dict + conversion_rate

  email_open_rates_by_day() -> dict:
    - For day in {1, 5, 7}:
        sent = COUNT WHERE event_type='email_sent' AND trial_day=day
        opened = COUNT WHERE event_type='email_opened' AND trial_day=day
        clicked = COUNT WHERE event_type='email_clicked_upgrade' AND trial_day=day
    - Return {1: {sent, opened, clicked}, 5: ..., 7: ...}
```

`db/clickhouse/migrations/003_trial_events.sql`:
```sql
CREATE TABLE IF NOT EXISTS flow.trial_events
(
    user_id     UInt64,
    event_type  LowCardinality(String),
    trial_day   UInt8,
    metadata    String,
    ts          DateTime DEFAULT now()
)
ENGINE = MergeTree()
ORDER BY (ts, user_id, event_type)
TTL ts + INTERVAL 365 DAY;
```

**Files to Create:**
- `services/analytics/__init__.py`
- `services/analytics/trial_funnel.py` — TrialFunnelAnalytics with event tracking + daily report
- `db/clickhouse/migrations/003_trial_events.sql` — flow.trial_events table
- `tests/analytics/test_trial_funnel.py` — test record_event inserts correct row; test daily_funnel_report computes conversion_rate correctly (5 signups, 1 upgraded = 20%); test email_open_rates returns correct day breakdown

**Acceptance Criteria:**
- [ ] `record_event()` inserts 1 row into `flow.trial_events` with correct event_type and trial_day
- [ ] `daily_funnel_report()` returns `conversion_rate = 20.0` for 5 signups + 1 upgrade
- [ ] `flow.trial_events` table created by migration with correct column types and TTL=365d
- [ ] Funnel report sent to founder's Telegram daily at 19:00 IST (APScheduler job)
- [ ] `email_open_rates_by_day()` returns dict with keys {1, 5, 7} (even if zeros)

**Docs Triggered:** `CHANGELOG`, `MEMORY` (update to TRIAL phase complete)

**Commit Template:** `feat(analytics): trial funnel analytics — flow.trial_events + daily conversion report + open rates`

---

### Part 2 — Frontend (begins ONLY after TRIAL.3 complete — UNLOCKED 2026-06-16)

> Frontend work starts only after Part 1 backend is build-complete through TRIAL (B-PLAN-1, per ADR-0024 "built + tested", not "commercially launched"). The TRIAL exit gate passed 2026-06-16 (phase-gatekeeper ADVANCE, commit `57fd708`); B-PLAN-1 is satisfied and the frontend gate is unlocked. **Stack decided in ADR-0025** (Next.js App Router SSR · Authentik BFF SSO · SSE feed · self-hosted).

> **Scope reality (from the FE1 forge research, 2026-06-16):** the backend "API" the dashboard reads is **not yet assembled** — `services/api/` holds only unmounted router *factories* with no `FastAPI()` app, no Authentik session routes, no SSE endpoint, and no concrete `query_live`/`query_eod` readers. FE1 therefore stands up the API glue first (FE1.1–FE1.2, **backend**) before the Next.js app (FE1.3–FE1.6, **frontend**). This glue is thin read/stream/session plumbing over existing contracts — no new business logic, no DB migration, no new data source (B-DATA-1 untouched).

> **UI direction (founder, 2026-06-16):** **Swiss / International Typographic Style** — strict grid, generous whitespace, Helvetica/Inter-class neo-grotesque type, flush-left/objective, no decorative chrome. **Light theme** (white/near-white ground, near-black text). **Red as the single foreground accent** (signal emphasis, active state, CTAs) — one accent only, used sparingly. Applies to the frontend steps **FE1.3 (establishes the design tokens/theme) → FE1.6**; the backend steps FE1.1–FE1.2 are unaffected. Copy stays descriptive-only (B-AI-1) regardless of styling.

FE1 — Web Dashboard is decomposed into **6 sub-steps** (one commit each; backend glue → frontend):

#### FE1.1 — API Assembly + Authentik SSO session routes (BFF backend) ✅ Done (2026-06-16, PR #59)

**Goal:** Stand up the runnable FastAPI server the dashboard calls: an app factory mounting the existing `create_*_router` factories, CORS locked to the dashboard origin, the Authentik OIDC `/login`+`/callback`+`/logout`+`/me` session routes (driving the existing `AuthentikClient` code flow + `SessionStore`), and a concrete `get_session_user` dependency wired into `make_get_current_user`. Backend only — no frontend code.

**Branch:** `fe1/api-assembly-sso` (merged PR #59, main `bd71c4f`, CI 13/13 green)
**Files touched (as built):** `services/api/app.py` (NEW — `create_app(routers, *, cors_origins)` generic assembler + env-wired `build_app()`; CORS fails closed on `*`/empty), `services/api/auth/routes.py` (NEW — `/auth/login` `/auth/callback` `/auth/logout` `/auth/me`, OIDC Auth-Code **+ PKCE**, `httpOnly`/`Secure`/`SameSite` cookie), `services/api/auth/session_user.py` (NEW — pure-stdlib HMAC `sign/verify_session` + `SessionUser` + `make_get_session_user`; `Cookie(alias=)` binding), `services/api/auth/authentik_client.py` (PKCE optional params, backward-compatible — added to the file set vs the original sketch), `tests/api/test_auth_session_signing.py` (NEW, CI-run), `tests/api/test_app_assembly.py` (NEW), `tests/api/test_auth_routes.py` (NEW). **`services/api/__init__.py` deliberately left EMPTY** (importing `app` there would pull fastapi into every `import services.api`).
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `MEMORY`
**Commit template:** `feat(api): assemble FastAPI app + Authentik SSO session routes (BFF) for the dashboard`

**Acceptance criteria:**
1. `create_app()` returns a `FastAPI` app with all existing routers mounted and CORS restricted to `DASHBOARD_ORIGIN` (never `*`); `GET /healthz` returns 200.
2. `/login` redirects to Authentik with PKCE; `/callback` exchanges the code server-side, upserts via `SessionStore`, sets an `httpOnly`/`Secure`/`SameSite=Lax` session cookie; `/me` returns the resolved user + tier; `/logout` clears the session. No token or client_secret ever reaches the response body or a `NEXT_PUBLIC_*` surface (B-SEC-1).
3. `get_session_user` resolves the cookie to a `CurrentUser` (`user_id` = Authentik `sub`, TEXT) and fails closed (401) on a missing/invalid session; tier is derived server-side via `TierGuard`, never from a client-supplied value (B-CMP-3).
4. Router/route tests pass under `pytest.importorskip("fastapi")` (FE1 backend follows the existing CI image constraint); ruff clean.

#### FE1.2 — Tier-gated read endpoints + SSE signal stream (backend) ✅ Done (2026-06-16, PR #60)

**Goal:** Give the dashboard real data to read: concrete `query_live`/`query_eod` readers, a tier-gated SSE `GET /api/v1/signals/stream` (text/event-stream) consuming `flow.enriched`, and read endpoints for OI-heatmap/VIX/PCR/GEX/max-pain/option-chain over **existing derived state** (Valkey `live:vix`/`gex:total:*`/`gex:prev:*`, ClickHouse `flow.enriched`/`flow.oi_snapshots`, scraper `max_pain`). Every payload is filtered through `TierGuard.can_access_signal` **before serialization** — no numeric value for a tier not entitled (B-CMP-3). Views with no backing data ship as "coming soon" 204/empty shells.

**Branch:** `fe1/read-endpoints-sse`
**Files touched:** `services/api/routers/dashboard.py` (NEW — tier-gated GET read endpoints), `services/api/routers/stream.py` (NEW — SSE, aiokafka lazy-imported, per-event `can_access_signal`, reconnect-safe re-auth + bounded TTL), `services/api/readers.py` (NEW — concrete `query_live`/`query_eod` over ClickHouse/Valkey), `services/api/app.py` (mount the new routers), `tests/api/test_dashboard_endpoints.py` (NEW — asserts a trial/anon response contains NO restricted numeric value: negative-leak test), `tests/api/test_stream.py` (NEW).
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `context/technical/05-API-SPEC.md`, `MEMORY`
**Commit template:** `feat(api): tier-gated read endpoints + SSE signal stream over existing derived state`

**Acceptance criteria:**
1. `GET /api/v1/signals/stream` emits `text/event-stream`; a paid session receives live core-subset events, a trial session receives only EOD top-3 (NIFTY/BANKNIFTY, conf≥80), an anon connection receives none — gated server-side via `TierGuard` before serialization.
2. A negative-leak test asserts a trial/anon serialized response (JSON + SSE frames) contains **none** of the numeric values present in the paid fixture (B-CMP-3); locked tiles carry category+symbol labels only.
3. Read endpoints serve VIX/PCR/GEX/max-pain/OI/option-chain from existing derived state where present, and a tier-aware empty/"coming soon" shape where no data exists — never scraping internal stores or inventing data; ADR-0023 `PAID_CLEARED_SOURCES` still gates what reaches paid (B-DATA-1).
4. SSE re-checks tier on reconnect / honours a bounded connection TTL so a lapsed paid or day-7-expired trial stops receiving paid data mid-stream.

#### FE1.3 — Next.js scaffold + frontend CI job + SEO/AEO/GEO surface (frontend) ✅ Done (2026-06-16, PR #61)

**Goal:** Create the Next.js (App Router, TypeScript) app under `web/`, isolated from the Python/Rust services, with the SEO/AEO/GEO surface (SSR landing, JSON-LD, OpenGraph, `sitemap.xml`, `robots.txt`, `llms.txt`, fast metadata) and a **separate** Node/Next.js Gitea CI job (install → lint → typecheck → `next build` → unit tests). All copy descriptive-only (B-AI-1), enforced by a frontend copy check.

**Branch:** `fe1/web-scaffold-seo-ci`
**Files touched:** `web/package.json`, `web/package-lock.json`, `web/next.config.mjs`, `web/tsconfig.json`, `web/.eslintrc.json`, `web/app/layout.tsx`, `web/app/page.tsx`, `web/app/sitemap.ts`, `web/app/robots.ts`, `web/public/llms.txt`, `web/lib/seo.ts` (JSON-LD/OG helpers), `web/lib/advice_copy_check.ts` + `web/__tests__/advice_copy.test.ts` (descriptive-only gate over UI strings), `.gitea/workflows/frontend.yml` (NEW — Node job, separate from `ci.yml`).
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `CLAUDE.md` (Node toolchain + new CI job), `CONTROLLER` (register the frontend CI job), `GLOSSARY` (SSR/SSE/BFF/AEO/GEO/JSON-LD), `MEMORY`
**Commit template:** `feat(web): Next.js App Router scaffold + SEO/AEO/GEO surface + frontend Gitea CI job`

**Acceptance criteria:**
1. `next build` succeeds; the landing route is server-rendered HTML containing JSON-LD, OG meta, and a canonical tag (verifiable by curl + assertions, no browser).
2. `/sitemap.xml`, `/robots.txt`, `/llms.txt` are served with correct content-types and content.
3. The frontend copy check passes over all UI/SEO/JSON-LD/OG strings — no "bullish/bearish/buy/sell/smart-money/target/should" (B-AI-1) — and fails CI if a directive token is introduced.
4. The new `.gitea/workflows/frontend.yml` Node job (install→lint→typecheck→build→test) is green and independent of the Python/Rust jobs (Gitea Actions only — never `.github/workflows`).

#### FE1.4 — Authentik SSO in the frontend (BFF) + tier derivation (frontend) ✅ Done (2026-06-16, PR #62)

**Goal:** Wire the browser session: Next.js server route handlers that drive the FE1.1 `/login`+`/callback` flow, hold the session server-side, and expose `tier` (founder/paid/trial/anon) to Server Components. `middleware.ts` guards authenticated routes; tier is read from the verified server session, never a client param, and fails closed to the most-restrictive view on a missing/malformed claim.

**Branch:** `fe1/web-sso-tier`
**Files touched:** `web/app/(auth)/login/route.ts`, `web/app/(auth)/callback/route.ts`, `web/app/(auth)/logout/route.ts`, `web/lib/session.ts` (server-only session/tier resolver), `web/middleware.ts`, `web/lib/api.ts` (BFF proxy to FastAPI carrying the session; no token in client bundle), `web/__tests__/session_tier.test.ts`.
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `MEMORY`
**Commit template:** `feat(web): Authentik BFF SSO + server-side tier derivation`

**Acceptance criteria:**
1. Login round-trips through Authentik via the FE1.1 routes; the browser holds only an `httpOnly`/`Secure`/`SameSite` cookie — no token/secret in `__NEXT_DATA__`, the client bundle, or source maps (B-SEC-1).
2. `tier` is resolved server-side from the session and threaded to Server Components; a missing/malformed claim fails CLOSED to anon/trial (never defaults to paid), matching the backend fail-closed `TierGuard`.
3. `middleware.ts` redirects unauthenticated access to gated routes to `/login`; SSR pages for anon visitors still render the public SEO surface without 401-blanking.

#### FE1.5 — Real-time signal feed view + SSE client + tier gating (frontend) ✅ Done (2026-06-16, PR #63)

**Goal:** Build the signal-feed view: an `EventSource` client wrapper with auto-reconnect/backoff against the FE1.2 SSE endpoint, rendering live (paid) / EOD top-3 (trial) feeds, a non-blocking degraded/reconnecting state, and **server-rendered** tier gating so a lower tier's DOM/hydration JSON never carries a restricted numeric value (B-CMP-3).

**Branch:** `fe1/web-signal-feed`
**Files touched:** `web/app/dashboard/feed/page.tsx` (Server Component, tier-gated render), `web/components/SignalFeed.tsx`, `web/components/LockedPanel.tsx` (category+symbol teaser, ARIA locked state), `web/lib/sse.ts` (EventSource wrapper, reconnect, `Last-Event-ID`), `web/components/ConnectionStatus.tsx`, `web/__tests__/feed_no_leak.test.ts` (asserts trial DOM contains no paid numeric).
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `MEMORY`
**Commit template:** `feat(web): real-time signal feed view + SSE client with auto-reconnect + tier gating`

**Acceptance criteria:**
1. A paid session renders the live feed from the SSE stream; a trial session renders only the EOD top-3; an anon visitor sees locked teasers — all decided server-side.
2. A no-leak test asserts no numeric value from the paid fixture appears in a trial/anon rendered DOM or hydration payload (B-CMP-3).
3. On backend drop/error the feed shows a non-blocking reconnecting state and resumes automatically on recovery without a full-page reload; on tier downgrade/trial-expiry mid-session previously-visible paid panels lock immediately.

#### FE1.6 — Dashboard views (heatmap/VIX/PCR/GEX/max-pain/option-chain) + locked UI + a11y (frontend) ✅ Done (2026-06-16, PR #64) — FE1 build-complete

**Goal:** Build the remaining views over the FE1.2 read endpoints — OI heatmap, VIX/PCR/GEX/max-pain panels, option-chain table — each tier-gated with locked-teaser fallbacks and "coming soon" shells where no backing data exists, fully mobile-responsive and accessible (keyboard nav, ARIA, contrast). Descriptive-only copy throughout (B-AI-1).

**Branch:** `fe1/web-dashboard-views`
**Files touched:** `web/app/dashboard/heatmap/page.tsx`, `web/app/dashboard/indicators/page.tsx` (VIX/PCR/GEX/max-pain), `web/app/dashboard/option-chain/page.tsx`, `web/components/OIHeatmap.tsx`, `web/components/IndicatorPanel.tsx`, `web/components/OptionChainTable.tsx`, `web/components/ComingSoon.tsx`, `web/app/globals.css` (responsive/a11y tokens), `web/__tests__/views_tier_gate.test.ts`.
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `MEMORY`, `ROADMAP` (FE1 build-complete → FE2 next)
**Commit template:** `feat(web): dashboard views (heatmap/VIX/PCR/GEX/max-pain/option-chain) + tier-aware locked UI + a11y`

**Acceptance criteria:**
1. Each view renders its data tier-gated server-side; views with no backing endpoint render a "coming soon" shell (never an invented value); locked tiles expose category+symbol only with an ARIA-announced locked state.
2. All views are responsive at narrow viewports and keyboard/screen-reader operable; contrast meets WCAG AA.
3. A tier-gate test asserts no restricted numeric leaks to a lower tier across all views (B-CMP-3); the frontend copy check passes (B-AI-1). **FE1 is build-complete when FE1.1–FE1.6 are Done + CI green + docs synced** → FE2 (PDF reports).

---

### FE2 — PDF Reports (current phase — entered 2026-06-16 after FE1 exit gate passed)

> **ADR-0026 (Accepted 2026-06-16):** WeasyPrint (Python, HTML+CSS→PDF) is the engine — no headless browser, no new Docker image, Jinja2 template at `templates/pdf/`. Scheduling via APScheduler Sunday 19:00 IST inside the delivery service (same pattern as TrialFunnelAnalytics). All data filtered to `PAID_CLEARED_SOURCES` (ADR-0023, B-DATA-1). All dynamic text passes `FILTER.is_safe()` (B-AI-1). Delivery via `ListmonkClient.create_campaign` with PDF attachment, Tier 1 only (B-CMP-3). Delivery events audited INSERT-only via `ComplianceStore.audit` (B-CMP-2).

FE2 decomposes into **3 steps** (one commit each):

#### FE2.1 — PDF report data layer + WeasyPrint generator skeleton

**Status:** ✅ Done (2026-06-16)
**Branch:** `feat/fe2-1-pdf-generator`
**Files touched:**
- `services/reports/__init__.py` (new package — empty)
- `services/reports/generator.py` (WeeklyReportGenerator — ClickHouse data layer + WeasyPrint render)
- `templates/pdf/weekly_report.html` (Jinja2 HTML+CSS template — covers + signals table + FII/DII + expiry + VIX)
- `tests/reports/__init__.py` (new package — empty)
- `tests/reports/test_pdf_generator.py` (test skeletons — 5 acceptance criteria)
**Docs triggered:** `CHANGELOG`, `DECISIONS` (ADR-0026 referenced), `ARCHITECTURE`
**Commit template:** `feat(reports): FE2.1 PDF report data layer + WeasyPrint generator skeleton`

**Work:**
Create `services/reports/` Python package. `WeeklyReportGenerator(ch_client, advice_filter=None)` has a `generate(week_start: date) -> bytes` method that: (1) queries ClickHouse for the week's top signals (`flow.events WHERE toDate(ts/1000) BETWEEN week_start AND week_end AND source IN PAID_CLEARED_SOURCES AND signal_type IN ALLOWED_SIGNAL_TYPES`; import both from `services.delivery.email.paid_alert_emailer` — never duplicate); (2) queries `flow.fii_dii_daily` for the weekly net FII/DII; (3) queries `flow.max_pain_history` + `flow.oi_snapshots` for expiry analysis; (4) runs every dynamic text block (signal narrative fields, section summaries) through `FILTER.is_safe()` and substitutes a safe fallback on violation (never crashes, never renders directive language; B-AI-1); (5) renders `templates/pdf/weekly_report.html` via Jinja2 + WeasyPrint lazy-imported (`import weasyprint` inside the method, not at module top — same pattern as APScheduler lazy-import); (6) returns PDF bytes. Graceful degradation: empty ClickHouse results → placeholder sections, not exceptions.

**Acceptance criteria:**
1. `WeeklyReportGenerator.generate(week_start)` returns non-empty `bytes` (valid PDF magic bytes `%PDF`) when ClickHouse mock returns canned rows.
2. A synthetic signal event with `source='nse_hidden'` is excluded from the PDF data; only `{'kite','bhavcopy','nse_bhavcopy'}` sourced rows are included (B-DATA-1/ADR-0023).
3. Dynamic text containing a banned word (`bullish`) is replaced with a safe fallback, not included in the rendered PDF bytes (B-AI-1).
4. Empty ClickHouse results (holiday week mock) produce PDF bytes with placeholder text, not a `ZeroDivisionError` or `IndexError`.
5. `PAID_CLEARED_SOURCES` and `ALLOWED_SIGNAL_TYPES` are imported from `services.delivery.email.paid_alert_emailer` — a ruff-visible import, not a duplicated literal.

---

#### FE2.2 — PDF delivery pipeline + APScheduler Sunday cron

**Status:** ✅ Done (2026-06-16)
**Branch:** `feat/fe2-2-pdf-delivery`
**Files touched:**
- `services/reports/delivery.py` (WeeklyReportDelivery — APScheduler cron, Listmonk campaign with attachment, TierGuard gate, ComplianceStore audit INSERT-only)
- `tests/reports/test_pdf_delivery.py` (test skeletons — tier gate, audit INSERT, Listmonk send, schedule trigger)
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `MEMORY`
**Commit template:** `feat(reports): FE2.2 PDF delivery pipeline + APScheduler Sunday 19:00 IST cron`

**Work:**
`WeeklyReportDelivery(generator, listmonk, pg, compliance_store, tier_guard, telegram=None)` with `deliver_weekly(week_start: date = None, dry_run: bool = False) -> bool`: (1) calls `generator.generate(week_start)` → PDF bytes; (2) queries Postgres for all active Tier 1 subscribers (`tier='paid'`, not lapsed); re-evaluates tier at send time via `tier_guard.require_tier('paid')` (fail-closed — if tier cannot be confirmed, exclude, not include; B-CMP-3); (3) calls `listmonk.create_campaign(name=..., subject=..., list_ids=[PAID_LIST_ID], template_id=TEMPLATE_ID_WEEKLY_PDF, body=..., attachment=pdf_bytes)` if `not dry_run`; (4) on success: `compliance_store.audit(action='weekly_pdf_sent', details={'week': week_start.isoformat(), 'recipient_count': N, 'campaign_id': ...})` INSERT-only (B-CMP-2); (5) on Listmonk failure: log + optionally alert founder via Telegram — never silently swallow; never retry in a way that would write to audit_log UPDATE. `schedule_weekly()` method: `from apscheduler.triggers.cron import CronTrigger` lazy-imported inside the method (not at module top); `CronTrigger(day_of_week='sun', hour=19, minute=0, timezone=ZoneInfo('Asia/Kolkata'))`.

**Acceptance criteria:**
1. `deliver_weekly(dry_run=True)` calls `generator.generate()` and the tier gate check but does NOT call `listmonk.create_campaign` or `compliance_store.audit` — a fake Listmonk records zero calls.
2. A Tier 2 (trial) subscriber's `user_id` does not appear in the Listmonk recipient set; a Tier 1 (paid, active) `user_id` does — gated at send time, not job-start time (B-CMP-3).
3. On a successful Sunday send, exactly ONE `compliance_store.audit` INSERT-only call is made with `action='weekly_pdf_sent'` (B-CMP-2); no UPDATE/DELETE on `audit_log` or `status_attestations`.
4. A Listmonk failure (mock raises exception) causes the delivery to log the error and NOT call `compliance_store.audit` (no false audit record for a failed send).
5. `schedule_weekly()` registers a cron job with `day_of_week='sun'` and `hour=19`; `apscheduler` is a lazy import inside the method (module-level import absent).

---

#### FE2.3 — FE2 validation + docs sync + exit gate

**Status:** ✅ Done (2026-06-16) — FE2 build-complete (FE2.1–FE2.3 Done, CI green, docs synced). Pointer at FE2→FE3 phase gate (`FLOW: advance`).
**Branch:** `feat/fe2-3-validation`
**Files touched:**
- `tests/e2e/test_fe2_pdf_e2e.py` (e2e: full Sunday run → PDF bytes non-empty + no directive words; tier-gate negative test; Listmonk audit trace)
- `docs/CHANGELOG.md` (FE2 build-complete entry)
- `docs/ARCHITECTURE.md` (PDF generation service added to system diagram)
- `docs/ROADMAP.md` (FE2 ✅ Built, FE3 → In Progress)
- `docs/FLOW.md` / `docs/PLAYBOOK.md` (FE2 exit gate → FE3 pointer)
- `docs/MEMORY.md` (current-state snapshot)
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `ROADMAP`, `FLOW`, `PLAYBOOK`, `MEMORY`
**Commit template:** `feat(reports): FE2.3 FE2 validation e2e + docs sync — FE2 build-complete`

**Work:**
Write `tests/e2e/test_fe2_pdf_e2e.py`: (1) end-to-end test using fake CH, fake Listmonk, fake ComplianceStore — runs `WeeklyReportDelivery.deliver_weekly(dry_run=False)` with canned data; asserts PDF bytes start with `b'%PDF'`, are non-empty, and that scanning the rendered HTML source for advice-filter banned words returns zero matches (B-AI-1 full-text scan of the PDF template render); (2) tier-gate negative test: a trial subscriber user_id is NOT in the Listmonk call; (3) audit trace test: exactly one `audit` INSERT with `action='weekly_pdf_sent'`. Sync all docs the CONTROLLER matrix names for this step. Verify `make doctor` / `INV-1..INV-12` green. **FE2 is build-complete when FE2.1–FE2.3 are Done + CI green + docs synced + no open S1/S2** → advance to FE3 with `FLOW: advance`.

**Acceptance criteria:**
1. `test_full_sunday_run_pdf_bytes_are_valid` — PDF bytes start with `b'%PDF'` (non-empty, valid magic bytes).
2. `test_pdf_body_contains_no_directive_language` — advice-filter scan of the Jinja2-rendered HTML source finds zero banned words (B-AI-1); this test fails if any future template change introduces directive copy.
3. `test_trial_user_not_in_listmonk_recipients` — tier-gate negative test (B-CMP-3).
4. `test_audit_insert_on_success` — exactly one `compliance_store.audit` call with `action='weekly_pdf_sent'` on a successful delivery run.
5. `make doctor` returns `INV-1..INV-12 green` after docs sync; no open S1/S2 blockers remain for FE2.

---

### FE3 — Alert Management UI (current phase — entered 2026-06-16 after FE2 exit gate passed; forged 2026-06-17)

> **ADR-0027 (Accepted 2026-06-17):** FE3 is the first frontend surface with browser-originated **mutation** of subscriber-owned state. All writes flow through Next.js BFF route handlers that re-derive tier server-side and proxy to FastAPI via `bffFetch` (cookie server-side only, B-SEC-1); the FastAPI endpoints stay authoritative for tier gating (`require_tier('paid')`), owner-scoping (`user_id` from the verified session, `WHERE id AND user_id` — IDOR closed at the backend), and allowlist validation (paid universe + `ALLOWED_SIGNAL_TYPES`). Builds on ADR-0025 (frontend stack), does not supersede it. No DB migration (`user_filters` exists, migration 003). Trial/anon get a locked teaser rendered **before any fetch** (B-CMP-3); all copy passes `web/lib/advice_copy_check.ts` (B-AI-1).

FE3 decomposes into **4 steps** (one commit each). The PAID.2 filter API (`services/api/routers/filters.py`) has POST/GET/DELETE but **no edit** and is **not mounted** in `build_app()` — FE3.1 fixes both. Signal-history "search" has no backend params (`/signals/live?limit`, `/signals/eod` only) → FE3.3 scopes it to client-free controls over the entitled window. Delivery preferences have no backing store → FE3.4 surfaces them **read-only**.

#### FE3.1 — Backend: mount filters router + owner-scoped edit endpoint

**Status:** ✅ Done (2026-06-17)
**Branch:** `feat/fe3-1-filter-api`
**Files touched:**
- `services/api/routers/filters.py` (add `PUT /{filter_id}` — owner-scoped edit; reuse the create() validators)
- `services/api/app.py` (mount `create_filters_router(db, tier_guard, get_current_user)` in `build_app()` — currently unmounted)
- `tests/api/test_filters_router.py` (add edit happy-path + cross-user-isolation + invalid-instrument/invalid-signal rejection)
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `DECISIONS` (ADR-0027 referenced)
**Commit template:** `feat(api): FE3.1 mount filters router + owner-scoped PUT edit endpoint`

**Work:**
Add `PUT /api/v1/filters/{filter_id}` to `create_filters_router` under `require_tier('paid')`: re-validate `instruments` against the paid universe, `signal_types` against `ALLOWED_SIGNAL_TYPES` (imported from `paid_alert_emailer`, never duplicated), `min_confidence` 60–100, and the active-filter/instrument caps exactly as `create()` does; run an owner-scoped `UPDATE … WHERE id = %s AND user_id = %s` (the verified session `user_id`, never client-supplied), returning 404 on no rowcount and 400 on validation failure. Wire `create_filters_router` into `build_app()` (it is currently never mounted). No migration — edit existing `user_filters` columns in place (no `updated_at`). Reuse the existing owner-scoping + validation; do not touch the legacy `billing/filter_store.py`.

**Acceptance criteria:**
1. `PUT /api/v1/filters/{id}` updates the caller's own filter (200) and a non-owned / unknown id returns 404 — owner-scoped `WHERE id AND user_id`, never a client-supplied user_id (B-CMP-3 / IDOR).
2. An edit with an out-of-universe instrument or a founder-only `signal_type` (e.g. `GEX_FLIP`) is rejected (400), reusing the create() validators (no privilege escalation via edit).
3. A `trial`/`anon` principal calling `PUT` is rejected by `require_tier('paid')` (403).
4. The `filters` router is mounted in `build_app()` — `GET/POST/PUT/DELETE /api/v1/filters` are reachable (a route-table assertion or TestClient 200/404, not 404-not-found).
5. `tests/api/test_filters_router.py` passes in the `-k` CI job that collects it (sync TestClient, `pytest.importorskip("fastapi")`).

#### FE3.2 — Filter builder UI (web/) + BFF mutation routes

**Status:** ✅ Done (2026-06-17)
**Branch:** `feat/fe3-2-filter-builder`
**Files touched:**
- `web/app/dashboard/filters/page.tsx` (SSR `force-dynamic`; `getSession()` gate — paid/founder fetch `GET /api/v1/filters` via `bffFetch`; trial/anon → `LockedPanel`, no fetch)
- `web/app/api/filters/route.ts` (BFF route handler: GET list, POST create — proxy via `bffFetch`, forward cookie)
- `web/app/api/filters/[id]/route.ts` (BFF route handler: PUT edit, DELETE — owner-scoped via backend)
- `web/components/FilterBuilder.tsx` (`'use client'` form — instruments/signal_types multiselect from the paid subset, min_confidence slider 60–100, create/edit/delete)
- `web/components/FilterList.tsx` (render the user's `is_active` filters with edit/delete affordances)
- `web/__tests__/filters_tier_gate.test.ts` · `web/__tests__/filter_builder.test.ts`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(web): FE3.2 filter builder UI + BFF mutation routes (tier-gated, owner-scoped)`

**Work:**
Build the filter-management surface mirroring the FE1 `dashboard/feed/page.tsx` SSR gate: a paid/founder session lists + mutates its own filters; trial/anon render `LockedPanel` **without fetching** (no filter data in the DOM/`__NEXT_DATA__` — B-CMP-3). The client form posts to **same-origin BFF route handlers** (`web/app/api/filters/*`) which call `bffFetch` server-side (cookie/`OP_API_BASE` never in the client bundle — B-SEC-1). Re-validate instruments/`signal_types` against the paid subset client-side before submit (the picker offers only the paid `ALLOWED_SIGNAL_TYPES`, never founder-only). Surface the backend 400 (5-filter cap) / 404 (non-owned) inline without losing form state. All copy descriptive-only, asserted via `advice_copy_check`.

**Acceptance criteria:**
1. Paid/founder SSR renders the live builder; trial/anon render the locked teaser and the rendered HTML / hydration JSON carry **no** filter data (B-CMP-3, no-leak test).
2. Create → POST, edit → PUT, delete → DELETE round-trip through the BFF route handlers; the 6th active filter surfaces the backend 400 and a non-owned delete surfaces 404 — without losing form state.
3. The `signal_type` / instrument pickers offer only the paid subset; a founder-only signal name never appears in a paid user's selectable set.
4. No `OP_API_BASE` / token / cookie appears in any client component or `__NEXT_DATA__` (B-SEC-1).
5. `web/__tests__/*` (relative imports, vitest) pass incl. an `assertDescriptive` copy test (B-AI-1); frontend CI green.

#### FE3.3 — Signal-history browse view (web/)

**Status:** ✅ Done (2026-06-17)
**Branch:** `feat/fe3-3-signal-history`
**Files touched:**
- `web/app/dashboard/history/page.tsx` (SSR tier-gated over the FE1.2 read endpoints — `/api/v1/signals/live` paid/founder, `/signals/eod` trial)
- `web/components/SignalHistory.tsx` (client-free instrument / signal_type / date controls over the **entitled window**; descriptive rows only)
- `web/__tests__/history_no_leak.test.ts`
**Docs triggered:** `CHANGELOG`
**Commit template:** `feat(web): FE3.3 signal-history browse view (tier-gated, descriptive-only)`

**Work:**
Browse/filter the entitled signal window: paid/founder read `/signals/live`, trial reads `/signals/eod`, anon → locked. The controls narrow **only within** what `TierGuard` already serialized for that tier (no client-side filter can surface a value the backend withheld). Rows show descriptive fields (`signal_type`/`symbol`/`confidence`/`payload`) — any narrative field is screened through `advice_copy_check` defense-in-depth before render, never blindly shown. No backend search params exist, so the controls operate over the fetched window only (documented; a server-side history query is a future backend addition).

**Acceptance criteria:**
1. Paid/founder see the live window, trial sees EOD-only, anon → locked — a lower tier's response/DOM never carries a paid signal value (B-CMP-3, no-leak test).
2. Instrument/signal_type/date controls narrow only within the entitled fetched set (a hidden value cannot be revealed client-side).
3. A narrative field containing a directive token is screened/substituted so the rendered output passes `advice_copy_check` (B-AI-1).
4. Backend down / non-200 / malformed JSON → a safe empty/error shell (no crash, no directive copy), matching the FE1 `gatePanel(null)` degrade pattern.
5. `web/__tests__/history_no_leak.test.ts` + copy assertions pass; frontend CI green.

#### FE3.4 — Delivery-preferences view + nav + FE3 validation + exit gate

**Status:** ✅ Done (2026-06-17)
**Branch:** `feat/fe3-4-prefs-validation`
**Files touched:**
- `web/app/dashboard/preferences/page.tsx` (read-only email/Telegram channel state + daily-cap visibility, SSR tier-gated)
- `web/components/DeliveryPreferences.tsx` (read-only display; toggles disabled — no dead write path, no prefs backend exists)
- `web/app/dashboard/layout.tsx` (dashboard nav linking filters / history / preferences)
- `web/__tests__/preferences_copy.test.ts`
- `docs/CHANGELOG.md` · `docs/ARCHITECTURE.md` · `docs/ROADMAP.md` · `docs/FLOW.md` · `docs/PLAYBOOK.md` · `docs/MEMORY.md`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `ROADMAP`, `FLOW`, `PLAYBOOK`, `MEMORY`
**Commit template:** `feat(web): FE3.4 delivery-preferences view + nav + FE3 validation — FE3 build-complete`

**Work:**
Surface delivery preferences **read-only** for paid/founder: email/Telegram channel state and the paid emailer's daily cap (`MAX_EMAILS_PER_DAY_PER_SUBSCRIBER = 20`) shown as a value, toggles disabled (no write backend — a writable-prefs store is out of FE3 scope, ADR-0027). Add the dashboard nav (`layout.tsx`) linking the three FE3 surfaces. Assert all FE3 copy descriptive-only. Sync the docs the CONTROLLER matrix names; verify `make doctor` / INV-1..INV-12 green. **FE3 is build-complete when FE3.1–FE3.4 are Done + frontend CI green + docs synced + no open S1/S2** → `FLOW: advance` (phase-gatekeeper) to **Scale (P5)** — the final Part 2 frontend phase.

**Acceptance criteria:**
1. Paid/founder see read-only channel state + the daily-cap value (matching the backend constant); trial/anon → locked teaser.
2. Preference toggles are disabled/read-only — no client write path to a non-existent backend (no dead 404 path).
3. Dashboard nav links filters / history / preferences; each route remains independently SSR tier-gated.
4. `web/__tests__/preferences_copy.test.ts` + the FE3 copy battery pass `assertDescriptive` (B-AI-1); frontend CI green.
5. `make doctor` returns INV-1..INV-12 green after docs sync; no open S1/S2 for FE3 → ready for `FLOW: advance` to Scale (P5).

---

## P5 — Scale: Production Hardening (forged 2026-06-18, ADR-0030)

> Review-board forensic sweep (8 agents + verification) found confirmed S1 bugs + unreliable CI under the
> cockpit. **Harden-first** (user decision): these run before the Frontend Excellence + cockpit steps.
> Full findings in [`PROBLEM_LOG.md`](./PROBLEM_LOG.md) (PRB-011…017, BUG-14…43) + [`RISK_REGISTER.md`](./RISK_REGISTER.md).
> **Verify SUSPECTED items before fixing.** Boundary/migration gates per step. One commit per step.

#### P5.H1 — Compliance-critical correctness (B-AI-1 / B-CMP-3 / B-DATA-1 + confirmed S1)

**Status:** ✅ Done (2026-06-20, PR #76, main `a5a2538`, CI 15/15) — all ten PRB-012 bugs fixed + tested. Also corrected `tier_guard.can_access_signal` (the documented B-CMP-3 authority was itself tier_min-inverted) + `paid_alert_emailer.py` (BUG-17) + `web/app/dashboard/history/page.tsx` (BUG-F3) beyond the listed file set.
**Branch:** `feat/p5-h1-compliance`
**Files touched:** `services/delivery/email/trial_digest.py`, `services/api/readers.py`, `services/enrichment/advice_filter.py`, `web/lib/advice_copy_check.ts`, `services/delivery/telegram/channel_manager.py`, `services/delivery/paid/pipeline.py`, `services/delivery/telegram/consumer.py`, tests
**Docs triggered:** `CHANGELOG`, `PROBLEM_LOG`, `RISK_REGISTER`
**Commit template:** `fix(compliance): P5.H1 trial gate + SQLi + advice-filter exact-string + tier no-leak`

**Work:** Fix trial gate `WHERE id`→`WHERE user_id` (BUG-14). Parameterize/whitelist `symbol`/`sym` in ClickHouse reads (BUG-15). Run `FILTER` on the **exact final shipped string** (filter full narrative before truncation/HTML render), **NFKC-normalize + strip zero-width** before the regex, **single-source** the banned list across backend `_PROHIBITED` + frontend `BANNED_TOKENS` with a drift test (BUG-16/17/19, BUG-F16). **Verify** tier_min routing semantics, then fix gates so founder-only never reaches paid and paid gets all it should + property tests over 25 signals × 3 tiers (BUG-20/21). Add `source` clearance to the trial EOD digest (BUG-22). Screen history narrative server-side before hydration (BUG-F3). `boundary-guardian` first.

**Acceptance criteria:**
1. Trial gate fires (day-7 → `trial_expired`); malicious `symbol` rejected — both have reproduce-then-fix tests.
2. Directive copy blocked at the truncated / rendered-HTML / zero-width-unicode boundary; backend↔frontend banned-list drift test passes (B-AI-1).
3. Tier no-leak property test (25×3, both directions) green; trial digest only ships cleared sources (B-DATA-1).

#### P5.H2 — Engine correctness (classifier / signals / enrichment)

**Status:** 🟡 In progress — config-unify + BUG-24 + BUG-25 ✅ landed (commit `38d04b8`); BUG-23 + BUG-26 + BUG-27 remaining
**Branch:** `feat/p5-h2-engine`
**Files touched:** `services/signals/max_pain/engine.py`, `services/classifier/src/{config,context,models,signals}.rs`, `services/classifier/config/thresholds.toml`, `services/signals/{confidence.py,calibration/config.py}`, `services/enrichment/narrative.py`, `tests/signals/test_thresholds_config.py`
**Docs triggered:** `CHANGELOG`, `PROBLEM_LOG`, `DECISIONS` (ADR-0038)
**Commit template:** `fix(engine): P5.H2 <bug> + production config`

**Work:** Single source of truth for the confidence multipliers — a versioned `[confidence]` section in `thresholds.toml` read by Rust (`config.rs`), Python (`calibration/config.py`), and the backtest (P5.B1). Guard empty option chain in max-pain (BUG-23); compute FII alignment from the signal's directional bias + live flow so confidence isn't always damped ~15% (BUG-24); read PCR thresholds from `thresholds.toml` not hardcoded (BUG-25); floor max-pain confidence quantization (BUG-26); render missing context as `N/A` not misleading `0.0` (BUG-27).

**Acceptance criteria:**
1. ✅ Confidence multipliers + tier floors load from `thresholds.toml`, not Python/Rust constants; editing the toml changes scoring with no recompile (cargo + `test_thresholds_config`).
2. ✅ BUG-24 — directionally-aligned signals get the aligned multiplier, ambiguous ones get the neutral multiplier (no universal damp); BUG-25 — PCR very-extreme band read from config (cargo 45/45, pytest 31/31).
3. 🔲 BUG-23 — empty/garbage chain returns safely (no `ValueError`); test covers it.
4. 🔲 BUG-27 — missing VIX/PCR renders `N/A`, never `0.0`; BUG-26 — max-pain quantization floored.

#### P5.H3 — Ingestion reliability + data integrity

**Status:** 🔲 Pending
**Branch:** `feat/p5-h3-ingestion`
**Files touched:** `services/ingestion/market_data/adapters/*`, `services/ingestion/option_chain/scraper.py`, `services/ingestion/kite_consumer.py`, `services/ingestion/reload.py`, `services/jugaad/{breaker,redact,daemon}.py`, tests
**Docs triggered:** `CHANGELOG`, `PROBLEM_LOG`
**Commit template:** `fix(ingestion): P5.H3 fail-loud fetch + timeouts + failover liveness + breaker lock`

**Work:** Distinguish fetch-failure from real-zero (sentinel/raise, never silent `{}`) (BUG-28); add HTTP/WS timeouts (BUG-31); reset tick-liveness on failover (BUG-29); close token read/write race via event/notify not 5s poll (BUG-30); per-broker breaker lock (BUG-32); redact 12-hex fingerprint (BUG-33); producer backpressure (BUG-34).

**Acceptance criteria:**
1. A failed NSE/broker fetch is observable (raises/sentinel) and never emits a zero-data signal — test.
2. All outbound HTTP/WS calls have timeouts; failover resets liveness; breaker writes are serialized.
3. No token/secret (incl. fingerprint) reaches any log/alert (redaction test).

#### P5.H4 — Billing / auth / runtime hardening

**Status:** 🔲 Pending
**Branch:** `feat/p5-h4-runtime`
**Files touched:** `services/api/billing/razorpay.py`, `services/api/auth/{tier_guard,api_keys}.py`, `services/api/routers/stream.py`, `services/api/billing/{persistence,gating}.py`, `services/delivery/email/paid_alert_emailer.py`, tests
**Docs triggered:** `CHANGELOG`, `PROBLEM_LOG`
**Commit template:** `fix(runtime): P5.H4 webhook idempotency + rate limits + SSE cap + atomic cap + cursor leaks`

**Work:** Webhook event-id idempotency + atomic subscription+tier transition (BUG-35); rate-limit auth/signup (BUG-37); SSE per-user cap + lower TTL (BUG-38); atomic daily-cap via Valkey INCR-before-send (BUG-36/39); close cursor leaks with `with cursor` (BUG-40). Audits stay INSERT-only (B-CMP-2). `boundary-guardian` first.

**Acceptance criteria:**
1. Duplicate webhook applies once (one audit row); tier transition is atomic — tests.
2. Auth/signup brute-force + SSE flood are rate-limited/capped; daily cap can't exceed under concurrency.
3. No cursor leaks (pooled `with` usage); no UPDATE/DELETE on `audit_log`.

#### P5.H5 — CI trustworthiness

**Status:** 🔲 Pending
**Branch:** `feat/p5-h5-ci`
**Files touched:** `.gitea/workflows/ci.yml`, `.gitea/workflows/advice-filter.yml`, new contract test, tests scaffolds
**Docs triggered:** `CHANGELOG`, `PROBLEM_LOG`, `ARCHITECTURE`
**Commit template:** `ci: P5.H5 run all test dirs + asyncio + lint all services + FastAPI smoke + schema contract`

**Work:** Add jobs running `tests/signals·jugaad·onboarding·analytics·backtest`; add `pytest-asyncio` where async tests are skipped; ruff the 7 unlinted services; FastAPI app smoke (start `build_app()`, hit `/healthz` + a gated route); extend the advice gate to the Ollama path; cross-service schema-contract check (Rust FlowEvent ↔ Python ↔ ClickHouse). (BUG-41) — CI is Gitea-only.

**Acceptance criteria:**
1. Every `tests/*` dir runs in CI; every service is ruff-linted; all green.
2. FastAPI smoke + schema-contract jobs added and green; advice gate covers the Ollama path.
3. A deliberately-broken async signal test now FAILS CI (proves coverage).

#### P5.H6 — Data-layer hardening

**Status:** 🔲 Pending
**Branch:** `feat/p5-h6-data`
**Files touched:** `db/postgres/migrations/003_india_three_tier_down.sql` (new) + index/constraint migration, `db/clickhouse/migrations/*`, tests/db
**Docs triggered:** `CHANGELOG`, `PROBLEM_LOG`, `ARCHITECTURE`
**Commit template:** `fix(db): P5.H6 PG down-migration + indexes + enums + ClickHouse ORDER BY/partition`

**Work:** Add PG `003_*_down.sql`; missing indexes (api_keys(user_id,is_active), founder_alerts(user_id)); CHECK/enum for plan + founder_alerts.tier; ClickHouse ORDER BY lead-with-symbol (oi/gex snapshots), partition max_pain_history, fix bhavcopy nullable sort keys. (BUG-42/43). `migration-reviewer` **before** any DDL lands.

**Acceptance criteria:**
1. `003_*_down.sql` exists + reverses cleanly; `migration-reviewer` passes.
2. New indexes + CHECK/enum present; db tests green; append-only RULE protection untouched.
3. ClickHouse hot queries prune by symbol/expiry (no full scan); nullable-sort-key warning gone.

---

## P5 — Scale: Frontend Excellence Program (forged 2026-06-18, ADR-0032)

> The professional-grade frontend foundations (the founder's primary surface). OSS-first stack additions
> (TanStack Query, react-hook-form+zod, Storybook, Playwright, axe-core). Swiss/light/red. Closes the
> BUG-F* set (PRB-017). These land **before** the cockpit feature pages (P5.5–P5.10), which consume them.

#### P5.F1 — Design system + component library + Storybook

**Status:** 🔲 Pending
**Branch:** `feat/p5-f1-design-system`
**Files touched:** `web/lib/tokens.ts`, `web/app/globals.css`, `web/components/ui/*` (Button/Input/Select/Combobox/Table/Card/Modal/Drawer/Tabs/Badge/Tooltip/Toast/Skeleton/EmptyState/Pagination/Breadcrumb), Storybook config, `web/components/{LockedPanel,ComingSoon}.tsx` (+upgrade CTA)
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(web): P5.F1 design system + primitives + Storybook`

**Work:** Token system (typography/spacing/color `#E4002B`/elevation/radius/motion) + a primitive library with all states (hover/focus/active/disabled/loading/error); Storybook catalog; stable list keys (BUG-F9); upgrade CTA in Locked/ComingSoon (BUG-F13).

**Acceptance criteria:**
1. Primitives exist with documented states in Storybook (builds in CI).
2. Tokens drive all primitives; no ad-hoc inline-style drift introduced.
3. Locked/ComingSoon link to `/pricing`; lists use stable keys.

#### P5.F2 — Data layer (TanStack Query) + universal states + toasts

**Status:** 🔲 Pending
**Branch:** `feat/p5-f2-data-layer`
**Files touched:** `web/lib/query.ts`, `web/components/{SignalFeed,SignalHistory,FilterBuilder,IndicatorPanel}.tsx`, dashboard pages, toast provider
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(web): P5.F2 TanStack Query + loading/error/empty states + toasts`

**Work:** Adopt TanStack Query (cache/dedup/retry/invalidation/optimistic); loading-skeleton / error-with-retry / empty-with-CTA on every data surface (BUG-F6/F10/F14); toast system; fix SSE status-on-toggle (BUG-F1) + Last-Event-ID edge (BUG-F18, verify).

**Acceptance criteria:**
1. Every data surface shows distinct loading / error(retry) / empty states (no blank screens).
2. Mutations surface success/error via toast; failed refetch shows an error, not stale-silent.
3. SSE connection status is correct across live↔EOD toggles.

#### P5.F3 — Error & resilience

**Status:** 🔲 Pending
**Branch:** `feat/p5-f3-resilience`
**Files touched:** `web/app/error.tsx` (new), `web/app/not-found.tsx` (new), per-segment `error.tsx`, `web/lib/sse.ts`, offline banner
**Docs triggered:** `CHANGELOG`
**Commit template:** `feat(web): P5.F3 error boundary + 404 + SSE guards + offline`

**Work:** Root + per-segment error boundaries (500 → inline app chrome, BUG-F15); `not-found.tsx`; try/catch around SSE `onSignal` so a callback crash can't kill the feed (BUG-F4); offline detection + banner; graceful API/SSE-down degrade.

**Acceptance criteria:**
1. A thrown server error renders inside app chrome with a retry, not a blank 500.
2. An SSE callback exception is caught + logged; the stream keeps running.
3. 404 + offline states render cleanly.

#### P5.F4 — Forms + validation

**Status:** 🔲 Pending
**Branch:** `feat/p5-f4-forms`
**Files touched:** `web/components/FilterBuilder.tsx`, settings forms, `web/lib/schemas.ts` (zod, shared with BFF), confirm dialog
**Docs triggered:** `CHANGELOG`
**Commit template:** `feat(web): P5.F4 react-hook-form + zod + destructive confirms`

**Work:** react-hook-form + zod (schema shared with BFF), controlled inputs (fix `defaultValue` hydration, BUG-F5), inline accessible errors, dirty/submitting/success states, confirm dialogs for destructive actions (delete filter, tier change).

**Acceptance criteria:**
1. Forms use controlled inputs + zod validation with inline a11y errors; no hydration mismatch.
2. Destructive actions require confirmation.
3. Submit shows submitting/success/error states.

#### P5.F5 — Accessibility (WCAG 2.1 AA) + responsive

**Status:** 🔲 Pending
**Branch:** `feat/p5-f5-a11y-responsive`
**Files touched:** `web/app/dashboard/layout.tsx`, shell components, tables, `web/app/globals.css`
**Docs triggered:** `CHANGELOG`
**Commit template:** `feat(web): P5.F5 WCAG AA + mobile nav drawer + responsive tables`

**Work:** Focus management on route change (BUG-F8), skip links, keyboard nav, focus-trap, contrast, `prefers-reduced-motion`, ARIA; mobile nav drawer + responsive tables→cards + touch targets (BUG-F7).

**Acceptance criteria:**
1. axe-core: zero criticals across pages; keyboard-only nav works; focus resets on route change.
2. Mobile (≤768px): nav drawer + tables render as cards; no overflow.
3. Reduced-motion respected.

#### P5.F6 — Performance + India formatting

**Status:** 🔲 Pending
**Branch:** `feat/p5-f6-perf-i18n`
**Files touched:** `web/lib/format.ts` (IST/₹/lakh-crore/`NaN`→`—`), virtualized list, lazy routes, `frontend.yml` (budget)
**Docs triggered:** `CHANGELOG`
**Commit template:** `feat(web): P5.F6 web-vitals budget + virtualized lists + IST/₹ formatting`

**Work:** Code-split/lazy routes, virtualized feed/history, memoization, Lighthouse/web-vitals + bundle budget in CI; IST timestamps with label (BUG-F11), ₹ + lakh/crore grouping, `NaN`/`Infinity`→`—` (BUG-F12).

**Acceptance criteria:**
1. All timestamps show IST; numbers use ₹/lakh-crore; no raw `NaN`/`Infinity`.
2. Long lists virtualized; web-vitals/bundle budget enforced in CI.

#### P5.F7 — Frontend testing in CI

**Status:** 🔲 Pending
**Branch:** `feat/p5-f7-fe-testing`
**Files touched:** `web/__tests__/*`, `web/e2e/*` (Playwright), `.gitea/workflows/frontend.yml`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `test(web): P5.F7 component + Playwright E2E + axe a11y in CI`

**Work:** Testing-Library component tests; Playwright E2E (login→founder bootstrap→feed→filter CRUD→admin tier change→settings); axe-core a11y assertions; optional visual regression; wire into `frontend.yml`.

**Acceptance criteria:**
1. Critical-flow Playwright E2E green against a real backend; axe zero criticals.
2. Component coverage for primitives + pages; CI gates on them.

#### P5.F8 — Frontend observability + security headers

**Status:** 🔲 Pending
**Branch:** `feat/p5-f8-observability-sec`
**Files touched:** `web/app/api/*` (CSRF/Origin), `web/middleware.ts` / `next.config` (CSP/headers), `web/lib/api.ts` (SameSite), web-vitals reporter, error tracking
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `BOUNDARIES`
**Commit template:** `feat(web): P5.F8 CSP + CSRF on BFF + SameSite + client error/web-vitals`

**Work:** CSRF/Origin check on BFF mutation routes (BUG-F2); CSP + security headers (X-Frame-Options, Referrer-Policy, HSTS); explicit `SameSite=Strict` session cookie (BUG-F17); self-hosted client error tracking + web-vitals; dependency audit in CI. No client secrets (B-SEC-1).

**Acceptance criteria:**
1. BFF mutations reject cross-origin/forged requests (CSRF/Origin test).
2. CSP + security headers present; session cookie `SameSite=Strict`; no client secret in the bundle.
3. Client errors + web-vitals reported; dependency audit runs in CI.

---

## P5 — Scale: local founder run path (forged 2026-06-18)

> Forged via `/flow-forge "local founder run path"` to resolve **PRB-009 (S1)** + **PRB-010 (S2)** — the web dashboard had no runnable local path and the founder (Tier 0) could not log in. Governed by existing **ADR-0025** (frontend stack / Authentik BFF SSO) + **ADR-0024** (build-complete, not launched) — **no new ADR** (these are DX/runnability, not an architectural change). Boundary-cleared (boundary-guardian): ALLOW on all items; cautions wired below. **One commit per step.**

#### P5.1 — Containerize + launch the FastAPI API

**Status:** 🔲 Pending
**Branch:** `feat/p5-1-api-container`
**Files touched:**
- `docker/Dockerfile.api` (new — uvicorn entry over `services.api.app:build_app --factory`)
- `docker/requirements-api.txt` (new — fastapi, uvicorn, psycopg2-binary, redis, clickhouse-connect, httpx)
- `docker-compose.yml` (new `api` service)
- `op` (new `api` dispatch: up | logs | shell)
- `tests/api/test_local_run_path.py` (startup smoke)
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `FLOW`, `PLAYBOOK`
**Commit template:** `feat(api): P5.1 containerize FastAPI api service + op api`

**Work:**
Add `docker/Dockerfile.api` running `uvicorn services.api.app:build_app --factory --host 0.0.0.0 --port 8000`. Add an `api` service to `docker-compose.yml` that `depends_on` postgres/valkey/clickhouse/authentik (condition: service_healthy where available), publishes `8000:8000`, and reads its env from `.env` (the keys added 2026-06-18: `SESSION_SECRET`, `DASHBOARD_ORIGIN`, `OP_API_BASE`, `AUTHENTIK_*`, `COOKIE_SECURE`, `FOUNDER_USER_IDS`). Add an `op api` command (up/logs/shell) mirroring the `op jugaad` pattern. No app-logic change — pure infrastructure over already-tested `build_app()`.

**Acceptance criteria:**
1. `op api` (≈ `docker compose up -d api`) starts the server; `curl localhost:8000/healthz` → `{"status":"ok"}`.
2. The `api` service `depends_on` postgres/valkey/clickhouse/authentik and reads the dashboard/auth env keys; `docker compose config` validates and the image builds.
3. Port 8000 is published by the container; the host-side port-8000 collision is documented in `docs/TUTORIAL.md` troubleshooting.

#### P5.2 — API runnability hardening: fail-clear env + mount signup/billing

**Status:** 🔲 Pending
**Branch:** `feat/p5-2-api-assembly`
**Files touched:**
- `services/api/app.py` (clear startup errors; mount signup + billing routers)
- `tests/api/test_local_run_path.py` (env-validation + routers-mounted cases)
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(api): P5.2 fail-clear env validation + mount signup/billing routers`

**Work:**
Wrap `build_app()` env reads so a missing `SESSION_SECRET` or empty/`*` `DASHBOARD_ORIGIN` raises a **clear** `RuntimeError` naming the variable + the fix (not a raw `KeyError`/`ValueError`). Mount `create_signup_router` and `create_billing_router` with their wired backends (`TrialOnboarding`, `RazorpayBillingService`) — **additive only**; every existing per-route tier gate is preserved (B-CMP-3, ADR-0027 precedent from FE3.1's filters mount).

**Acceptance criteria:**
1. Missing `SESSION_SECRET` → `RuntimeError` naming the var + remediation, not a bare `KeyError` (app.py:104).
2. Empty/`*` `DASHBOARD_ORIGIN` → a clear config error (B-SEC-1, app.py:143).
3. `/api/v1/signup/trial` and `/billing/*` are reachable (mounted); per-route tier gating unchanged — a trial caller is still gated server-side (B-CMP-3), verified by test.

#### P5.3 — Authentik OIDC blueprint + founder (Tier 0) bootstrap

**Status:** 🔲 Pending
**Branch:** `feat/p5-3-authentik-founder`
**Files touched:**
- `blueprints/authentik/optionpulse-oidc.yaml` (new — OAuth2/OIDC provider + application)
- `docker-compose.yml` (mount the blueprint into authentik + authentik-worker)
- `services/api/auth/tier_guard.py` (no logic change expected; covered by test)
- `tests/api/test_local_run_path.py` (founder-bootstrap cases)
- `docs/TUTORIAL.md` (founder-bootstrap section)
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `MEMORY`
**Commit template:** `feat(auth): P5.3 Authentik OIDC blueprint + founder bootstrap`

**Work:**
Add an Authentik blueprint that provisions the OptionPulse OAuth2/OIDC provider + application (`client_id=optionpulse`, redirect URI from `AUTHENTIK_REDIRECT_URI`) so `/auth/login` issues a redirect — killing `auth_unavailable` without manual admin-UI clicks. **The `client_secret` MUST be an `!env`/secret-manager reference, never a literal in the file (B-SEC-1).** Document the founder bootstrap: `FOUNDER_USER_IDS` is the **authoritative** gate (`TierGuard` checks env before the DB, tier_guard.py:66) — after first SSO login, read your Authentik `sub` from `/auth/me`, set `FOUNDER_USER_IDS=<sub>`, restart `api`, re-login → `founder`. An optional DB seed row (`users.tier='founder'`) is belt-and-suspenders only, documented as a one-shot `psql` snippet — **not** a numbered migration (if later promoted to one, run `migration-reviewer` + add a rollback, B-OPS-1). The Authentik claim must NOT short-circuit server-side tier re-derivation (B-CMP-3).

**Acceptance criteria:**
1. After `op up` + `op api`, `/auth/login` returns a 307 redirect to Authentik (no `auth_unavailable`); the blueprint applies automatically.
2. `blueprints/authentik/optionpulse-oidc.yaml` contains **no literal** `client_secret` — resolved via `!env` / secret manager (B-SEC-1); guard-edit hook does not flag it.
3. Setting `FOUNDER_USER_IDS=<authentik sub>` resolves that user to `founder` via `TierGuard`; tier is still re-derived server-side and fails closed (B-CMP-3).
4. `test_local_run_path` asserts env-listed id → `founder` and an unknown id → `trial_expired` (fail-closed).

#### P5.4 — Landing-page login link + client tutorial

**Status:** 🔲 Pending
**Branch:** `feat/p5-4-login-link-tutorial`
**Files touched:**
- `web/app/page.tsx` (visible "Log in" / "Open dashboard" link → `/login`)
- `web/__tests__/landing_login_copy.test.ts` (descriptive-only copy assertion)
- `docs/TUTORIAL.md` (finalize — drafted in this forge)
- `ONBOARDING.md` (pointer to the tutorial)
**Docs triggered:** `CHANGELOG`, `MEMORY`
**Commit template:** `feat(web): P5.4 landing login link + docs/TUTORIAL.md client tutorial`

**Work:**
Add a visible navigation link ("Log in" / "Open dashboard") to `web/app/page.tsx` pointing at `/login`, so there is a clickable way into the app. Anchor text + surrounding copy must be **navigational only** and pass `web/lib/advice_copy_check.ts` + the vitest copy battery (B-AI-1 — no "bullish/bearish/buy/target/should"). Finalize `docs/TUTORIAL.md` (drafted in this forge) and add an `ONBOARDING.md` pointer to it.

**Acceptance criteria:**
1. The landing page renders a visible login/dashboard link to `/login`.
2. The anchor + surrounding copy pass `advice_copy_check.ts` + the vitest copy battery (B-AI-1); frontend CI green.
3. `docs/TUTORIAL.md` covers: what OptionPulse is, prerequisites, `op up`, founder login (incl. the founder bootstrap), a dashboard tour, the `op term` CLI, and troubleshooting (`auth_unavailable`, port-8000 collision).
4. `make doctor` returns INV-1..INV-12 green after docs sync.

---

## P5 — Scale: Founder Cockpit UI (forged 2026-06-18, ADR-0029)

> The complete web cockpit the founder uses daily (CLI is fallback), polished enough to open to the public later. **Swiss / International light theme, single red accent** (`#E4002B`) — the saved FE1 UI direction. Governed by **ADR-0029** (extends ADR-0025 frontend stack; ADR-0027 mutation pattern for admin writes). **Depends on P5.1–P5.4** (the dashboard must run + log in first). Boundary-cleared: SSR fail-closed tier gating (B-CMP-3), BFF no-client-secrets (B-SEC-1), INSERT-only audit on admin writes (B-CMP-2), descriptive-only copy (B-AI-1). OSS-first viz (Recharts, MIT). **One commit per step.**

#### P5.5 — App shell + sidebar nav + overview home

**Status:** 🔲 Pending
**Branch:** `feat/p5-5-app-shell`
**Files touched:**
- `web/app/dashboard/layout.tsx` (replace 3-link bar with full shell)
- `web/app/dashboard/page.tsx` (new — overview home)
- `web/components/shell/{Sidebar,TopBar,SymbolSwitcher,UserMenu,CommandPalette}.tsx` (new)
- `web/app/globals.css` (extend design tokens), `web/__tests__/shell_copy.test.ts`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(web): P5.5 app shell + sidebar + overview home`

**Work:**
Replace the thin top-nav with a real Swiss app shell: a left sidebar (market views + a Tier-0 "Founder" group: Brokers, System, Admin), a top bar (symbol switcher, command palette, user menu, tier badge), and a responsive drawer. Add a `/dashboard` **overview home** unifying a market snapshot, the live-feed widget, and key indicator tiles. Chrome only — every route stays independently SSR tier-gated (the shell grants no access, B-CMP-3); all copy descriptive-only (B-AI-1).

**Acceptance criteria:**
1. `/dashboard` renders an overview home (snapshot + live feed + indicator tiles); sidebar links every view + a founder-only group (hidden for non-founder, server-resolved).
2. Shell is responsive (sidebar collapses to a drawer ≤ 768px); a11y intact (landmarks, focus, ARIA).
3. Shell grants no access — each route re-derives tier server-side; copy passes `advice_copy_check` + vitest; frontend CI green.

#### P5.6 — Charts + data-viz (Recharts)

**Status:** 🔲 Pending
**Branch:** `feat/p5-6-charts`
**Files touched:**
- `web/package.json` (add `recharts`)
- `web/components/charts/{TrendChart,OIHeatmapChart,OptionChainViz}.tsx` (new)
- `web/app/dashboard/indicators/page.tsx` + `heatmap` + `option-chain` (upgrade to charts)
- `services/api/routers/dashboard.py` + `services/api/readers.py` (tier-gated time-series read endpoints)
- `tests/api/test_dashboard_history.py`, `web/__tests__/charts_copy.test.ts`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(web): P5.6 Recharts time-series + heatmap/option-chain viz`

**Work:**
Add Recharts (MIT). Build time-series charts (VIX/PCR/GEX trend, max-pain evolution) and turn the OI-heatmap + option-chain into real visualizations. Add **read-only** tier-gated history endpoints over existing ClickHouse derived state (no new data source — B-DATA-1; ADR-0023 allowlist still gates what reaches paid). Trial/anon keep locked teasers (B-CMP-3).

**Acceptance criteria:**
1. Indicators page shows time-series charts (not just scalars); heatmap + option-chain render as visualizations.
2. History endpoints are tier-gated server-side; trial/anon get the locked view (no paid numerics in DOM/hydration, B-CMP-3).
3. No new data source; chart labels/copy pass `advice_copy_check`; frontend + api CI green.

#### P5.7 — Founder ops panel (Tier-0 only)

**Status:** 🔲 Pending
**Branch:** `feat/p5-7-founder-ops`
**Files touched:**
- `web/app/dashboard/brokers/page.tsx`, `web/app/dashboard/system/page.tsx` (new, founder-gated)
- `web/components/ops/{BrokerStatus,SystemHealth}.tsx` (new)
- `services/api/routers/founder_ops.py` (new — `require_tier('founder')`), mounted in `build_app()`
- `tests/api/test_founder_ops.py`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `MEMORY`
**Commit template:** `feat(web): P5.7 founder ops panel — broker + system health`

**Work:**
Tier-0-only surfaces: 7-broker/jugaad token status (live/expiring — reuse the jugaad status surface, **redacted**, B-SEC-1) and ingestion/system health (data freshness, queue depth, last-signal age, ClickHouse/Valkey up). New `require_tier('founder')` **read-only** endpoints (no broker mint/trading from the UI — PRB-008 mint stays env-gated). Non-founder never sees these routes (server-resolved, fail-closed B-CMP-3).

**Acceptance criteria:**
1. Founder sees broker token status (7 brokers) + system/ingestion health; values are read-only.
2. Endpoints are `require_tier('founder')`; a paid/trial/anon caller is denied server-side (fail-closed).
3. No secret/token text reaches the UI or its JSON (redaction, B-SEC-1); tests cover founder-allow + non-founder-deny.

#### P5.8 — Subscriber / admin surfaces (founder-only)

**Status:** 🔲 Pending
**Branch:** `feat/p5-8-admin`
**Files touched:**
- `web/app/dashboard/admin/{users,billing,audit}/page.tsx` (new, founder-gated)
- `web/components/admin/{UserTable,TierControl,AuditLogView}.tsx` (new) + BFF route handlers `web/app/api/admin/*`
- `services/api/routers/admin.py` (new — `require_tier('founder')`), mounted in `build_app()`
- `tests/api/test_admin_router.py`, `web/__tests__/admin_copy.test.ts`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `BOUNDARIES`
**Commit template:** `feat(web): P5.8 subscriber/admin surfaces (founder-only)`

**Work:**
Founder-only: subscriber list + tier view, manual tier upgrade/downgrade, subscription/billing overview, audit-log viewer. Writes follow the ADR-0027 BFF pattern (re-derive tier server-side, never trust a client tier). **Every tier change writes through `ComplianceStore.audit()` INSERT-only** (B-CMP-2 — never UPDATE/DELETE `audit_log`); actor = verified session; founder-gated server-side (B-CMP-3).

**Acceptance criteria:**
1. Founder can list users, view tiers/subscriptions, and change a user's tier; non-founder is denied server-side.
2. Each tier change appends exactly one INSERT to `audit_log` via `ComplianceStore.audit()` (B-CMP-2); no UPDATE/DELETE.
3. No client-supplied tier is trusted on write (B-CMP-3); copy passes `advice_copy_check`; api + frontend CI green.

#### P5.9 — Settings + account

**Status:** 🔲 Pending
**Branch:** `feat/p5-9-settings`
**Files touched:**
- `web/app/dashboard/settings/{profile,api-keys,alerts,export}/page.tsx` (new)
- `web/components/settings/*` (new) + BFF routes
- `services/api/routers/api_keys.py` (mount in `build_app()`), prefs endpoint(s)
- (optional) `db/postgres/migrations/004_user_prefs.sql` + `*_down.sql` — only if a writable-prefs store is needed; run `migration-reviewer` first (B-OPS-1)
- `tests/api/test_settings.py`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(web): P5.9 settings + account (profile, API keys, prefs, export)`

**Work:**
Profile, API keys (reuse the P3.6 `api_keys` router — mount it), **writable** alert/delivery preferences, and data export (CSV/JSON). If writable prefs need a table, ship a **reversible** migration (`migration-reviewer` first; `status_attestations`/`audit_log` stay append-only, B-CMP-2). All writes BFF-proxied, owner-scoped from the session (B-SEC-1/B-CMP-3).

**Acceptance criteria:**
1. Founder/paid can view+rotate API keys, edit delivery prefs (persisted), and export their data; owner-scoped server-side.
2. Any new migration is reversible with a rollback + passes `migration-reviewer` (B-OPS-1); append-only tables untouched (B-CMP-2).
3. No client secrets (B-SEC-1); copy passes `advice_copy_check`; CI green.

#### P5.10 — Cockpit validation + docs sync + exit

**Status:** 🔲 Pending
**Branch:** `feat/p5-10-cockpit-validation`
**Files touched:**
- `web/__tests__/*`, `tests/e2e/test_cockpit_e2e.py`
- `docs/CHANGELOG.md` · `docs/ARCHITECTURE.md` · `docs/TUTORIAL.md` (cockpit tour) · `docs/FLOW.md` · `docs/MEMORY.md`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `TUTORIAL`, `FLOW`, `MEMORY`
**Commit template:** `feat(web): P5.10 cockpit validation + docs sync`

**Work:**
End-to-end + a11y + responsive validation; the `advice_copy_check` vitest battery over all new cockpit copy (B-AI-1); update `docs/TUTORIAL.md` with the cockpit tour. Sync the docs the CONTROLLER matrix names; verify INV-1..INV-12 green.

**Acceptance criteria:**
1. e2e covers founder cockpit happy-path (overview → charts → ops → admin tier-change audited → settings) + non-founder denial.
2. All new copy passes `advice_copy_check` (B-AI-1); a11y + responsive checks green; frontend + api CI green.
3. `make doctor` returns INV-1..INV-12 green; `docs/TUTORIAL.md` covers the cockpit.

---

---

## P5 — Capstone: End-user Usage Manual (forged 2026-06-18, ADR-0033)

> Like Photoshop ships tutorials after install: the finished product needs a **how-to-use** manual. Runs
> **last** (documents the finished cockpit). Establishes the any-project Definition-of-Done standard.

#### P5.11 — End-user Usage Manual + reusable `/usage-manual` skill

**Status:** 🔲 Pending (a first draft of `docs/USER_MANUAL.md` + the `/usage-manual` skill landed 2026-06-18; refresh here against the finished cockpit)
**Branch:** `feat/p5-11-usage-manual`
**Files touched:** `docs/USER_MANUAL.md`, `.claude/skills/usage-manual/SKILL.md`, `CLAUDE.md` (Definition of Done), `docs/CONTROLLER.md`, `docs/CHANGELOG.md`
**Docs triggered:** `CHANGELOG`, `CONTROLLER`, `MEMORY`
**Commit template:** `docs(manual): P5.11 end-user usage manual + /usage-manual skill (DoD, ADR-0033)`

**Work:** Run `/usage-manual` to (re)generate `docs/USER_MANUAL.md` against the finished product — every surface (web UI cockpit pages, `op` CLI, `op term` founder terminal, `op jugaad` shortcuts) with task recipes, per-tier capabilities, and troubleshooting; descriptive-only (B-AI-1), synthetic credentials only (B-SEC-1). Keep the portable `/usage-manual` skill current. Definition-of-Done convention recorded in `CLAUDE.md` + ADR-0033; manual registered in CONTROLLER (INV-9).

**Acceptance criteria:**
1. `docs/USER_MANUAL.md` documents web UI + `op` CLI + `op term` + `op jugaad` with task recipes; every listed command/page exists; passes `advice_copy_check` (B-AI-1).
2. `/usage-manual` skill regenerates the manual and drops cleanly into a second repo (any-project reusability).
3. CLAUDE.md DoD line present; manual registered in CONTROLLER; `make doctor` INV-1..INV-12 green.

---

## P5 — God-Tier batch: execution hand-off · AI provider swap · observability · calibration · god-mode (forged 2026-06-18, ADR-0034/0035/0036/0037; upgraded to PRODUCTION grade 2026-06-18, ADR-0038)

> Tier-0 founder capabilities that make OptionPulse a daily-driver god-tier cockpit: act on your own
> signals (paper-default, manual-confirm, multi-broker — **never** auto-execute, **no** subscriber path),
> swap local↔online AI with one env var, see the whole pipeline (logs/metrics/traces), self-tune
> detection thresholds from backtest win-rate (**which never surfaces**), and harden god-mode + the hot
> path.
>
> **PRODUCTION SPECS (ADR-0038, money-core-first).** The first forge pass landed these as
> `NotImplementedError` scaffolds — each step below is the **production** spec that replaces the stub
> bodies in place. Execution order is **money-core-first**: prerequisites **A1 = P5.H5** (CI runs every
> test dir) and **A2 = P5.H2** (shared `thresholds.toml` + BUG-24/25 — ✅ landed) first, then the edge
> core **G1 → G2 → G6 → G5**, then the platform **G3 → G4 → G7**, then **G8** validation. Each step is
> implemented → tested (cargo/pytest) → committed; no step ships a stub. Hard guardrails unchanged: no
> "make money" copy, no auto-execution, win-rate never surfaces, no `PAID_CLEARED_SOURCES` bypass, no
> single-vendor lock-in.

#### P5.G1 — Production backtest + order-intent + paper-trade (B1 + B2)

**Status:** 🔲 Pending — **depends on A2/P5.H2** (shared `thresholds.toml` ✅ landed) and A1/P5.H5 (CI runs `tests/backtest` + `tests/execution`)
**Branch:** `feat/p5-g1-order-intent-paper`
**Files touched:**
- `services/backtest/cost_model.py` (new — `FnoCostModel`: STT, brokerage, exchange txn, SEBI fee, stamp duty, 18% GST, slippage bps, lot size)
- `services/backtest/engine.py` (replay 5→~11 signals; net-of-cost P&L in `_attribute`; parameterized ClickHouse query — kill injection at `engine.py:155`; `run()` takes an explicit `Thresholds`; `summary_stats` gains `algo_version` + `thresholds_hash`)
- `services/backtest/__main__.py` (`--walk-forward IN OUT STEP`, non-overlapping in/out)
- `services/execution/{order_intent.py,paper_book.py}` (replace stubs — `OrderIntent.__post_init__` founder-gate + `mode∈{paper,handoff}` + advice-filter; `PaperBook` realized+unrealized P&L via the same `FnoCostModel`)
- `db/clickhouse/migrations/004_execution_paper.sql` (land the `paper_trade_book` half — no ADR blocker)
- `tests/backtest/`, `tests/execution/`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(execution): P5.G1 production backtest + order-intent + paper-trade`

**Work:**
Make the backtest trustworthy, then build paper-trading on it. Add an India F&O **`FnoCostModel`** (STT 0.0625% sell-side options / 0.125% futures, ₹20/order brokerage, exchange + SEBI + stamp + 18% GST, configurable slippage, lot size from `bhavcopy_daily.lot_size`) and wire it into P&L attribution. Extend replay from 5 to **~11** signals derivable from stored columns (OI_DRAIN, MAX_PAIN_DIVERGENCE, DELIVERY_SPIKE, FII_CAPITULATION/ACCUMULATION, INDIA_VIX_THRESHOLD, EXPIRY_SETUP) with a code-commented **exclusion list** for the un-replayable ones (GEX_* 30d TTL, SWEEP needs ticks, alt-data feeds). Parameterize the ClickHouse query (kill the injection at `engine.py:155`); add `algo_version` + `thresholds_hash` for reproducibility; add walk-forward windows. Then implement the unified `OrderIntent` (founder-gated, `mode∈{paper,handoff}` so live/auto are unrepresentable, advice-filtered) and the `PaperBook` (hypothetical fills + realized/unrealized P&L via the **same** `FnoCostModel`). **Tier-0 only; zero real orders; paper is default** (ADR-0034). `_HIT_DIRECTION` stays internal (never serialized).

**Acceptance criteria:**
1. Net P&L for a fixture trade equals `(exit−entry)×lot×qty − FnoCostModel.total()` to the paisa (hand-computed STT+GST unit test); backtest replays ≥11 signals and the documented non-replayable set fires no detector.
2. No string-interpolated SQL remains in `engine.py` (a `"…'; DROP"` date binds as a literal); two identical runs produce byte-identical `summary_stats` incl. `thresholds_hash`.
3. `OrderIntent` rejects `mode=live/auto`, bad sides, and non-founder callers (fail-closed, B-CMP-3); `PaperBook.running_pnl` matches the cost engine; **no** `place_order`/`submit`/`transmit` symbol exists in `services/execution` (grep test).
4. `paper_trade_book` is append-only MergeTree with a paired `_down.sql`; passes `migration-reviewer`; `mode` enum excludes live/auto.

#### P5.G2 — Multi-broker manual-confirm hand-off (no auto-exec)

**Status:** 🔲 Pending
**Branch:** `feat/p5-g2-multibroker-handoff`
**Files touched:**
- `services/execution/broker_handoff.py` (new — `OrderIntent` → pre-filled ticket)
- `services/execution/broker_targets/*.py` (new — per-broker ticket pre-fill: kite/upstox/dhan/fyers/angel/shoonya/alice)
- `tests/execution/test_handoff.py`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(execution): P5.G2 multi-broker manual-confirm hand-off (no auto-exec)`

**Status:** 🔲 Pending — **depends on P5.G1** (`OrderIntent`)
**Files touched (production):** `services/execution/broker_handoff.py` (`build_handoff` + `_select_live_broker` failover); `services/execution/broker_targets/{upstox,fyers,angel,shoonya,alice}.py` (REST-order-payload `make_ticket`, **never POSTed**), `{kite,dhan}.py` (canonical structured params — no published deep-link); `db/clickhouse/migrations/004_execution_paper.sql` (land the `order_intent_log` half — ADR-0034 Accepted); `tests/execution/test_handoff.py`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`

**Work (production — REST-shaped + paper-first, founder's choice):**
Turn an `OrderIntent` into a **manual-confirm hand-off**. `_select_live_broker` iterates `BROKER_KEYS`, probes each broker's jugaad session health (reuse `services/jugaad/`), picks the **first live** one with failover (**never Kite-only**), and **raises loudly when none is live** — it never silently defaults. For the 5 brokers with order APIs (Upstox/Fyers/Angel/Shoonya/Alice), `make_ticket` builds the **exact REST order payload shaped to that SDK** (symbol token, transaction_type, qty, order_type) — returned as **data the founder reviews and fires manually inside the broker app**; Kite/Dhan get canonical structured params. **OptionPulse never submits the order** (no `place_order`/`submit`/`transmit` anywhere — grep-tested). Tier-0 founder-only; **no subscriber path**. Writes an append-only `order_intent_log` audit row (not the regulated Postgres `audit_log`). Implements ADR-0034 (manual-confirm; multi-broker failover; crosses B-SCOPE-1, never B-CMP-1).

**Acceptance criteria:**
1. Hand-off works across all 7 brokers; `_select_live_broker` fails over in `BROKER_KEYS` order and raises when none live; never references a Kite-only constant.
2. No `place_order`/`submit`/`transmit` symbol exists anywhere in `services/execution` (grep test); `build_handoff` returns a pre-fill payload only.
3. Hand-off is Tier-0 founder-gated, fail-closed; no subscriber (Tier 1/2) caller can reach it.
4. The hand-off object carries mechanical params only; the advice filter passes on the full object (B-AI-1). `order_intent_log` is append-only with a rollback; `mode` enum excludes live/auto; passes `migration-reviewer`.

#### P5.G3 — Multi-provider online↔local AI narrative swap

**Status:** 🔲 Pending
**Branch:** `feat/p5-g3-ai-multiprovider`
**Files touched:**
- `services/enrichment/narrative_backends/base.py` (new — backend interface)
- `services/enrichment/narrative_backends/ollama_backend.py` (new — local 2B/3B via Ollama)
- `services/enrichment/narrative_backends/anthropic_backend.py` (new — online, latest Claude models)
- `services/enrichment/narrative_backends/registry.py` (new — `NARRATIVE_BACKEND` selector)
- `tests/enrichment/test_narrative_swap.py`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(enrichment): P5.G3 multi-provider AI narrative swap (stub|ollama|anthropic)`

**Status:** 🔲 Pending — **fix BUG-18 first** (the filter is the router's safety net)
**Files touched (production):** `services/enrichment/advice_filter.py` (BUG-18 NFKC normalize + zero-width strip + contiguous-variant check); `services/enrichment/narrative_backends/{base,registry,ollama_backend,anthropic_backend}.py` + new `stub_backend.py` + `resilience.py` (backoff + circuit-breaker); `services/enrichment/narrative.py` (replace the hardcoded `if self._backend=="ollama"` with `get_backend()` behind one B-AI-1 chokepoint); `tests/enrichment/test_narrative_swap.py`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`

**Work (production):**
First fix **BUG-18**: normalize the advice-filter input (`unicodedata.normalize("NFKC", …)` + strip zero-width chars + test high-risk tokens against a punctuation-stripped contiguous variant) so `bull‍ish`/full-width/confusable bypasses are caught. Then implement the **provider registry**: `NARRATIVE_BACKEND=stub|ollama|anthropic`, instances memoized (circuit-breaker state persists), **stub-backed result on miss** (B-AI-2); a new provider is `register_backend(...)` + one env var (no branch edits). `anthropic_backend` uses `AsyncAnthropic()` with `model="claude-opus-4-8"`, adaptive thinking only (**no** `temperature`/`top_p`/`top_k`/`budget_tokens`/prefill), key from `ANTHROPIC_API_KEY` via the SDK — never read/held/logged (B-SEC-1); handles `stop_reason=="refusal"`. Per-provider exponential backoff + circuit-breaker + `asyncio.wait_for` timeout replace the hardcoded `3×5s` sleep. Wire `narrative.py` so the orchestration wrapper is the **one B-AI-1 chokepoint**: compute the stub first, run the backend, and `FILTER.check()` the **exact final string** of every path — on any exception/empty/filter-fail return the deterministic stub. Implements ADR-0035.

**Acceptance criteria:**
1. `get_backend("anthropic"|"ollama"|"bogus"|None)` resolves correctly (unknown/unset → stub-backed); `register_backend("x",f)` then `get_backend("x")` works with **no** branch edit (no-lock-in proof).
2. Each backend mocked to return a directive string → caller returns the deterministic **stub**, never the directive text; `FILTER.check` passes on the return value; captured logs contain no `ANTHROPIC_API_KEY` value.
3. The filter rejects `bull‍ish`, full-width and NFKC-confusable variants; benign text still passes (BUG-18).
4. A backend raising / timing out / circuit-open returns the stub within `timeout`, never raises (B-AI-2); no key appears client-side or in logs (B-SEC-1).

#### P5.G4 — Backend observability (logs/metrics/tracing)

**Status:** 🔲 Pending
**Branch:** `feat/p5-g4-observability`
**Files touched:**
- `services/observability/logging.py` (new — shared structlog JSON helper)
- `services/observability/metrics.py` (new — Prometheus `/metrics`)
- `services/observability/tracing.py` (new — OpenTelemetry span propagation)
- `deploy/observability/docker-compose.observability.yml` (new — Grafana/Loki/Tempo)
- `tests/observability/`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(observability): P5.G4 structured logs + Prometheus metrics + OTel tracing`

**Status:** 🔲 Pending
**Files touched (production):** `services/observability/{logging,metrics,tracing}.py`; `services/ingestion/main.py` (replace plaintext `basicConfig`), enrichment, delivery wiring; classifier W3C `traceparent` on Kafka produce/consume; `deploy/observability/docker-compose.observability.yml` + `prometheus.yml`/`loki`/`promtail`/`tempo`/grafana provisioning; `tests/observability/`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`

**Work (production):**
Implement `structlog` JSON logging with a trace-id processor; a Prometheus private `CollectorRegistry` with a `STAGE_LATENCY` histogram + `STAGE_EVENTS` counter and a `/metrics` ASGI app; OTel `TracerProvider` + OTLP exporter (endpoint from env, **no** paid default) with `inject_context`/`extract_context` for **Kafka-header trace propagation** so one trace id spans **ingest → classify → enrich → confidence → deliver**. **Unify `STAGES`** to that single 5-stage tuple defined once in `metrics.py` and imported by `tracing.py` + `profiling.py` (today metrics has 4, tracing 5). Harden the compose: pin every image to `name:ver@sha256:digest`, add `deploy.resources.limits`, provision Grafana datasources, take the admin password from env/secret (B-SEC-1), bind to the internal network only. Implements ADR-0036.

**Acceptance criteria:**
1. `get_logger("x").info("e", k="v")` emits one parseable JSON line incl. `level`, ISO/UTC `timestamp`, and a `trace_id` when a span is active.
2. `GET /metrics` returns 200 (Prometheus exposition type) with `optionpulse_stage_latency_seconds` + `optionpulse_stage_events_total` for all 5 unified stages.
3. A span started in ingestion, propagated via `inject_context`→Kafka header→`extract_context`, shares one `trace_id` end-to-end; `metrics.STAGES`/`tracing`/`profiling.PIPELINE_STAGES` are the identical tuple (import-equality test).
4. `docker compose -f deploy/observability/… config` validates; every image has a `@sha256:` digest + resource limits; no plaintext secret in the file (B-SEC-1).

#### P5.G5 — Internal self-tuning confidence calibration

**Status:** 🔲 Pending
**Branch:** `feat/p5-g5-confidence-calibration`
**Files touched:**
- `services/signals/calibration/calibrator.py` (new — win-rate → threshold tuning, internal-only)
- `services/signals/calibration/config.py` (new — reads/writes the shared `thresholds.toml`, P5.H2)
- `db/clickhouse/migrations` (new — `confidence_calibration_history`, append-only)
- `tests/signals/test_calibration.py`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(signals): P5.G5 internal self-tuning confidence calibration (win-rate never surfaces)`

**Status:** 🔲 Pending — **depends on A2/P5.H2** (shared `thresholds.toml` ✅ landed; multipliers already load from config) and P5.G1 (backtest win-rate source)
**Files touched (production):** `services/signals/calibration/calibrator.py` (`calibrate_thresholds`); `services/signals/calibration/config.py` (✅ loader landed in A2 — add the *write*/version-bump path); `db/clickhouse/migrations/005_confidence_calibration.sql` (+ `_down.sql`); `tests/signals/test_calibration.py` (unskip + implement)
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`

**Work (production):**
`calibrate_thresholds(backtest_results)` reads `hit_rate_positive` (from `services/backtest`) **as a local variable only**, maps win-rate → a detection-**threshold** nudge (e.g. OI_SPIKE 5×→6× when noisy), writes the new threshold back into the shared `thresholds.toml` and **bumps its `version`**, and persists a row to `flow.confidence_calibration_history` containing **only** `signal_type, old_threshold, new_threshold, sample_n, calibrated_at` — **there is no `win_rate` column**. The return type is a `{signal_type→threshold}` dict with **no** win-rate key. The guarantee is *structural*: the only persistence sink has no column able to hold the number and the only return type can't carry it, so it **cannot** reach any alert/narrative/API/CLI/UI (ADR-0037; B-AI-1 + B-CMP-1, hard). Requires ADR-0037 Accepted (✅) before the migration lands.

**Acceptance criteria:**
1. Win-rate appears only as a local in `calibrator.py`; a regex over the generated INSERT finds none of `win_rate|accuracy|expectancy|hit_rate`, and the returned dict has no such key.
2. Calibration changes detection thresholds; `ConfidenceEngine.compute` output for fixed inputs is **identical** pre/post a calibration run.
3. Multipliers + thresholds load from `thresholds.toml` (proves the A2/H2 dependency), not constants.
4. `confidence_calibration_history` is append-only MergeTree (latest row per signal_type wins) with a rollback; passes `migration-reviewer`.

#### P5.G6 — Founder god-mode access (deployed + local)

**Status:** 🔲 Pending
**Branch:** `feat/p5-g6-godmode-access`
**Files touched:**
- `services/api/auth/godmode.py` (new — extends `TierGuard` / `FOUNDER_USER_IDS`)
- `tests/api/test_godmode_access.py`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(api): P5.G6 founder god-mode access (deployed + local, fail-closed)`

**Status:** 🔲 Pending — consumed by P5.G1 (`OrderIntent` founder-gate) and P5.G2 (hand-off gate), so build early in the edge core
**Files touched (production):** `services/api/auth/godmode.py` (thin wrapper over `TierGuard`); `tests/api/test_godmode_access.py`; `.env.example` + `docs/TUTORIAL.md` (founder bootstrap doc)
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`

**Work (production):**
`is_founder(user_id, tier_guard)` = `tier_guard.get_user_tier(user_id)=="founder"`, wrapped so any exception → `False` (fail-closed, B-CMP-3); `grant_godmode_access` uses the **same code path deployed and local**. Single identity source stays `TierGuard._founder_ids` (`FOUNDER_USER_IDS`). **BUG-11/12 are a config bridge, not code:** document `FOUNDER_USER_IDS=<authentik-sub-uuid>` as canonical (the comma-list holds local `"1"` **and** the prod UUID at once), with an optional documented Postgres founder seed. God-mode is **read** access only — it must **never** reference or relax `PAID_CLEARED_SOURCES` on subscriber delivery, and **no string** asserts ToS-immunity (B-DATA-1). Builds on ADR-0003 + ADR-0015.

**Acceptance criteria:**
1. The founder resolves Tier-0 in both deployed and local via the same `grant_godmode_access` path (test both `FOUNDER_USER_IDS="1"` and a UUID).
2. `godmode.py` does not import the delivery allowlist; `PAID_CLEARED_SOURCES` gating on subscriber delivery is provably unreachable from god-mode (B-DATA-1).
3. No code/doc/comment in `godmode.py` asserts founder ToS-exemption (advice-filter + literal-string test).
4. Non-founder / unknown-UUID / DB-error → `False`, fail-closed (B-CMP-3).

#### P5.G7 — Performance: hot-path profiling + cache-strategy hardening

**Status:** 🔲 Pending
**Branch:** `feat/p5-g7-perf-hotpath`
**Files touched:**
- `services/perf/profiling.py` (new — per-stage hot-path profiler)
- `services/perf/cache_strategy.py` (new — TTL/keyspace review, stampede guard, NSE negative-cache)
- `tests/perf/test_cache_strategy.py`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`
**Commit template:** `feat(perf): P5.G7 hot-path profiling + cache-strategy hardening (reuses Valkey)`

**Status:** 🔲 Pending — folds in the ingestion-integrity (H3) + data-layer (H6) fixes that share this surface
**Files touched (production):** `services/perf/{cache_strategy,profiling}.py`; `services/ingestion/market_data/adapters/nse_hidden.py` (BUG-28 sentinel + timeouts); ClickHouse migration for BUG-43 (via `migration-safety`); `tests/perf/`, `tests/db/`
**Docs triggered:** `CHANGELOG`, `ARCHITECTURE`, `PROBLEM_LOG`

**Work (production):**
`bounded_ttl(requested)` clamps to `(0, 300]`; `get_or_recompute(client, key, recompute, ttl)` adds a per-key `SET NX PX` lock **stampede guard** (one recompute under N concurrent callers) on the **existing Valkey** — no new infra, byte-identical values, tier gating untouched. `StageProfiler` records per-stage monotonic latency over the unified `PIPELINE_STAGES` and re-raises (never swallows). **BUG-28 (H3):** `nse_hidden._get` raises a typed `NSEFetchError` (`NSERateLimited`/`NSEHTTPError`/`NSERetryExhausted`) on failure and returns JSON only on a real 200 — callers skip/retain-last-good instead of treating `{}` as data (kills silent poisoning); add `aiohttp.ClientTimeout`. **BUG-43 (H6):** reorder `flow.oi_snapshots` ORDER BY so time is **not** leading + add an index/projection — a lock-safe reversible migration.

**Acceptance criteria:**
1. `bounded_ttl(0)==300`, `bounded_ttl(500)==300`, `bounded_ttl(120)==120`; `get_or_recompute` calls `recompute` exactly once under N concurrent callers; written TTL ≤ 300.
2. `StageProfiler` times all stages, returns ms, and re-raises an exception thrown inside a `stage()` block.
3. BUG-28 — mocked 429 / HTTP 500 / retry-exhaustion makes `_get` **raise** (not return `{}`); a real empty-but-200 response is distinguishable; a hung socket trips the timeout; the caller never overwrites last-good on failure.
4. BUG-43 — `EXPLAIN` shows index/projection use instead of a full scan; the migration applies and rolls back cleanly in `tests/db`. No B-CMP-3 tier-gating regression.

#### P5.G8 — God-tier batch validation + docs/USER_MANUAL sync

**Status:** 🔲 Pending
**Branch:** `feat/p5-g8-godtier-validation`
**Files touched:**
- `docs/USER_MANUAL.md` (refresh — paper-trade / manual-confirm / AI-swap / god-mode surfaces)
- `docs/*` (CONTROLLER-named docs sync)
- `tests` (smoke)
**Docs triggered:** `CHANGELOG`, `CONTROLLER`, `USER_MANUAL`, `MEMORY`
**Commit template:** `chore(p5g): P5.G8 god-tier batch validation + USER_MANUAL sync`

**Status:** 🔲 Pending — **final P5.G gate**, runs after the edge core (G1/G2/G6/G5) **and** the platform steps (G3/G4/G7)
**Docs triggered:** `CHANGELOG`, `CONTROLLER`, `USER_MANUAL`, `MEMORY`

**Work (production):**
Validate the **whole P5.G production batch** end-to-end: `/compliance` green, advice-filter battery green (incl. the BUG-18 NFKC cases), **no win-rate leakage** to any user surface (G5), **no `place_order`/`submit`/`transmit`** anywhere (G1/G2 grep), god-mode never reaches `PAID_CLEARED_SOURCES` (G6), all new test dirs run in CI (A1/H5). Sync all CONTROLLER-named docs and refresh `docs/USER_MANUAL.md` for the surfaces touched by backtest / paper-trade / manual-confirm hand-off / AI-swap / observability / god-mode — descriptive-only (B-AI-1), per the ADR-0033 Definition of Done.

**Acceptance criteria:**
1. `/compliance` passes; advice-filter tests green (incl. confusable/zero-width); no win-rate value is reachable from any user surface.
2. No automated-order-placement path exists anywhere in the batch (repo-wide grep, gated in CI).
3. `USER_MANUAL` documents backtest + paper-trade + manual-confirm + AI-swap + god-mode descriptively.
4. INV-1..INV-12 pass; the full pytest + cargo + frontend suites are green in CI (A1/H5).

---

*PLAYBOOK v3.0. ITER-002 — India pivot, God-tier Founder edition. `/flow next` reads this.*
