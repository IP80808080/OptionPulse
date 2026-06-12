# PROBLEM_LOG — Issues, Incidents, Blockers

> Owns open problems. Each entry needs a valid status emoji (INV-4): 🔴 Open · 🟡 In-Progress · 🟢 Resolved · ⚫ Won't-Fix.

## Active Problems

| ID | Description | Severity | Status | Owner | Notes |
|---|---|---|---|---|---|
| PRB-002 | NSE website scraping ToS compliance | S1 | 🟡 In-Progress | Founder | **Tier 0 unblocked (2026-06-12, P0.8):** NSE hidden APIs used for internal signal computation only; raw NSE JSON never delivered to any subscriber; only derived signals (OI_SPIKE, PCR_EXTREME, etc.) are delivered. Architecture enforces this at the ingestion layer. **Paid Tier scope remaining:** Formal NSE ToS review by qualified Indian securities lawyer before Paid Tier delivery of NSE-derived signals. Documented in ADR-0021 and legal/BROKER_TOS_REVIEW.md. |
| PRB-004 | Shoonya (Finvasia) API ToS for commercial redistribution | S1 | 🔴 Open | Founder | Must verify that distributing signals derived from Shoonya WebSocket/REST data to paying Tier 1 subscribers is permitted under Finvasia Shoonya API Terms of Service. Same risk profile as PRB-003. Mitigation: deliver derived signals only (not raw ticks). Review https://shoonya.com/developer-api-tnc before any Paid Tier delivery uses Shoonya-sourced data. Tier 0 (founder internal use, no redistribution) proceeds immediately. Document finding in ADR before Paid Tier launch. |
| PRB-005 | Alice Blue ANT API ToS for commercial redistribution | S1 | 🔴 Open | Founder | Must verify that distributing signals derived from Alice Blue WebSocket/REST data to paying Tier 1 subscribers is permitted under Alice Blue ANT API Terms of Service. Same risk profile as PRB-003/PRB-004. Review https://aliceblueonline.com/ant-api-terms before any Paid Tier delivery uses Alice Blue-sourced data. Tier 0 use unblocked. Document finding in ADR before Paid Tier launch. |
| PRB-006 | BSE hidden JSON API ToS for commercial redistribution | S2 | 🔴 Open | Founder | BSE has undocumented but publicly accessible JSON endpoints (api.bseindia.com) for bulk deals, block deals, insider trading disclosures, and corporate announcements. These are separate from NSE hidden APIs (PRB-002). BSE's website terms may prohibit programmatic commercial access. Mitigation: deliver derived signals only (BULK_DEAL, BLOCK_DEAL, INSIDER_BUY signals from BSE data — not raw JSON redistribution). Risk is lower than PRB-002 because BSE bulk/block and insider data are statutory public disclosures. Review BSE terms at https://bseindia.com before Paid Tier launch. Tier 0 use unblocked. |

## Recently Closed

| ID | Description | Severity | Status | Closed | Notes |
|---|---|---|---|---|---|
| PRB-001 | OPRA Vendor Agreement not yet active | S1 | ⚫ Won't-Fix | 2026-06-04 | Superseded by India pivot (ITER-002). Product now targets NSE/BSE F&O under SEBI jurisdiction. No third-party data license required — NSE Bhavcopy is public domain, broker API (Kite Connect) is free for account holders. ADR-0001 superseded by ADR-0008. B-CMP-1 (OPRA gating) replaced by SEBI-equivalent rules. No further action needed. |
| PRB-003 | Zerodha Kite API ToS for commercial redistribution | S1 | 🟢 Resolved | 2026-06-12 | **Cleared:** Kite ToS §3.2 prohibits reselling raw Market Data. OptionPulse delivers derived signals (FlowEvent objects), not raw ticks. Architecture enforces derived-only delivery at ingestion layer. ADR-0021. See legal/BROKER_TOS_REVIEW.md. |

## Incidents

_(none yet)_
