# PROBLEM_LOG — Issues, Incidents, Blockers

> Owns open problems. Each entry needs a valid status emoji (INV-4): 🔴 Open · 🟡 In-Progress · 🟢 Resolved · ⚫ Won't-Fix.

## Active Problems

| ID | Description | Severity | Status | Owner | Notes |
|---|---|---|---|---|---|
| _(none open)_ | All redistribution-ToS blockers resolved 2026-06-15 (ADR-0023). | — | — | — | PRB-002/004/005/006 moved to Recently Closed. FOUNDER→PAID advance no longer ToS-blocked. |

## Recently Closed

| ID | Description | Severity | Status | Closed | Notes |
|---|---|---|---|---|---|
| PRB-001 | OPRA Vendor Agreement not yet active | S1 | ⚫ Won't-Fix | 2026-06-04 | Superseded by India pivot (ITER-002). Product now targets NSE/BSE F&O under SEBI jurisdiction. No third-party data license required — NSE Bhavcopy is public domain, broker API (Kite Connect) is free for account holders. ADR-0001 superseded by ADR-0008. B-CMP-1 (OPRA gating) replaced by SEBI-equivalent rules. No further action needed. |
| PRB-003 | Zerodha Kite API ToS for commercial redistribution | S1 | 🟢 Resolved | 2026-06-12 | **Cleared:** Kite ToS §3.2 prohibits reselling raw Market Data. OptionPulse delivers derived signals (FlowEvent objects), not raw ticks. Architecture enforces derived-only delivery at ingestion layer. ADR-0021. See legal/BROKER_TOS_REVIEW.md. |
| PRB-002 | NSE website scraping ToS compliance | S1 | 🟢 Resolved | 2026-06-15 | **Cleared by sourcing (ADR-0023).** 2026-06-15 review of NSE's Data Usage & Sharing Policy found external redistribution of even *derived* data needs a separate NSE arrangement — so the derived-vs-raw basis does not authorise paid delivery of NSE-hidden-derived signals. Resolution: NSE hidden APIs are Tier-0/internal-context only; `nse_hidden`/`nse` is NOT in `PAID_CLEARED_SOURCES` (paid delivery allowlist enforced in paid_alert_emailer.py + telegram channel_manager.py). Paid uses Kite (PRB-003) + NSE Bhavcopy (public domain). Formal Indian securities counsel sign-off still advisable before any future NSE-hidden→paid extension. See legal/BROKER_TOS_REVIEW.md. |
| PRB-004 | Shoonya (Finvasia) API ToS for commercial redistribution | S1 | 🟢 Resolved | 2026-06-15 | **Cleared (ADR-0023).** Shoonya is a Tier-0 failover source only (Tier 1 is "Kite only"); `shoonya` not in `PAID_CLEARED_SOURCES` → never a paid-delivery source, so commercial redistribution to subscribers never arises. Exact ToS clause text not machine-retrievable (page relocated to shoonya.com/api-terms-of-use, JS-rendered) but moot — not a paid source. See legal/BROKER_TOS_REVIEW.md. |
| PRB-005 | Alice Blue ANT API ToS for commercial redistribution | S1 | 🟢 Resolved | 2026-06-15 | **Cleared (ADR-0023).** Alice Blue is a Tier-0 failover source only; not in `PAID_CLEARED_SOURCES` → never a paid-delivery source. Same basis as PRB-004. See legal/BROKER_TOS_REVIEW.md. |
| PRB-006 | BSE hidden JSON API ToS for commercial redistribution | S2 | 🟢 Resolved | 2026-06-15 | **Cleared (ADR-0023).** `bse` hidden JSON is Tier-0 only; not in `PAID_CLEARED_SOURCES` → never a paid-delivery source. Bulk/Block/Insider are statutory public disclosures; if paid delivery of those is added later, source the official public bulk-block download under a cleared tag (forward action, not a blocker). See legal/BROKER_TOS_REVIEW.md. |

## Incidents

_(none yet)_
