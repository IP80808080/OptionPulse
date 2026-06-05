# PROBLEM_LOG — Issues, Incidents, Blockers

> Owns open problems. Each entry needs a valid status emoji (INV-4): 🔴 Open · 🟡 In-Progress · 🟢 Resolved · ⚫ Won't-Fix.

## Active Problems

| ID | Description | Severity | Status | Owner | Notes |
|---|---|---|---|---|---|
| PRB-002 | NSE website scraping ToS compliance | S1 | 🔴 Open | Founder | Must verify NSE's robots.txt and Terms of Use before commercial scraping of option chain data (https://www.nseindia.com/option-chain). NSE explicitly prohibits bulk automated access in some ToS versions. Risk: cease-and-desist or IP block if violated. Mitigation: prefer broker API (Kite) for option chain; fall back to NSE scrape only for data not available via broker API. Confirm ToS text and document decision in ADR before P0.1 ships. |
| PRB-003 | Zerodha Kite API ToS for commercial redistribution | S1 | 🔴 Open | Founder | Must verify that distributing signals derived from Kite WebSocket/REST data to paying subscribers is permitted under Zerodha's Kite Connect API Terms of Service. Zerodha ToS historically restricts redistribution of raw market data but may allow derived signals. Risk: account suspension or legal notice if redistribution is disallowed and we ship to paid users. Mitigation: review latest ToS at https://kite.trade/terms; if redistribution of raw data is prohibited, ensure only derived/aggregated signals (not raw tick data) are delivered. Document finding in ADR-0010 before Paid Tier launch. |

## Recently Closed

| ID | Description | Severity | Status | Closed | Notes |
|---|---|---|---|---|---|
| PRB-001 | OPRA Vendor Agreement not yet active | S1 | ⚫ Won't-Fix | 2026-06-04 | Superseded by India pivot (ITER-002). Product now targets NSE/BSE F&O under SEBI jurisdiction. No third-party data license required — NSE Bhavcopy is public domain, broker API (Kite Connect) is free for account holders. ADR-0001 superseded by ADR-0008. B-CMP-1 (OPRA gating) replaced by SEBI-equivalent rules. No further action needed. |

## Incidents

_(none yet)_
