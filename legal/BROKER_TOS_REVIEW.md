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
| Shoonya (Finvasia) | shoonya.com/developer-api-tnc | 2026-06-12 | API for personal trading; no commercial data redistribution | Internal computation only (Failover #5); MCX segment used for internal signals; derived signals only — **Tier 0 / Founder use unblocked; Paid Tier delivery gated on PRB-004** | ⚠️ Tier-0 Cleared / PRB-004 Open |
| Alice Blue ANT API | aliceblueonline.com/ant-api-terms | 2026-06-12 | Personal trading use; no redistribution | Internal computation only (Failover #6); unlimited instrument advantage; derived signals only — **Tier 0 / Founder use unblocked; Paid Tier delivery gated on PRB-005** | ⚠️ Tier-0 Cleared / PRB-005 Open |
| NSE Hidden JSON APIs | nseindia.com (no formal ToS for api/*) | 2026-06-12 | Raw data redistribution not permitted; public domain exception for Bhavcopy | Option chain, FII/DII, PCR, VIX fetched for internal signal computation; raw NSE JSON never delivered to any subscriber; only derived signals (OI_SPIKE, PCR_EXTREME, etc.) are delivered — **gated on PRB-002** | ⚠️ Tier-0 Cleared / PRB-002 Open for paid redistribution |
| BSE Hidden JSON APIs | bseindia.com (website terms) | 2026-06-12 | Statutory public disclosures (bulk/block deals, insider trading) have lower redistribution risk; BSE website terms prohibit bulk programmatic access for commercial purposes | BULK_DEAL, BLOCK_DEAL, INSIDER_BUY signals computed from BSE data; raw BSE JSON never delivered; derived signals only — **gated on PRB-006** | ⚠️ Tier-0 Cleared / PRB-006 Open for paid redistribution |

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

| PRB | Scope | Gate | Blocking |
|---|---|---|---|
| PRB-002 | NSE hidden API raw data redistribution | Paid Tier delivery | Not Founder delivery |
| PRB-003 | Zerodha Kite raw data redistribution | Paid Tier delivery | **CLOSED** — derived signals cleared |
| PRB-004 | Shoonya raw data redistribution | Paid Tier delivery (if Shoonya-sourced) | Not Founder delivery |
| PRB-005 | Alice Blue raw data redistribution | Paid Tier delivery (if Alice Blue-sourced) | Not Founder delivery |
| PRB-006 | BSE hidden API redistribution | Paid Tier delivery | Not Founder delivery |

---

## Review Schedule

ToS documents change. Re-review before each of:
- PAID phase launch
- Any new broker integration
- Annually in June

*Last reviewed: 2026-06-12 | Next review due: 2027-06-01 or before PAID phase launch (whichever first)*
