<div align="center">

# LAUNCH_CHECKLIST — Paid Tier (Tier 1) Go-Live

> **The manual sign-off gate for the PAID phase exit.** PAID.1–PAID.3 ship the
> software path; this checklist is what the PAID → TRIAL `FLOW: advance` actually
> verifies. Several items are **operational and cannot be automated** — they
> require real paying subscribers and live monitoring. Do not mark the PAID phase
> complete until every **Gate** item below is checked and dated.

**Phase:** PAID — Public Paid Tier &nbsp;•&nbsp; **Created:** PAID.3 (2026-06-15)

</div>

---

## Status legend
- ✅ Done / verified
- ⏳ Pending real-world execution (operational — not automatable)
- 🔒 **Gate** — must be ✅ before the PAID phase exit gate passes

---

## 1. Software path (automated — verified by code + tests)

| # | Item | Status | Evidence |
|---|------|:---:|---|
| 1.1 | 15-min delay queue (enqueue → deliver at T+900s) | ✅ | `tests/delivery/test_paid_pipeline.py` |
| 1.2 | Confidence floor (≥60), signal-type allowlist, instrument-universe filter | ✅ | PAID.1 pipeline + tests |
| 1.3 | **B-DATA-1** source allowlist — only `{kite, bhavcopy, nse_bhavcopy}` reach paid | ✅ | ADR-0023; `PAID_CLEARED_SOURCES`; PAID.1 tests |
| 1.4 | **B-CMP-3** tier-gated subscriber query (paid + active subscription only) | ✅ | `paid_alert_emailer.py`; e2e |
| 1.5 | **B-AI-1** advice-filter on every rendered email + Telegram post | ✅ | emailer + channel manager tests |
| 1.6 | Per-subscriber daily cap (20/day) — 21st suppressed | ✅ | `tests/e2e/test_paid_tier_e2e.py::test_daily_cap_enforcement` |
| 1.7 | Custom filters (≤5, instrument/signal validation, owner-scoped) | ✅ | PAID.2 `tests/api/test_filters_router.py` |
| 1.8 | Razorpay webhook lifecycle (captured→paid, failed→grace, cancelled→trial) | ✅ | `test_paid_tier_e2e.py::test_billing_webhook_lifecycle` |
| 1.9 | Trial 7-day hard gate → `trial_expired` denies access | ✅ | `test_paid_tier_e2e.py::test_trial_expiry_hard_gate` |
| 1.10 | Full signal path: paid email + paid Telegram, never public | ✅ | `test_paid_tier_e2e.py::test_full_signal_delivery_path` |

## 2. Pre-launch operational verification (manual — staging)

| # | Item | Status | Owner |
|---|------|:---:|---|
| 2.1 | **Verify ingestion source-tagging** — NSE-hidden events tagged `nse_hidden`, **never** `kite`/`bhavcopy`, so the allowlist cannot leak (ADR-0023). **Verified + FIXED 2026-06-15 (PRB-007 Resolved):** all `flow.events` producers now emit a provenance `source` — `signals::source_for` (classifier), `nse_hub._emit` (`nse_hidden`/`bse`), `option_chain._build_event` (`nse_hidden`). Kite/Bhavcopy → paid-cleared; NSE-hidden/BSE/YouTube/Telegram → blocked. Test-covered (cargo + pytest). | ✅ | Founder |
| 2.2 | Razorpay configured in **production** mode (live keys via secret manager, B-SEC-1) | ⏳ | Founder |
| 2.3 | Listmonk transactional template (id 11) renders correctly in a real inbox | ⏳ | Founder |
| 2.4 | Paid Telegram channel exists; bot can mint single-use invites + soft-remove | ⏳ | Founder |
| 2.5 | Load test: 100 concurrent deliveries < 30s (`scripts/load_test_paid_tier.py` vs staging Listmonk) | ⏳ | Founder |

## 2A. Legal gate (🔒 — blocks public go-live)

> Surfaced by the pre-launch compliance audit (2026-06-17): all five binding code
> gates PASS, but counsel sign-off is a **process** step an agent cannot perform.
> This is the true go-live blocker — do not onboard a paying subscriber without it.

| # | 🔒 Gate item | Status | Date |
|---|------|:---:|---|
| 2A.1 | **SEBI-registered securities counsel signs off** that OptionPulse operates as a data/research product, not an Investment Adviser (SEBI IA 2013) or Research Analyst (SEBI RA 2014). **Packet to review:** `legal/TOS.md` (v2.1), `legal/SEBI_COMPLIANCE_NOTES.md`, `legal/BROKER_TOS_REVIEW.md`, and the B-AI-1 descriptive-only enforcement (`services/enrichment/advice_filter.py` + the merge-blocking `advice-filter` CI gate). | 🔒 ⏳ | — |
| 2A.2 | Counsel confirms the redistribution posture: paid delivery = derived signals only, sourced from Kite (PRB-003) + NSE Bhavcopy (public domain); NSE-hidden/BSE/broker WS are Tier-0-only (`PAID_CLEARED_SOURCES`). | 🔒 ⏳ | — |

## 3. PAID exit gate (🔒 — real subscribers + live monitoring)

> These are the FLOW PAID exit-gate criteria. They require real money and real
> time; they cannot be faked or automated. The gatekeeper will hold until each
> is checked with a date.

| # | 🔒 Gate item | Status | Date |
|---|------|:---:|---|
| 3.1 | First **3 real paying subscribers** on Tier 1 (real Razorpay payments confirmed in production) | 🔒 ⏳ | — |
| 3.2 | All 8 core paid signals delivering with the 15-min delay to those subscribers | 🔒 ⏳ | — |
| 3.3 | Each subscriber receives an `OI_SPIKE` within 5 min of generation — **5 trading days** of monitoring | 🔒 ⏳ | — |
| 3.4 | Email open rate **≥ 50%** for week 1 (Listmonk analytics) | 🔒 ⏳ | — |
| 3.5 | Telegram paid-channel delivery rate 100% (read receipts) | 🔒 ⏳ | — |
| 3.6 | Billing lifecycle in production: `payment.captured` → `tier='paid'` in < 2s | 🔒 ⏳ | — |

---

## Sign-off

PAID phase exit gate is passed only when every 🔒 Gate item (3.1–3.6) is ✅ with
a date. Until then, the pointer stays at the PAID exit gate and `FLOW: advance`
(phase-gatekeeper) will hold.

- [ ] All §1 software items ✅
- [ ] All §2 operational items ✅
- [ ] **§2A 🔒 Legal gate** — counsel sign-off ✅ with date (the true go-live blocker)
- [ ] All §3 🔒 Gate items ✅ with dates
- [ ] Founder sign-off: ____________________  Date: __________
