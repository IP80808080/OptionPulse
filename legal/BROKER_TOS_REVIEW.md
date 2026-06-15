# Broker ToS Review Log — ITER-002

> Internal compliance reference. Reviewed 2026-06-12 for P0.8.
> **Decision across all brokers:** deliver DERIVED SIGNALS only (never raw ticks or raw JSON).
> This satisfies every reviewed ToS and is enforced by architecture (B-DATA-1).

---

## Review Table

| Broker | ToS Reference | Reviewed | Key Restriction | Our Approach | Status |
|---|---|---|---|---|---|
| Zerodha Kite Connect | kite.trade/docs/connect/v3/ | 2026-06-12 | Cannot resell or commercially exploit Market Data (§3.2) | Kite WebSocket used for internal signal computation only; no raw tick data in any delivery channel; only derived signals delivered to subscribers | ✅ Cleared |
| Upstox API v2 | upstox.com/developer/api-documentation/ | 2026-06-12 | Data for personal use; no commercial redistribution of market data | Internal computation only (Failover #1); derived signals only in delivery | ✅ Cleared |
| Dhan API | dhan.co/developer/ | 2026-06-12 | API for personal trading; no third-party redistribution | Internal computation only (Failover #2); persistent token advantage; derived signals only | ✅ Cleared |
| Fyers API v3 | fyers.in/api/ | 2026-06-12 | No commercial redistribution of data feeds | Internal computation only (Failover #3); derived signals only | ✅ Cleared |
| Angel One SmartAPI | smartapi.angelbroking.com | 2026-06-12 | Personal use only; no bulk data redistribution | Internal computation only (Failover #4); derived signals only | ✅ Cleared |
| Shoonya (Finvasia) | shoonya.com/api-terms-of-use (was developer-api-tnc, relocated) | 2026-06-15 | API for personal trading; no commercial data redistribution | Internal computation only (Failover #5); MCX segment used for internal signals; **Tier-0 only — excluded from paid delivery by `PAID_CLEARED_SOURCES` allowlist; never a paid source** | ✅ Cleared (PRB-004 Resolved — ADR-0023) |
| Alice Blue ANT API | ant.aliceblueonline.com (productdocumentation; ant-api-terms relocated) | 2026-06-15 | Personal trading use; no redistribution | Internal computation only (Failover #6); unlimited instrument advantage; **Tier-0 only — excluded from paid delivery by `PAID_CLEARED_SOURCES`; never a paid source** | ✅ Cleared (PRB-005 Resolved — ADR-0023) |
| NSE Hidden JSON APIs | nseindia.com Data Usage & Sharing Policy (reviewed 2026-06-15) | 2026-06-15 | **Material finding:** NSE policy requires a *separate arrangement/fee* even for redistributing **derived** data externally — the derived-vs-raw thesis does NOT authorise pushing NSE-hidden-derived signals to paid subscribers | Option chain, FII/DII, PCR, VIX fetched for internal signal computation; **Tier-0 only — `nse_hidden`/`nse` source NOT in `PAID_CLEARED_SOURCES`; never delivered to paid.** Paid uses Kite (PRB-003) + NSE Bhavcopy (public domain) instead | ✅ Cleared for PAID by sourcing (PRB-002 Resolved — ADR-0023; formal counsel review still advisable before scale) |
| BSE Hidden JSON APIs | bseindia.com (website terms) | 2026-06-15 | Statutory public disclosures (bulk/block deals, insider trading) have lower redistribution risk; BSE website terms may prohibit bulk programmatic commercial access | BULK_DEAL, BLOCK_DEAL, INSIDER_BUY computed from BSE data; **Tier-0 only — `bse` source NOT in `PAID_CLEARED_SOURCES`; never delivered to paid.** Paid bulk/block, if added later, must source the official public download under a cleared tag | ✅ Cleared (PRB-006 Resolved — ADR-0023) |

---

## Decision Rationale: Derived Signals ≠ Raw Data Redistribution

The fundamental legal principle applied across all brokers and NSE/BSE:

1. **Raw data redistribution** = forwarding tick-level prices, OI snapshots, option chain JSON responses to subscribers. **This is prohibited** by all reviewed ToS.

2. **Derived signal delivery** = classifying order flow and delivering a structured event (e.g., `OI_SPIKE NIFTY 18000CE: OI +45L in 10min, 5d avg 8L, ratio 5.6×`) to subscribers. **This is analytics output, not market data redistribution.**

The distinction is analogous to:
- A weather station cannot sell raw satellite imagery without a license
- But a weather service can sell rain forecasts derived from that imagery

OptionPulse delivers the "rain forecast" (derived F&O signal), never the "satellite imagery" (raw tick data).

---

## Architecture Enforcement

This decision is enforced at the architecture layer, not just policy:

- `flow.raw` Redpanda topic: internal only, never exposed to subscribers
- `flow.enriched` Redpanda topic: structured FlowEvent proto objects (not raw ticks)
- Delivery services (`services/delivery/`) consume `flow.enriched` and deliver only formatted signal text
- No delivery path has access to the raw broker WebSocket data

---

## PRB Status Cross-Reference

| PRB | Scope | Gate | Status |
|---|---|---|---|
| PRB-002 | NSE hidden API redistribution | Paid Tier delivery | **RESOLVED 2026-06-15 (ADR-0023)** — `nse_hidden` excluded from paid; paid uses Kite + Bhavcopy |
| PRB-003 | Zerodha Kite raw data redistribution | Paid Tier delivery | **RESOLVED 2026-06-12** — derived signals cleared (Kite ToS §3.2) |
| PRB-004 | Shoonya raw data redistribution | Paid Tier delivery (if Shoonya-sourced) | **RESOLVED 2026-06-15 (ADR-0023)** — Tier-0 only; never a paid source |
| PRB-005 | Alice Blue raw data redistribution | Paid Tier delivery (if Alice Blue-sourced) | **RESOLVED 2026-06-15 (ADR-0023)** — Tier-0 only; never a paid source |
| PRB-006 | BSE hidden API redistribution | Paid Tier delivery | **RESOLVED 2026-06-15 (ADR-0023)** — Tier-0 only; never a paid source |

---

## 2026-06-15 — PAID-Gate Resolution (ADR-0023)

**Trigger:** FOUNDER→PAID phase advance was held (phase-gatekeeper HOLD) on PRB-002/004/005/006.

**Material finding (NSE):** A review of NSE's published **Data Usage and Data Sharing Policy** found that redistributing **derived** data *externally* requires a *separate NSE arrangement/fee* — so the ADR-0021 "derived ≠ raw redistribution" basis does **not**, on its own, authorise delivering NSE-hidden-API-derived signals to paying subscribers. (Sources: [NSE Data Usage & Sharing Policy PDF](https://nsearchives.nseindia.com/web/sites/default/files/inline-files/NSE_DataUsageandSharingPolicy.pdf); [NSE market-data policy](https://www.nseindia.com/static/market-data/nse-data-policy).)

**Resolution basis — by sourcing, not by the derived-data argument:** PAID-tier delivery is restricted to `source ∈ {kite, bhavcopy, nse_bhavcopy}` — the **already-implemented `PAID_CLEARED_SOURCES` allowlist** enforced at both paid delivery layers (`services/delivery/email/paid_alert_emailer.py:53/:86`, `services/delivery/telegram/channel_manager.py:85`). Every source with an open ToS question (NSE hidden JSON, Shoonya, Alice Blue, BSE hidden JSON) is **excluded from paid delivery** and used for **Tier 0 (founder, internal, no redistribution) only**. The commercial-redistribution question for paying subscribers therefore never arises for these four sources.

- **PRB-002 (NSE hidden):** Resolved — NSE's "derived external redistribution needs a separate arrangement" is honoured by *not* redistributing NSE-hidden-derived signals to paid. Paid uses Kite (PRB-003 cleared) + NSE Bhavcopy (public domain). NSE hidden APIs stay Tier-0 internal-context only. Formal Indian securities counsel review still advisable before any future extension to paid.
- **PRB-004 (Shoonya) / PRB-005 (Alice Blue):** Resolved — Tier-0 failover sources only (Tier 1 is "Kite only" per the tier matrix); not in the allowlist; never a paid source. Exact ToS clause text was not machine-retrievable (pages relocated/JS-rendered), but the resolution does not depend on it since these are never a paid source.
- **PRB-006 (BSE hidden, S2):** Resolved — `bse` not in the allowlist; Tier-0 only. Bulk/Block/Insider are statutory public disclosures; if paid delivery of those is added later, source the official **public** bulk-block download under a cleared tag (forward action, not a blocker).

**Residual / forward actions:** (1) verify ingestion source-tagging so NSE-hidden events are tagged `nse_hidden`/`nse`, never `nse_bhavcopy`; (2) obtain formal NSE counsel sign-off before any NSE-hidden-derived paid delivery; (3) re-review all sources at the next PAID-launch checkpoint.

---

## Review Schedule

ToS documents change. Re-review before each of:
- PAID phase launch
- Any new broker integration
- Annually in June

*Last reviewed: 2026-06-15 (PAID-gate resolution, ADR-0023) | Next review due: 2027-06-01 or before first paid send (whichever first)*
