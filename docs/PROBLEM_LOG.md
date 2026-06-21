# PROBLEM_LOG — Issues, Incidents, Blockers

> Owns open problems. Each entry needs a valid status emoji (INV-4): 🔴 Open · 🟡 In-Progress · 🟢 Resolved · ⚫ Won't-Fix.

## Active Problems

| ID | Description | Severity | Status | Opened | Notes |
|---|---|---|---|---|---|
| PRB-008 | Kite headless auth automation — ToS review pending | S3 | 🔴 Open | 2026-06-18 | **Non-blocking.** The jugaad token-manager's unofficial Kite login (requests+pyotp) is a *new* ToS risk distinct from PRB-003 (which closed redistribution, not auth automation). A ban would cascade to PAID (Kite is the sole cleared paid source, ADR-0023). **Mitigated:** the headless mint is OFF by default behind `KITE_HEADLESS_LOGIN_ENABLED`; default path is monitor + push-to-paste (ToS-safe). Action before enabling in any environment: review Kite Connect ToS auth/automation clauses (founder + counsel). ADR-0028; `services/jugaad/refreshers/kite.py`; `legal/BROKER_TOS_REVIEW.md`. |
| PRB-009 | Web dashboard has no runnable local path (DX blocker, not a launch/compliance gate) | S1 | 🟡 In-Progress | 2026-06-18 | **Found 2026-06-18 trying to open the dashboard via `op web` → blank landing page + `{"error":"auth_unavailable"}`.** The FastAPI backend (`services/api/app.py` `build_app()`) is assembled but **never launched**: no `__main__`, no `uvicorn`/`gunicorn` anywhere, no `api` service in `docker-compose.yml`, no `Dockerfile.api`, no `op api`. Even if launched it **crashes on boot** — `SESSION_SECRET` has no default (KeyError, app.py:104) and `DASHBOARD_ORIGIN` empty → ValueError (app.py:143, B-SEC-1 CORS). Authentik runs (:9100) but has **no OIDC application seeded** (no blueprint / `AUTHENTIK_BOOTSTRAP`) so `/auth/login` returns no redirect → `auth_unavailable`. `signup` + `billing` routers exist but are **unmounted** in `build_app()`. **Partial mitigation:** added `SESSION_SECRET`/`DASHBOARD_ORIGIN`/`OP_API_BASE`/`AUTHENTIK_REDIRECT_URI`/`COOKIE_SECURE` to `.env.example`. **Fix tracked via `/flow-forge` (P5):** `docker/Dockerfile.api` + `api` compose service + `op api`, an Authentik OIDC blueprint, mount signup/billing, `docs/TUTORIAL.md`. **NOT a go-live blocker** — Tier-0 founder use is the CLI (`op term`), unaffected. |
| PRB-011 | CI "green" is untrustworthy — large test/lint coverage gaps | S1 | 🟢 Resolved | 2026-06-18 | **RESOLVED 2026-06-21 in P5.H5 (`feat/p5-h5-ci`).** `ci.yml` now runs the five never-run suites (`signals-tests`, `jugaad-tests`, `core-service-tests` = onboarding·analytics·backtest·execution·observability·perf) with `--asyncio-mode=auto`+`pytest-asyncio` (async tests RUN, not skip — proven by a deliberately-broken async signals test that FAILS); `lint-all-services` ruffs every `services/*` Python dir (all 15 clean, F401 in `broker_handoff.py` fixed); `fastapi-smoke` boots `build_app()` over PG+CH and probes `/healthz`+a gated route (`tests/api/test_app_smoke.py`); `schema-contract` gates FlowEvent across proto↔Rust↔ClickHouse (`ci/schema_contract_ci.py`); `advice-ollama-gate` extends `ci/advice_filter_ci.py` to prove the LLM path filters directive output → template (B-AI-1/B-AI-2). Residual data-layer contract gap tracked as PRB-018. |
| PRB-018 | FlowEvent fields `symbol`, `notional_inr`, `tier_min` not persisted to ClickHouse `flow.events` | S3 | 🔴 Open | 2026-06-21 | **Found by the P5.H5 schema-contract gate.** The proto/Rust `FlowEvent` carries `symbol`, `notional_inr`, `tier_min` but the ClickHouse `flow.events` table (init.sql + 002 ALTER) has no matching column — they live only in transit (delivery routing/formatting), never queryable from history. Encoded as the single audited `CLICKHOUSE_KNOWN_GAPS` allow-list in `ci/schema_contract_ci.py` so a *new* drift still fails the gate. **Fix:** P5.H6 (data-layer) decides add-column vs. document-as-transport-only via `migration-reviewer`. Not a launch blocker. |
| PRB-012 | Compliance-path hardening (B-AI-1 / B-CMP-3 / B-DATA-1) | S1 | 🟢 Resolved | 2026-06-18 | **Existential — RESOLVED 2026-06-20 in P5.H1 (commit on `feat/p5-h1-compliance`).** All ten bugs fixed + tested: advice filter now screens the full untruncated narrative (BUG-16) and the narrative-before-HTML (BUG-17), NFKC-normalizes + strips Unicode Cf chars to defeat zero-width/full-width evasion (BUG-18); frontend narrative screen single-sourced from backend `_PROHIBITED` via `web/lib/banned_tokens.json` + Python drift test (BUG-19/F16); tier_min direction corrected to `tier_min >= user_index` so founder-only never reaches paid/trial and paid gets trial-grade (BUG-20/21, `tier_guard.can_access_signal` + pipeline + consumer), locked by a 25×3 no-leak property test; trial hard-gate PK fixed `WHERE user_id` (BUG-14); trial EOD digest source-cleared (BUG-22); ClickHouse readers parameterized (BUG-15); history narrative screened server-side before hydration (BUG-F3). `boundary-guardian` ALLOW. |
| PRB-013 | Engine correctness — classifier / signals / enrichment | S2 | 🔴 Open | 2026-06-18 | max-pain `min(pain_map…)` crashes on empty chain (BUG-23 CONFIRMED); enrichment missing-context renders misleading `VIX=0.0`/`PCR=0.0` instead of `N/A` (BUG-27 SUSPECTED); max-pain confidence quantization truncates (BUG-26 CONFIRMED). **Partial progress:** BUG-24 ✅ Fixed (commit 38d04b8 — FII alignment now computed) + BUG-25 ✅ Fixed (commit 38d04b8 — PCR very-extreme band from config). Stays 🔴 Open until BUG-23/26/27 resolved. **Fix remainder:** P5.H2. |
| PRB-014 | Ingestion data integrity + reliability | S1 | 🔴 Open | 2026-06-18 | NSE adapter returns `{}` on failure — indistinguishable from real zero → **silent data poisoning** of downstream signals (CONFIRMED); missing HTTP/WS timeouts; failover tick-liveness not reset (dead socket reads healthy); token read/write 5s-poll race; per-broker breaker persistence race; redact misses 12-hex fingerprint; producer no backpressure. **Fix:** P5.H3. |
| PRB-015 | Billing / auth / runtime hardening | S2 | 🔴 Open | 2026-06-18 | No webhook idempotency (duplicate Razorpay event double-applies + pollutes `audit_log`); subscription+user tier update not atomic; no rate limit on `/auth/login`,`/callback`,`/signup/trial`; SSE no per-user connection cap; daily-cap check-then-act not atomic; psycopg2 cursor leaks (no `cur.close()`). **Fix:** P5.H4. |
| PRB-016 | Data-layer hardening (Postgres + ClickHouse) | S2 | 🔴 Open | 2026-06-18 | No PG `003_*_down.sql` (irreversible); missing indexes (api_keys, founder_alerts); VARCHAR+CHECK not native enums; ClickHouse ORDER BY leads with time not symbol (full-scan); nullable sort keys in bhavcopy_daily. Append-only RULE protection on audit_log/status_attestations **verified correct**. **Fix:** P5.H6 (via `migration-reviewer`). |
| PRB-017 | Frontend correctness / UX / a11y / security — the BUG-F* set | S1 | 🔴 Open | 2026-06-18 | 15 CONFIRMED + 3 SUSPECTED frontend issues (see frontend bug register below): no CSRF/Origin check on BFF mutations, history narrative unscreened at hydration, SSE callback crash kills feed, no error boundary/loading/empty states, non-responsive nav, UTC (no IST) timestamps, raw `NaN` render, no upgrade CTA. **Fix:** P5.F1–P5.F8 (Frontend Excellence Program) + P5.H1 (the compliance-adjacent ones). |
| PRB-010 | Founder (Tier 0) cannot reach the web dashboard — SSO→founder mapping unbridged; no super-admin UI | S2 | 🔴 Open | 2026-06-18 | **Found with PRB-009.** "Founder" is a *data-access tier*, not an admin role — there is **no `/dashboard/admin` / super-admin UI** (web/app/ has only feed/heatmap/option-chain/filters/history/preferences/indicators). Tier resolves to founder only if the user id ∈ `FOUNDER_USER_IDS` (default `"1"`, tier_guard.py:66) **or** a DB row says `tier='founder'` — but **no migration/seed ever creates a founder user** (003 default tier is `trial`), and Authentik issues a UUID `sub`, never `"1"`, so the SSO identity can never match the default. Bootstrap is undocumented. **Partial mitigation:** documented founder-bootstrap in `.env.example`. **Fix tracked via `/flow-forge` (P5):** a one-shot founder-seed/bootstrap step (+ decide whether any super-admin UI is in scope). |

### Run-path bug register — full itemized breakdown of PRB-009 + PRB-010

> Every individual bug discovered in the 2026-06-18 dashboard/founder run-path audit, with file:line evidence, the concrete fix, and the P5 step (or status) that resolves it. PRB-009 = BUG-01..BUG-10 (frontend / API run path). PRB-010 = BUG-11..BUG-13 (founder / Tier 0). Severity: S1 blocker · S2 major · S3 minor. Fix status: 🟢 Done · 🟡 Scaffolded (stub laid, builds in `/flow next`) · 🔲 Pending.

| Bug (parent) | Area | Sev | What's broken (evidence) | Fix | Fix status |
|---|---|:--:|---|---|:--:|
| BUG-01 (P-009) | Frontend / API | S1 | **API has no launch path** — `build_app()` assembled but never run: no `__main__`/uvicorn, no `api` compose service, no `Dockerfile.api`, no `op api` (`services/api/app.py:81`) | **P5.1** — `docker/Dockerfile.api` + `api` compose service (`uvicorn …app:build_app --factory`) + `op api` | 🟡 Scaffolded |
| BUG-02 (P-009) | Frontend / API | S1 | **API crashes on boot** — `SESSION_SECRET` has no default → `KeyError` (`services/api/app.py:104`) | **P5.2** clear `RuntimeError` naming the var + key added to `.env.example` | 🟡 Scaffolded |
| BUG-03 (P-009) | Frontend / API | S1 | **API crashes on boot** — empty/`*` `DASHBOARD_ORIGIN` → `ValueError` (CORS fail-closed, B-SEC-1) (`services/api/app.py:143`) | **P5.2** clear config error + `DASHBOARD_ORIGIN` added to `.env.example` | 🟡 Scaffolded |
| BUG-04 (P-009) | Frontend / Auth | S1 | **Authentik OIDC application not seeded** — no blueprint / `AUTHENTIK_BOOTSTRAP`; `/auth/login` returns no redirect → `auth_unavailable` (`docker-compose.yml` authentik block; `web/app/(auth)/login/route.ts`) | **P5.3** `blueprints/authentik/optionpulse-oidc.yaml` (client_secret via `!env`, B-SEC-1) | 🟡 Scaffolded |
| BUG-05 (P-009) | Frontend / Config | S1 | **`.env.example` missing all run-path keys** — `SESSION_SECRET`, `DASHBOARD_ORIGIN`, `OP_API_BASE`, `AUTHENTIK_REDIRECT_URI`, `COOKIE_SECURE`, `FOUNDER_USER_IDS` (grep: none present) | Added all 6 keys + guidance to `.env.example` (2026-06-18) | 🟢 Done |
| BUG-06 (P-009) | Frontend / Auth | S2 | **Session cookie won't stick on local http** — `COOKIE_SECURE` defaults `true`, so the `op_session` cookie is dropped over plain `http://localhost` (`services/api/app.py` cookie_secure) | `COOKIE_SECURE=false` documented in `.env.example` + tutorial | 🟢 Done |
| BUG-07 (P-009) | Frontend / Infra | S3 | **Port 8000 collision** — a stray `php` dev server squats `:8000`, so the BFF talks to the wrong server (`lsof -iTCP:8000`) | Troubleshooting in `docs/TUTORIAL.md` (kill/relocate) + P5.1 publishes the container's `8000` | 🟢 Done (documented) |
| BUG-08 (P-009) | Frontend / API | S3 | **`signup` + `billing` routers unmounted** — built in P3/PAID but never wired into `build_app()` → trial signup + payments unreachable (`services/api/app.py`; `routers/signup.py`; `routers/billing.py`) | **P5.2** mount both with wired backends (additive; tier gates intact, B-CMP-3) | 🟡 Scaffolded |
| BUG-09 (P-009) | Frontend / Infra | S3 | **Host↔container URL bridging undocumented** — `op web` (`next dev`) runs on host, backend in containers; `OP_API_BASE` default may not match (`web/lib/api.ts:17` vs compose) | `OP_API_BASE` in `.env.example` + tutorial troubleshooting | 🟢 Done |
| BUG-10 (P-009) | Frontend / UX | S3 | **Landing page has no nav/login link** — no clickable way into `/dashboard/*` (`web/app/page.tsx`) | **P5.4** visible "Log in"/"Open dashboard" link (descriptive-only, B-AI-1) | 🟡 Scaffolded |
| BUG-11 (P-010) | Founder / DB | S2 | **No founder ever seeded** — migration default tier is `trial`; no `INSERT` makes anyone founder (`db/postgres/migrations/003_india_three_tier.sql:8`) | **P5.3** founder bootstrap (env-primary `FOUNDER_USER_IDS`; optional documented DB seed) | 🟡 Scaffolded |
| BUG-12 (P-010) | Founder / Auth | S2 | **SSO→founder mapping unbridged** — `FOUNDER_USER_IDS` default `"1"` can never equal an Authentik UUID `sub` (`tier_guard.py:66`; `auth/routes.py` callback) | **P5.3** documented bootstrap: read `sub` from `/auth/me` → set `FOUNDER_USER_IDS=<sub>` → restart → re-login | 🟡 Scaffolded |
| BUG-13 (P-010) | Founder / UX | S2 | **No super-admin UI exists** — founder is a data-access tier only; no `/dashboard/admin`, no user-mgmt/impersonation (`web/app/` scan) | **Decision (documented):** founder = data tier; god-mode is the `op term` CLI. A super-admin UI is out of scope — needs a future ADR if wanted | 🔲 Pending (by design) |

**Tutorial:** the end-to-end teaching doc [`docs/TUTORIAL.md`](./TUTORIAL.md) walks a client/founder from zero → running and its §7 Troubleshooting maps directly onto these bugs (BUG-02/03 → startup errors, BUG-04 → `auth_unavailable`, BUG-07 → port 8000, BUG-10 → "just one page", BUG-12 → "everything is locked"). Finalized in **P5.4**.

### Forensic bug register — 2026-06-18 review board (backend)

> 8-agent deep sweep + direct source verification. `Conf.` = CONFIRMED (verified file:line) / SUSPECTED (verify first). `Step` = owning P5.H* remediation step. Parent PRBs: P5.H1↔PRB-012, H2↔PRB-013, H3↔PRB-014, H4↔PRB-015, H5↔PRB-011, H6↔PRB-016.

| Bug | Sev | Conf. | Issue (evidence) | Step |
|---|:--:|:--:|---|---|
| BUG-14 | S1 | CONFIRMED | Trial hard-gate `UPDATE … WHERE id` but PK is `user_id` — never fires (trial_digest.py:90) | ✅ P5.H1 |
| BUG-15 | S1 | CONFIRMED | ClickHouse injection via raw `WHERE symbol='{symbol}'` (readers.py:107,128,146,167,242) | ✅ P5.H1 |
| BUG-16 | S1 | CONFIRMED | Advice filter runs on **truncated** Telegram msg, not final string (channel_manager.py:181) | ✅ P5.H1 |
| BUG-17 | S1 | CONFIRMED | Advice filter runs on **rendered HTML**, not the narrative (paid_alert_emailer.py:88) | ✅ P5.H1 |
| BUG-18 | S1 | CONFIRMED | `\b` regex bypassable by zero-width/unicode (advice_filter.py:80) | ✅ P5.H1 |
| BUG-19 | S2 | CONFIRMED | Frontend `BANNED_TOKENS` drifts from backend `_PROHIBITED` (bare buy/sell) | ✅ P5.H1 |
| BUG-20 | S1 | SUSPECTED | Paid pipeline gate `> 1` lets founder-only (0) through, drops trial-level (2) (pipeline.py:103) | ✅ P5.H1 |
| BUG-21 | S2 | SUSPECTED | Telegram consumer `!= 1` tier semantics need audit (consumer.py:46) | ✅ P5.H1 |
| BUG-22 | S2 | SUSPECTED | Trial EOD digest lacks `source` clearance — B-DATA-1 (trial_digest.py:130) | ✅ P5.H1 |
| BUG-23 | S1 | CONFIRMED | max-pain `min(pain_map…)` crashes on empty chain (max_pain/engine.py:49) | P5.H2 |
| BUG-24 | S2 | CONFIRMED | `fii_signal_aligned` never computed → confidence always damped 15% (context.rs/models.rs) — **✅ Fixed commit 38d04b8**: FII alignment now computed from signal direction + live flow; neutral multiplier for ambiguous signals | P5.H2 |
| BUG-25 | S2 | CONFIRMED | PCR thresholds hardcoded in Rust, ignore `thresholds.toml` (context.rs:72) — **✅ Fixed commit 38d04b8**: PCR very-extreme band now read from versioned `[confidence]` section in `thresholds.toml` | P5.H2 |
| BUG-26 | S3 | CONFIRMED | max-pain confidence quantization truncates (engine.py:68) | P5.H2 |
| BUG-27 | S2 | SUSPECTED | Enrichment missing-context renders misleading `0.0` not `N/A` (narrative.py:180) | P5.H2 |
| BUG-28 | S1 | CONFIRMED | NSE adapter returns `{}` on failure → silent data poisoning (nse_hidden.py:120-154) | P5.H3 |
| BUG-29 | S1 | CONFIRMED | Dead socket reads healthy after failover (kite_consumer.py:194) | P5.H3 |
| BUG-30 | S1 | CONFIRMED | Token read/write 5s-poll race → stale-token lockout (kite.py:77) | P5.H3 |
| BUG-31 | S2 | CONFIRMED | Missing HTTP/WS timeouts (nse_hidden.py:134, upstox.py) | P5.H3 |
| BUG-32 | S2 | CONFIRMED | Per-broker breaker persistence race (breaker.py:73) | P5.H3 |
| BUG-33 | S2 | CONFIRMED | Redact misses 12-hex fingerprint (redact.py:34) | P5.H3 |
| BUG-34 | S3 | CONFIRMED | Redpanda producer unbounded queue (no backpressure) (kite_consumer.py:182) | P5.H3 |
| BUG-35 | S2 | CONFIRMED | Webhook idempotency missing + non-atomic tier transition (razorpay.py:117-179) | P5.H4 |
| BUG-36 | S2 | CONFIRMED | Rate-limit fixed-window burst at boundary (api_keys.py:104) | P5.H4 |
| BUG-37 | S2 | CONFIRMED | No rate limit on /auth/login,/callback,/signup/trial | P5.H4 |
| BUG-38 | S2 | CONFIRMED | SSE no per-user connection cap → exhaustion (stream.py:56) | P5.H4 |
| BUG-39 | S2 | CONFIRMED | Daily-cap check-then-act not atomic (paid_alert_emailer.py:78) | P5.H4 |
| BUG-40 | S3 | CONFIRMED | psycopg2 cursor leaks (tier_guard/persistence/gating) | P5.H4 |
| BUG-41 | S1 | 🟢 FIXED (2026-06-21, P5.H5) | CI: 5 test dirs never run, 7 services unlinted, async tests skipped, no FastAPI smoke | P5.H5 |
| BUG-42 | S2 | CONFIRMED | No Postgres `003_*_down.sql` (irreversible) | P5.H6 |
| BUG-43 | S2 | CONFIRMED | Missing indexes / VARCHAR-not-enum / ClickHouse ORDER BY leads time / nullable sort keys | P5.H6 |

### Forensic bug register — 2026-06-18 review board (frontend, PRB-017)

| Bug | Sev | Conf. | Issue (evidence) | Step |
|---|:--:|:--:|---|---|
| BUG-F1 | S1 | CONFIRMED | SSE status stale on live↔EOD toggle (SignalFeed.tsx:112) | P5.F2 |
| BUG-F2 | S1 | CONFIRMED | No CSRF/Origin check on BFF filter mutations (app/api/filters/route.ts) | P5.F8 |
| BUG-F3 | S1 | CONFIRMED | History narrative not screened server-side before hydration (SignalHistory.tsx:145) | ✅ P5.H1 |
| BUG-F4 | S2 | CONFIRMED | Unhandled throw in SSE `onSignal` kills stream silently (sse.ts:116) | P5.F3 |
| BUG-F5 | S2 | CONFIRMED | `defaultValue` uncontrolled input → hydration mismatch (FilterBuilder.tsx:235) | P5.F4 |
| BUG-F6 | S2 | CONFIRMED | No loading skeleton on slow panel fetch (indicators/page.tsx:50) | P5.F2 |
| BUG-F7 | S2 | CONFIRMED | Non-responsive mobile nav (dashboard/layout.tsx:19) | P5.F5 |
| BUG-F8 | S3 | CONFIRMED | No focus reset between route transitions (a11y) | P5.F5 |
| BUG-F9 | S3 | CONFIRMED | Index-as-key fallback → stale row state (SignalFeed.tsx:134) | P5.F1 |
| BUG-F10 | S3 | CONFIRMED | Silent failure in `FilterBuilder.refresh()` (FilterBuilder.tsx:144) | P5.F2 |
| BUG-F11 | S3 | CONFIRMED | UTC timestamps, no IST label (all signal/history pages) | P5.F6 |
| BUG-F12 | S3 | CONFIRMED | `fmt()` renders `NaN`/`Infinity` raw (IndicatorPanel.tsx:71) | P5.F6 |
| BUG-F13 | S3 | CONFIRMED | No upgrade CTA in Locked/ComingSoon (ComingSoon.tsx, LockedPanel.tsx) | P5.F1 |
| BUG-F14 | S3 | CONFIRMED | No "loading" vs "no data" on initial feed (SignalFeed.tsx:127) | P5.F2 |
| BUG-F15 | S3 | CONFIRMED | No global error boundary → blank 500 (root) | P5.F3 |
| BUG-F16 | S2 | SUSPECTED | advice_copy_check may miss dynamic backend narratives (advice_copy_check.ts) | ✅ P5.H1 |
| BUG-F17 | S3 | SUSPECTED | Session cookie `SameSite` not explicit `Strict` (lib/api.ts:51) | P5.F8 |
| BUG-F18 | S3 | SUSPECTED | `Last-Event-ID` resume may drop/replay on mid-fetch crash (sse.ts:103) | P5.F2 |

### Downgraded agent over-claims (evidence over claims)

- **Grace-period "S1"** → **S3**: `get_user_tier` returns `trial` when no *active* subscription (tier_guard.py), so a failed payment already loses paid access. Risk only if a path reads `users.tier` directly.
- **Telegram-consumer "leak S1"** → **SUSPECTED**: control-flow misread (`if tier_min != 1: return` skips non-paid). Re-audit under P5.H1, do not assume a leak.
- **Classifier "tier_min bug S2"** → **product decision, not a bug**: a passing test (signals.rs:610-620) proves the founder-edge tiering (extreme variant = founder-only) is *intentional*. Revisit only as a product choice.

## Recently Closed

| ID | Description | Severity | Status | Closed | Notes |
|---|---|---|---|---|---|
| PRB-001 | OPRA Vendor Agreement not yet active | S1 | ⚫ Won't-Fix | 2026-06-04 | Superseded by India pivot (ITER-002). Product now targets NSE/BSE F&O under SEBI jurisdiction. No third-party data license required — NSE Bhavcopy is public domain, broker API (Kite Connect) is free for account holders. ADR-0001 superseded by ADR-0008. B-CMP-1 (OPRA gating) replaced by SEBI-equivalent rules. No further action needed. |
| PRB-003 | Zerodha Kite API ToS for commercial redistribution | S1 | 🟢 Resolved | 2026-06-12 | **Cleared:** Kite ToS §3.2 prohibits reselling raw Market Data. OptionPulse delivers derived signals (FlowEvent objects), not raw ticks. Architecture enforces derived-only delivery at ingestion layer. ADR-0021. See legal/BROKER_TOS_REVIEW.md. |
| PRB-002 | NSE website scraping ToS compliance | S1 | 🟢 Resolved | 2026-06-15 | **Cleared by sourcing (ADR-0023).** 2026-06-15 review of NSE's Data Usage & Sharing Policy found external redistribution of even *derived* data needs a separate NSE arrangement — so the derived-vs-raw basis does not authorise paid delivery of NSE-hidden-derived signals. Resolution: NSE hidden APIs are Tier-0/internal-context only; `nse_hidden`/`nse` is NOT in `PAID_CLEARED_SOURCES` (paid delivery allowlist enforced in paid_alert_emailer.py + telegram channel_manager.py). Paid uses Kite (PRB-003) + NSE Bhavcopy (public domain). Formal Indian securities counsel sign-off still advisable before any future NSE-hidden→paid extension. See legal/BROKER_TOS_REVIEW.md. |
| PRB-004 | Shoonya (Finvasia) API ToS for commercial redistribution | S1 | 🟢 Resolved | 2026-06-15 | **Cleared (ADR-0023).** Shoonya is a Tier-0 failover source only (Tier 1 is "Kite only"); `shoonya` not in `PAID_CLEARED_SOURCES` → never a paid-delivery source, so commercial redistribution to subscribers never arises. Exact ToS clause text not machine-retrievable (page relocated to shoonya.com/api-terms-of-use, JS-rendered) but moot — not a paid source. See legal/BROKER_TOS_REVIEW.md. |
| PRB-005 | Alice Blue ANT API ToS for commercial redistribution | S1 | 🟢 Resolved | 2026-06-15 | **Cleared (ADR-0023).** Alice Blue is a Tier-0 failover source only; not in `PAID_CLEARED_SOURCES` → never a paid-delivery source. Same basis as PRB-004. See legal/BROKER_TOS_REVIEW.md. |
| PRB-006 | BSE hidden JSON API ToS for commercial redistribution | S2 | 🟢 Resolved | 2026-06-15 | **Cleared (ADR-0023).** `bse` hidden JSON is Tier-0 only; not in `PAID_CLEARED_SOURCES` → never a paid-delivery source. Bulk/Block/Insider are statutory public disclosures; if paid delivery of those is added later, source the official public bulk-block download under a cleared tag (forward action, not a blocker). See legal/BROKER_TOS_REVIEW.md. |
| PRB-007 | Signal `source` provenance not emitted — B-DATA-1 paid-clearance allowlist was inert | S1 | 🟢 Resolved | 2026-06-15 | **Found by the ADR-0023 source-tagging verification (LAUNCH_CHECKLIST §2.1), then corrected on closer reading.** *Original report overstated a live `source='kite'` leak; that line was test-only (`state.rs:85` is a RawTick test helper).* **Actual issue:** no `flow.events` producer emitted a `source` field at all — the Rust `FlowEvent`, `nse_hub._emit`, and `option_chain._build_event` all omitted it — so `event.get('source','')=''` → default-deny blocked **everything** from paid (no live leak, but the B-DATA-1 allowlist was inert, and naively adding a blanket `source='kite'` to enable paid would have leaked NSE-hidden-derived `PCR_EXTREME`/`INDIA_VIX_THRESHOLD`/`MAX_PAIN_DIVERGENCE`). **Fix (this PR):** emit `source` by data provenance — `signals::source_for` in the Rust classifier (Kite-WebSocket OI/positioning → `kite`; `DELIVERY_SPIKE` → `bhavcopy`; `INSIDER_BUY` → `bse`; `YOUTUBE_SENTIMENT` → `youtube`; everything NSE-hidden incl. PCR/VIX/GEX/max-pain/FII/deals → `nse_hidden`, `_` arm fails safe to `nse_hidden`); `nse_hub._emit` defaults `nse_hidden` (+`bse` for insider); `option_chain._build_event` constant `nse_hidden`. Now the allowlist is functional AND correct: Kite/Bhavcopy signals reach paid, NSE-hidden stay Tier-0 — even option-chain `PCR_EXTREME`/`MAX_PAIN_DIVERGENCE` whose pre-ADR-0023 `tier_min=1` is now overridden by the source block. Tests: cargo `source_for_attributes_*` + `fired_signal_carries_its_provenance_source`; pytest `test_fii_signal_tagged_nse_hidden_*`, `test_option_chain_signals_tagged_nse_hidden_*`, insider `['bse','bse']`. LAUNCH_CHECKLIST §2.1 ✅. Did NOT affect Tier-0/founder. |

## Incidents

_(none yet)_
