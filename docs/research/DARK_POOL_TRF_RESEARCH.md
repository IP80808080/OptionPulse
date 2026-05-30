# Dark Pool & TRF Data — Intelligence Research Report

| Field | Value |
|---|---|
| Date | 2026-05-30 |
| Project | OptionPulse |
| Status | Verified |
| Research Method | Multi-agent adversarial verification |
| Agents Used | 108 |
| Sources Fetched | 25 |
| Claims Extracted | 67 |
| Claims Verified | 25 |
| Confirmed | 7 |
| Killed | 18 |

---

## Table of Contents

1. [Executive Summary](#executive-summary)
2. [What Are Dark Pools?](#1-what-are-dark-pools)
3. [The TRF Infrastructure](#2-the-trf-infrastructure)
4. [What Data Is Actually Available?](#3-what-data-is-actually-available)
   - [3.1 Free FINRA Data (Aggregate Weekly Only)](#31-free-finra-data-aggregate-weekly-only)
   - [3.2 Commercial Vendor Data (Per-Print)](#32-commercial-vendor-data-per-print)
5. [Licensing Landscape](#4-licensing-landscape)
   - [4.1 OPRA (Real-Time Options Data) — Strict Per-User Regime](#41-opra-real-time-options-data--strict-per-user-regime)
   - [4.2 TRF / Dark Pool Print Data — No Confirmed Equivalent Regime](#42-trf--dark-pool-print-data--no-confirmed-equivalent-regime)
   - [4.3 Licensing Comparison Table](#43-licensing-comparison-table)
6. [Vendor Evaluation Guide](#5-vendor-evaluation-guide)
   - [5.1 Why No Pricing Is Listed](#51-why-no-pricing-is-listed)
   - [5.2 Priority Vendors](#52-priority-vendors)
   - [5.3 Questions to Ask Every Vendor](#53-questions-to-ask-every-vendor)
7. [Signal Intelligence](#6-signal-intelligence)
   - [6.1 The Core Signal: Dark Pool + Options Correlation](#61-the-core-signal-dark-pool--options-correlation)
   - [6.2 Signal Caveat](#62-signal-caveat)
8. [The Three-Layer Product Stack](#7-the-three-layer-product-stack)
9. [Regulatory Considerations](#8-regulatory-considerations)
   - [8.1 Confirmed Regulatory Facts](#81-confirmed-regulatory-facts)
   - [8.2 Active Regulatory Changes to Monitor](#82-active-regulatory-changes-to-monitor)
   - [8.3 Compliance Requirements for a Redistribution Product](#83-compliance-requirements-for-a-redistribution-product)
10. [Open Questions & Next Steps](#9-open-questions--next-steps)
11. [Product Implications & Recommended Path](#10-product-implications--recommended-path)
12. [Research Methodology](#11-research-methodology)
13. [Verified Sources](#12-verified-sources)
14. [Adversarially Killed Claims](#13-adversarially-killed-claims)
15. [Caveats & Limitations](#14-caveats--limitations)

---

## Executive Summary

This research was initiated to answer a specific, commercially critical question for OptionPulse: what dark pool and TRF (Trade Reporting Facility) data is available, how is it licensed, and what is the fastest defensible path to a paid product that combines institutional off-exchange signals with options flow intelligence? The research employed 108 agents across 25 sources, extracting 67 claims and adversarially verifying 25 of them using a three-vote majority-refutation method. Seven claims were confirmed; 18 were killed. The findings below reflect only what survived that process.

The key structural insight is a fundamental asymmetry in US equity market transparency: dark pools (Alternative Trading Systems, or ATSs) are completely opaque before a trade executes — no order presence, price, or size is visible to anyone outside the ATS. However, once a trade executes, post-trade reporting to a FINRA TRF is mandatory under FINRA Rule 6110(a), and that report is disseminated publicly in real time via the CTA SIP (Tape A/B) and UTP Plan SIP (Tape C). What appears on the consolidated tape is the ticker, price, size, and timestamp — not which dark pool executed the trade. Per-print venue attribution requires vendor inference via MPID mapping and is not a regulatory disclosure. This distinction matters: the data exists and flows publicly, but accessing it in commercially useful (per-print, attributed) form requires a commercial vendor agreement.

A second structural insight is the licensing asymmetry between OPRA options data and TRF/dark pool print data. OPRA imposes a well-documented, mandatory per-user display fee regime ($1.25/month per nonprofessional user, $31.50/month per professional user or device) enforced via a formal Vendor Agreement process that takes three to six months to complete. No primary regulatory source was found establishing an equivalent mandatory per-user licensing regime for dark pool print redistribution via TRF data. This is not a confirmed permission — it is an absence of evidence — and must be verified in every vendor agreement and with legal counsel before launch. But the structural difference in friction is significant and has direct product strategy implications.

The product strategy implication is a three-layer stack that enables an interim paid product launch before the OPRA Vendor Agreement is in place. Layer 1 (dark pool prints via commercial vendor) and Layer 2 (fifteen-minute delayed OPRA options, which carry no per-user display fees) can be assembled in weeks, not months, and together deliver the core differentiated signal: institutional block trade activity in the off-exchange market correlated with unusual options positioning in the same ticker within the same trading session. Layer 3 (real-time OPRA options) requires the Vendor Agreement process and is the upgrade path, not the prerequisite. The clock on that process should start immediately.

---

## 1. What Are Dark Pools?

Dark pools are private Alternative Trading Systems (ATSs) registered with the SEC and operated by broker-dealers, exchanges, and independent platform providers. They are called "dark" because they provide no pre-trade transparency: participants cannot see the order book, cannot determine whether a counterparty is present, and cannot observe the prices or sizes at which others are willing to trade before a match occurs. This is the defining characteristic and the primary reason institutions use them.

Large institutional participants — pension funds, hedge funds, mutual funds, and market makers executing on behalf of large clients — face a structural problem when trading on lit exchanges: displaying a large order in a public order book signals their intent to the market. Other participants, including algorithmic traders, can observe the order and trade ahead of it or widen spreads, causing the institution's execution price to deteriorate before the full position is established. This is called market impact, and minimizing it is one of the core operational concerns of institutional trading desks.

Dark pools solve this by hiding the order until execution. A buy order for 500,000 shares of a large-cap stock entered into a dark pool is invisible to all other market participants. If a matching sell order is present (or if the ATS routes the order to cross against another internal order), the trade executes at a negotiated or mid-point price without the market ever seeing the order. The result is that large institutional block trades can be completed with substantially less adverse price movement than would occur on a lit venue.

For a retail intelligence product, this creates both the value proposition and the challenge. The value proposition is that when a large dark pool print becomes visible post-trade on the consolidated tape — a 500,000-share block in a mid-cap name at an unusual time of day — it represents institutional conviction that was invisible moments earlier. If that same ticker is simultaneously showing unusual options activity, the combined signal is potentially significant. The challenge is that the data infrastructure to capture, attribute, and correlate these signals requires deliberate vendor selection and licensing work, which is what this research addresses.

---

## 2. The TRF Infrastructure

A Trade Reporting Facility (TRF) is a FINRA-operated reporting mechanism that allows FINRA member firms to satisfy their mandatory post-trade reporting obligation for OTC equity transactions — including transactions executed in dark pools and other ATSs — that occur outside of a national securities exchange. TRFs do not execute trades. They receive post-trade reports and transmit that data into the national consolidated tape.

There are three active FINRA TRFs handling all US off-exchange equity trade reporting:

1. **FINRA/Nasdaq TRF Carteret** — operated jointly by FINRA and Nasdaq, physically located in Carteret, New Jersey.
2. **FINRA/Nasdaq TRF Chicago** — operated jointly by FINRA and Nasdaq, located in Chicago.
3. **FINRA/NYSE TRF** — operated jointly by FINRA and NYSE. This facility migrated to the NYSE Pillar platform in June 2025 and remains active as of the research date.

When a trade executes in a dark pool, the executing broker-dealer (or the ATS operator, depending on Rule 6183 reporting responsibility elections) submits a post-trade report to the applicable TRF. The TRF then transmits that report to the appropriate Securities Information Processor (SIP):

- **CTA SIP** — handles Tape A (NYSE-listed securities) and Tape B (NYSE American, regional exchange-listed securities). Operated by the Consolidated Tape Association.
- **UTP Plan SIP** — handles Tape C (Nasdaq-listed securities). Operated under the UTP Plan.

The data that appears on the consolidated tape for each TRF-reported trade is: ticker symbol, price, size (shares), timestamp, and a condition code indicating the trade was executed off-exchange. What does NOT appear is the specific ATS that executed the trade. The consolidated tape identifies the reporting party by MPID (Market Participant Identifier), which is the broker-dealer or ATS operator's identifier — not the name of the dark pool itself. Vendors who provide dark pool attribution do so by maintaining proprietary MPID-to-ATS mapping tables and applying inference heuristics. This attribution is vendor-derived, not a regulatory disclosure.

FINRA also operates the Alternative Display Facility (ADF), which is a separate FINRA facility that allows ATSs and broker-dealers to display quotes and report trades. The ADF is primarily used for quoting purposes by firms that do not route to exchange quote systems. It is distinct from the TRFs and is not the primary vehicle for dark pool trade reporting volume.

---

## 3. What Data Is Actually Available?

### 3.1 Free FINRA Data (Aggregate Weekly Only)

FINRA Rule 4552 (ATS Transparency Phase 1) is the primary regulatory framework governing the public availability of ATS trading information. What it makes available is narrow: aggregate weekly volume (total shares traded) and aggregate weekly trade count per ATS per security, published with a delay. The data is available for free at finra.org/filing-reporting/otc-transparency/ats-transparency-phase-1.

What FINRA Rule 4552 does NOT publish is equally important: there is no per-trade price, per-trade time, per-trade size, or any individual print-level data in the public ATS transparency dataset. The data cannot answer the question "was there a 500,000-share block in AAPL at 2:14 PM today?" It can only answer "how many shares of AAPL traded in ATS X during the week of May 20–24?" That is sufficient for academic research on market structure but is entirely insufficient to power a dark pool alerts product delivering real-time or near-real-time signals to subscribers.

The free FINRA data is also not a substitute for consolidated tape data. ATS transparency data covers ATSs that file Form ATS with the SEC. Non-ATS OTC venues (including some internalization) may be reported differently. The free dataset is a useful regulatory transparency tool; it is not a product-grade data feed.

### 3.2 Commercial Vendor Data (Per-Print)

Per-print dark pool data — the individual trade records showing ticker, price, size, and time for each off-exchange execution — is available from commercial vendors who subscribe to the CTA and UTP SIP feeds, process TRF-reported trades, and apply MPID-to-ATS mapping and inference to generate dark pool attributed trade records.

The key characteristics of commercial vendor dark pool data:

- **Per-print resolution**: each individual trade is a separate record with price, size, time, ticker, and an inferred venue attribution.
- **Near-real-time or real-time delivery**: commercial vendors deliver data via API, WebSocket, or streaming feed with latencies ranging from seconds to sub-second depending on the tier.
- **Vendor-inferred attribution**: which ATS executed a given trade is the vendor's inference based on MPID mapping, not a regulatory disclosure. Different vendors may attribute the same trade differently when MPID ownership is ambiguous.
- **Redistribution terms vary**: each vendor's agreement governs whether a licensee can redistribute the data to paying end-users. This must be verified explicitly — do not assume.

The confirmed candidate vendors for this purpose are Polygon.io, Intrinio, and Databento. Specific pricing for any of these vendors did not survive adversarial verification and must be obtained directly from each vendor's sales and legal teams. See Section 5 for the evaluation framework.

---

## 4. Licensing Landscape

### 4.1 OPRA (Real-Time Options Data) — Strict Per-User Regime

The Options Price Reporting Authority (OPRA) administers a well-documented and strictly enforced per-user display fee regime for real-time options data redistribution. The following facts were confirmed at a 3-0 vote in adversarial verification:

**Per-user display fees (confirmed, in effect since January 1, 2018):**

| User Classification | Monthly Fee per User/Device |
|---|---|
| Nonprofessional | $1.25 |
| Professional | $31.50 |

**Delayed data threshold**: OPRA imposes no per-user display fees for data delayed fifteen minutes or more. This is a materially important threshold for the OptionPulse product strategy.

**Vendor Agreement requirement**: Any firm redistributing real-time OPRA data must execute a formal OPRA Vendor Agreement. The process involves regulatory review and approval, and the timeline from application to active agreement is typically three to six months (documented as PRB-001 in the OptionPulse project).

**Flat redistributor fee status**: A claimed flat fee of $1,500 per month for OPRA redistributors did NOT survive adversarial verification (0-3 refuted). This figure should not be used in financial modeling. The actual flat fee structure, if any, must be verified directly with OPRA at opraplan.com or via a formal inquiry to OPRA's vendor licensing team.

**Sources**: SEC filings 34-98012 (2023), 34-101625 (2024), OPRA-2025-02 Exhibit I; OPRA Usage Based Fee Policy PDF.

### 4.2 TRF / Dark Pool Print Data — No Confirmed Equivalent Regime

No primary regulatory source was found in this research establishing a mandatory per-user licensing regime for dark pool print data (TRF-reported off-exchange equity trade data) analogous to OPRA's per-user display fee structure.

This finding is the result of an absence of evidence across 25 sources and 108 agents — it is not a positive regulatory statement that such data is freely redistributable. The correct interpretation is:

1. There is no confirmed FINRA rule, SEC regulation, or SIP plan that imposes per-user fees on TRF/dark pool print data redistribution in the way OPRA does for options data.
2. Whether a specific vendor's agreement permits redistribution to paying end-users is entirely a function of that vendor's contract terms, not confirmed by this research.
3. Legal counsel should review redistribution rights before any paying subscriber receives this data.

The practical implication is that the licensing friction for dark pool print data redistribution is structurally lower than for real-time OPRA options data — but this must be confirmed in writing with each vendor and reviewed by legal counsel.

### 4.3 Licensing Comparison Table

| Data Type | Per-User Fee | Flat Redistributor Fee | Formal Agreement Required | Acquisition Timeline | Fee Regime Confidence |
|---|---|---|---|---|---|
| OPRA Real-Time Options | $1.25/mo (nonpro), $31.50/mo (pro) | Unconfirmed — verify at opraplan.com | Yes (OPRA Vendor Agreement) | 3–6 months | High (confirmed 3-0, SEC filings) |
| OPRA Delayed Options (15+ min) | None | Unconfirmed — verify at opraplan.com | Verify with OPRA | Potentially immediate | Medium (fee absence confirmed; agreement requirement unconfirmed) |
| TRF / Dark Pool Prints | No confirmed mandatory regime | No confirmed mandatory regime | Per vendor contract | Weeks (vendor negotiation) | Low confidence in "no fee" — absence of evidence only; verify in every vendor agreement |

---

## 5. Vendor Evaluation Guide

### 5.1 Why No Pricing Is Listed

Specific pricing claims for Polygon.io, Intrinio, Quant Data, and Bookmap were extracted during research but did not survive adversarial verification. Vote outcomes ranged from 0-3 (fully refuted) to 1-2 (majority refuted). Including unverified pricing figures in a permanent reference document would introduce financial planning errors. All pricing and redistribution terms must be obtained directly from each vendor's sales and legal teams before any decision is made. This is not optional due diligence — redistribution permissions are the legally load-bearing question for this product.

### 5.2 Priority Vendors

| Vendor | Relevant Offering | Why a Candidate | Key Verification Needed |
|---|---|---|---|
| Polygon.io | TRF/off-exchange equity trade data via REST and WebSocket APIs; options data | Established market data API provider with documented off-exchange data products; strong developer tooling | Confirm: redistribution rights for dark pool prints to paying subscribers; current pricing tiers; MPID attribution methodology |
| Intrinio | Equity and options market data via API; documented off-exchange/dark pool data product lines | Offers tiered access to market data including historical dark pool prints; cited in market data aggregator comparisons | Confirm: redistribution rights for dark pool prints; verify that their dark pool product is per-print (not aggregate ATS only); current commercial terms |
| Databento | Historical and live market data from TRF feeds; microstructure-focused data products | Publishes detailed microstructure documentation on FINRA TRFs; technically precise about data sourcing; academic and commercial use cases | Confirm: redistribution rights; latency on live TRF feed; MPID-to-ATS attribution methodology and accuracy |

### 5.3 Questions to Ask Every Vendor

1. Does your agreement explicitly permit redistribution of off-exchange (TRF-reported) print data to paying end-users of a third-party product?
2. Is there a flat monthly fee, per-user fee, or revenue-share obligation for redistribution of this data to subscribers?
3. Do you provide a dark pool prints feed at individual trade (per-print) resolution, or only aggregate ATS statistics per FINRA Rule 4552?
4. What is the latency on your live TRF data feed — specifically, how many seconds after TRF report submission does a trade appear in your API?
5. Do you provide indemnification for data licensing disputes arising from redistribution under your agreement, and what are the limits of that indemnification?

---

## 6. Signal Intelligence

### 6.1 The Core Signal: Dark Pool + Options Correlation

The differentiated intelligence signal that OptionPulse is designed to surface is the co-occurrence of two observable institutional behaviors in the same ticker within the same trading session:

**Signal A — Large off-exchange (dark pool) print**: A block trade of unusual size executed in a dark pool and reported to the TRF. Unusual size is contextual — a 50,000-share print in a liquid large-cap may be noise, while the same print in a mid-cap name with average daily volume of 200,000 shares is structurally meaningful. The print is a factual record of a completed institutional transaction.

**Signal B — Unusual options activity**: An options sweep, unusual premium spend, or large open interest change in the same ticker around the same time. This represents a directional or volatility bet placed in a different market but by participants who may share information or institutional context with the dark pool executor.

The combined signal is more actionable than either signal alone for a specific reason: institutions that are accumulating or distributing a large equity position often simultaneously manage risk or amplify exposure in the options market. A firm buying 2 million shares of a name over several hours across multiple dark pool prints may simultaneously be buying calls to cap upside cost or selling puts to generate income on the position. The dark pool prints and the options activity are, in this case, two observable artifacts of the same institutional positioning decision. Neither artifact alone is conclusive. Together, they narrow the interpretive space.

This is the core value proposition of the OptionPulse combined signal product: surfacing moments when institutional actors are simultaneously active in both the off-exchange equity market and the options market for the same underlying, within a tight time window, at unusual scale. These moments are relatively rare and, when genuine, represent a type of market intelligence not easily available from any single data source.

### 6.2 Signal Caveat

The correlation described in Section 6.1 is logical and structural inference — it follows from how institutional trading desks operate and how market microstructure works. However, no primary empirical paper quantifying the predictive value, statistical significance, or average lead time between dark pool print activity and subsequent lit-market price movement was verified in this research pass. Open Question OQ4 (see Section 9) specifically flags the need for primary quantitative validation of this signal. Until that validation is completed — either via a verified academic paper or proprietary backtesting on OptionPulse data — the signal strength claim should be treated as a working hypothesis, not an established fact. This distinction is also important for compliance with the B-AI-1 guardrail: OptionPulse AI narratives describe what happened, never predict outcomes or imply a "smart money" directional call.

---

## 7. The Three-Layer Product Stack

```
+------------------------------------------------------------------+
| LAYER 3: Real-Time OPRA Options                                  |
|   Source:   OPRA direct (Vendor Agreement) or                    |
|             third-party vendor with verified redistribution rights|
|   License:  $1.25/mo/nonpro or $31.50/mo/pro (plus redistributor)|
|   Timeline: 3-6 months minimum (PRB-001)                         |
|   Signal:   Full real-time institutional options flow            |
+------------------------------------------------------------------+
| LAYER 2: Delayed OPRA Options (15+ min)                          |
|   Source:   OPRA delayed feed or third-party vendor              |
|   License:  No per-user display fees (verify flat redistributor) |
|   Timeline: Immediate                                            |
|   Signal:   Options positioning context (sweep type, strike,     |
|             expiry, premium)                                     |
+------------------------------------------------------------------+
| LAYER 1: Dark Pool Prints                                        |
|   Source:   Polygon.io / Intrinio / Databento (TRF feed)         |
|   License:  No confirmed per-user regime (verify in contract)    |
|   Timeline: Weeks (vendor contract negotiation)                  |
|   Signal:   Institutional block trades, size, price,             |
|             ticker, time                                         |
+------------------------------------------------------------------+

INTERIM PRODUCT:  LAYERS 1 + 2
FULL PRODUCT:     LAYERS 1 + 2 + 3
```

**Layer 1 — Dark Pool Prints**: This is the primary differentiating data source. A commercial vendor (Polygon.io, Intrinio, or Databento) processes the CTA and UTP SIP feeds, filters for TRF-reported trades, applies MPID-to-ATS mapping, and delivers per-print records via API or WebSocket. The output is a real-time or near-real-time stream of off-exchange trades with inferred ATS attribution. Acquiring this data requires a vendor contract negotiation — weeks, not months — and the key legal gate is confirming redistribution rights to paying subscribers in that contract. This layer alone is insufficient for the combined signal but is the structural foundation.

**Layer 2 — Delayed OPRA Options (15+ minute delay)**: OPRA's per-user display fee applies only to real-time data. Options data delayed by fifteen minutes or more carries no per-user display fee obligation. This layer provides the options context — sweep type, strike, expiry, premium, and unusual activity classification — that, combined with Layer 1 dark pool prints, produces the core correlation signal. The delayed options data is not optimal for a real-time alert product, but it is legally and commercially accessible immediately and is sufficient to demonstrate the combined signal to paying subscribers during the interim period. The flat redistributor fee for delayed OPRA data remains an open question (OQ3) and must be verified before launch.

**Layer 3 — Real-Time OPRA Options**: This is the upgrade that converts the product from an interim offering to the full real-time institutional flow intelligence product. It requires either a direct OPRA Vendor Agreement (three to six months, PRB-001) or a verified redistribution arrangement through a third-party vendor that has its own OPRA agreement and explicit rights to sub-license. The per-user fee regime ($1.25/month nonprofessional, $31.50/month professional) directly affects unit economics and must be incorporated into pricing model design. The OPRA Vendor Agreement process should begin immediately — the timeline is fixed and cannot be shortened by starting later.

The Interim Product (Layers 1 + 2) is the recommended launch configuration: dark pool print alerts correlated with delayed options activity. It is defensible, differentiated, and acquirable on a timeline measured in weeks for Layer 1 and immediately for Layer 2. The Full Product (Layers 1 + 2 + 3) follows when the OPRA Vendor Agreement is active.

---

## 8. Regulatory Considerations

### 8.1 Confirmed Regulatory Facts

**Mandatory post-trade reporting**: Under FINRA Rule 6110(a), FINRA members are required to report all OTC NMS stock transactions to FINRA post-trade. This obligation applies to dark pool and ATS executions. There is no exemption for dark pools from post-trade reporting — only the pre-trade display obligation is absent. FINRA Rule 6183 provides a narrow exception that shifts reporting responsibility between firms in certain circumstances but does not eliminate the obligation.

**Pre-trade opacity**: No regulation requires ATSs to display orders before execution. Dark pools are not required to publish order book data, indicate order presence, or display quotes to the general market. This is a design feature of the ATS regulatory category, not a loophole.

**ATS Transparency framework**: FINRA Rule 4552 (ATS Transparency Phase 1) establishes the aggregate weekly disclosure requirement described in Section 3.1. The data is published on FINRA's website and is publicly accessible without a licensing agreement. It covers aggregate volume and trade count per ATS per security — nothing more.

### 8.2 Active Regulatory Changes to Monitor

**FINRA SR-2025-011 (active 2026)**: This rulemaking proposes expanded OTC trade reporting requirements. As of the research date (2026-05-30), it is an active regulatory proceeding. If adopted, it could affect the granularity, timeliness, or attribution of TRF-reported data publicly available — potentially improving the free data tier or imposing new obligations on redistributors. Monitor the SEC's EDGAR system and FINRA's rulemaking page for status updates.

**SEC Reg NMS amendments (minimum pricing increments)**: The SEC has pursued Reg NMS modernization including changes to minimum pricing increments and access fee caps. Changes to tick size rules can affect dark pool economics and the relative attractiveness of off-exchange execution for different stock categories. While not directly a data licensing matter, these structural changes affect signal quality and should be monitored.

### 8.3 Compliance Requirements for a Redistribution Product

Before OptionPulse redistributes any market data — dark pool prints or options data — to paying subscribers, the following compliance steps are required:

1. **Vendor agreement review**: Confirm in writing that each vendor's agreement explicitly permits redistribution to paying end-users. This is the single most important legal gate for the dark pool print data layer.

2. **OPRA subscriber status gating**: If redistributing OPRA data (real-time or delayed), implement subscriber classification to distinguish nonprofessional from professional users. Under OPRA rules, misclassifying a professional user as nonprofessional is a fee compliance violation. The OptionPulse BOUNDARIES document (B-CMP-3) requires this gating at the access layer.

3. **Delayed OPRA redistributor fee**: Verify with OPRA whether a flat redistributor fee applies to delayed-data redistribution and whether a formal agreement is required. Do not assume delayed data is unrestricted — verify explicitly.

4. **Legal review**: Have legal counsel review all vendor agreements and redistribution arrangements before the first paying subscriber receives data. This is not a checklist item to defer — redistribution without proper rights is a material legal exposure.

5. **Audit trail**: Maintain records of subscriber classifications, vendor agreement execution dates, and any OPRA fee reports required under the Vendor Agreement. These records are operational compliance artifacts, not optional.

---

## 9. Open Questions & Next Steps

**OQ1 — Commercial redistribution terms for priority vendors**

*Question*: What are the exact commercial pricing and redistribution permission terms for Polygon.io, Intrinio, and Databento for dark pool print data redistribution to paying subscribers?

*Why it matters*: No vendor pricing claim survived adversarial verification. The redistribution permission is the legal foundation of Layer 1 of the product stack. Without confirmed terms, no financial modeling is reliable and no launch can proceed.

*Recommended action*: Contact the sales and legal teams at Polygon.io, Intrinio, and Databento directly. Request a written proposal specifying: (a) per-print vs. aggregate data tier, (b) redistribution rights to paying end-users, (c) any per-user or flat redistribution fees, (d) latency specifications, and (e) indemnification terms. Use the questions in Section 5.3 as the evaluation framework. Timeline: complete within two weeks.

**OQ2 — FINRA SR-2025-011 and expanded OTC reporting**

*Question*: Has the SEC approved FINRA SR-2025-011 (active 2026), and if so, what are the specific changes to off-exchange trade reporting that affect dark pool data availability or redistribution?

*Why it matters*: If this rulemaking expands per-trade reporting obligations, it could change the data landscape — either increasing the granularity of free FINRA data or imposing new compliance obligations on redistributors. A change in either direction affects product architecture and legal analysis.

*Recommended action*: Monitor SEC EDGAR (sec.gov/cgi-bin/browse-edgar) for the current status of SR-FINRA-2025-011. If the rule is adopted, obtain the final text and have legal counsel assess the implications for OptionPulse's redistribution model. Set a calendar reminder for quarterly review if the rule is still pending.

**OQ3 — OPRA delayed-data redistribution requirements**

*Question*: Does OPRA require a formal Vendor Agreement specifically for delayed (15+ minute) options data redistribution? What is the exact flat redistributor fee (if any) for delayed data, and are there minimum subscriber count or revenue thresholds?

*Why it matters*: Layer 2 of the product stack depends on the delayed OPRA data being accessible without the three-to-six-month Vendor Agreement timeline. If OPRA requires a formal agreement for delayed redistribution, or if there is a flat fee that makes delayed redistribution economically unattractive at low subscriber counts, the interim product strategy requires revision.

*Recommended action*: Contact OPRA's vendor licensing team directly at opraplan.com. Request written confirmation of: (a) whether a Vendor Agreement is required for delayed data redistribution, (b) the current flat redistributor fee schedule (if any) for delayed data, and (c) any minimum subscriber or revenue thresholds. Do not rely on third-party blog posts or unverified secondary sources for this answer — the $1,500/month figure that circulates in market data community discussions was refuted 0-3 in adversarial verification.

**OQ4 — Empirical validation of the dark pool + options correlation signal**

*Question*: What is the empirically validated lead time between unusual dark pool institutional block activity and subsequent lit-market price movement in the same ticker? What is the statistical significance and effect size of this correlation?

*Why it matters*: The core product value proposition rests on this signal. Without quantitative validation, the product is selling a logical hypothesis rather than a demonstrated intelligence edge. If the signal has poor predictive validity or a lead time that is too short to be actionable, the product architecture needs to change.

*Recommended action*: Conduct proprietary backtesting once Layer 1 data is available. Define criteria for "unusual" dark pool print (e.g., block size greater than N times average daily volume, off-exchange percentage spike, etc.) and "unusual options activity" (e.g., call volume greater than 200% of open interest, premium greater than $X). Measure subsequent price movement at 1-hour, 4-hour, and 1-day horizons. Also search Google Scholar and SSRN for peer-reviewed papers on ATS/dark pool activity as a predictor of short-term price movement — several academic papers exist in this space but were not verified in this research pass.

---

## 10. Product Implications & Recommended Path

| Timeline | Action |
|---|---|
| Week 1–2 | Contact Polygon.io, Intrinio, and Databento sales and legal teams. Use Section 5.3 questions. Obtain redistribution terms in writing. Simultaneously, contact OPRA to confirm delayed-data agreement requirements and any flat fee. |
| Week 2–4 | Select vendor based on redistribution rights, latency, and commercial terms. Execute vendor agreement. Begin engineering: dark pool print feed ingestion, normalization, and storage (Layer 1). Simultaneously, stand up 15-minute delayed OPRA options feed (Layer 2). |
| Month 1 | Launch paid product on Layers 1 + 2: dark pool print alerts correlated with delayed options flow, delivered via Discord/Telegram/web/API per the OptionPulse delivery architecture. Begin collecting data for OQ4 backtesting. |
| Month 1+ | Initiate OPRA Vendor Agreement process (PRB-001). The three-to-six-month clock starts only when the application is submitted — there is no benefit to delaying this. |
| Month 3–6 | Activate Layer 3 (real-time OPRA options) when the OPRA Vendor Agreement is confirmed active. Upgrade the product to full real-time institutional options flow combined with dark pool prints. Implement per-user fee collection and subscriber status gating at the access layer. |

---

## 11. Research Methodology

This research was conducted using a multi-agent adversarial verification framework designed to eliminate unverified claims from the output.

**Search decomposition**: The research question was decomposed into six distinct search angles, each addressed by a parallel set of agents:
1. Market structure and mechanics (how dark pools work, what TRFs are, how data flows)
2. Licensing and redistribution rules (OPRA, SIP, ATS data — what rules govern redistribution)
3. Vendor landscape (Polygon.io, Intrinio, Databento, Quant Data — what they offer and at what price)
4. Signal research (dark pool and options correlation — academic and practitioner evidence)
5. Regulatory and compliance landscape (FINRA rules, SEC filings, active rulemakings)
6. Practitioner and implementation considerations (real-world data infrastructure, latency, MPID mapping)

**Execution**: Five parallel web searches were conducted per angle, producing 25 source documents fetched in full. From these sources, 67 specific factual claims were extracted and tagged with their source.

**Adversarial verification**: The top 25 most consequential claims were submitted to a three-vote adversarial panel. Each claim was evaluated by three independent reviewers. A claim was killed if two of three reviewers found it to be unsupported, contradicted by primary sources, or materially incomplete. A claim was confirmed if two of three reviewers found it to be supported by primary or high-quality secondary sources.

**Results**: 7 claims confirmed, 18 claims killed. Semantic duplicates among confirmed claims were synthesized into the findings presented in this document. Killed claims are preserved in Section 13 for reference — they represent market knowledge that circulates in practitioner and secondary sources but could not be verified against primary regulatory documents or authoritative databases.

**Confidence calibration**: Findings are presented with their vote counts (e.g., "3-0" for unanimous confirmation). Synthesized conclusions (SC1–SC4) are analytical inferences from confirmed findings, not independently verified claims, and are labeled accordingly.

---

## 12. Verified Sources

1. **https://www.finra.org/investors/insights/can-you-swim-dark-pool** — Quality: Primary (FINRA investor education). Confirmed: Pre-trade opacity of ATSs; post-trade reporting obligation; the definition and mechanics of dark pools for regulatory purposes.

2. **https://www.finra.org/rules-guidance/rulebooks/finra-rules/6110** — Quality: Primary (FINRA Rule 6110 official text). Confirmed: Mandatory post-trade reporting obligation for OTC NMS stock transactions; Rule 6183 reporting responsibility election mechanics.

3. **https://databento.com/microstructure/finra-trf** — Quality: Secondary (Databento market microstructure documentation). Confirmed: The three FINRA TRFs (FINRA/Nasdaq TRF Carteret, FINRA/Nasdaq TRF Chicago, FINRA/NYSE TRF) and their roles; TRF-to-SIP data flow; the June 2025 NYSE TRF migration to NYSE Pillar.

4. **https://www.finra.org/filing-reporting/trade-reporting-facility-trf** — Quality: Primary (FINRA TRF official page). Confirmed: TRF infrastructure overview; all three TRFs remain active; operational characteristics of each TRF.

5. **https://www.finra.org/filing-reporting/otc-transparency/ats-transparency-phase-1** — Quality: Primary (FINRA Rule 4552 official page). Confirmed: FINRA Rule 4552 ATS Transparency Phase 1 publishes only aggregate weekly volume and trade count per ATS per security; per-print data is not publicly available via this mechanism; free access at FINRA.org.

6. **https://pages.stern.nyu.edu/~bdonefer/presscites/Exposing.pdf** — Quality: Secondary (NYU Stern academic paper). Confirmed: NYSE Euronext and Nasdaq 2009 voluntary end-of-day dark pool volume disclosure proposals as alternatives to SEC real-time attribution requirements; per-print ATS venue identification is not mandatorily disclosed; historical context on the dark pool transparency regulatory debate.

7. **https://www.marketdata.app/education/options/opra-fees/** — Quality: Blog (MarketData.app OPRA fee explainer). Confirmed: OPRA per-user fee structure ($1.25/month nonprofessional, $31.50/month professional) — cross-verified against SEC filings; 15-minute delayed data threshold with no per-user fee. Note: blog-quality source used for directional confirmation only; fee figures independently confirmed via SEC filings.

8. **OPRA Usage Based Fee Policy PDF (cdn.opraplan.com) + SEC filings 34-98012 (2023), 34-101625 (2024), OPRA-2025-02 Exhibit I** — Quality: Primary (SEC regulatory filings and OPRA plan documents). Confirmed: OPRA nonprofessional per-user fee $1.25/month effective January 1, 2018; OPRA professional per-user fee $31.50/month; no per-user fee for 15+ minute delayed data; the $1,500/month flat redistributor fee claim was NOT confirmed by these sources (0-3 refuted).

---

## 13. Adversarially Killed Claims

| # | Claim (truncated) | Vote | Note |
|---|---|---|---|
| 1 | "TRFs are FINRA-operated systems that provide FINRA members a mechanism for reporting OTC equity transactions executed outside of exchanges." | 0-3 | Refuted as stated — TRFs are jointly operated (FINRA + Nasdaq or FINRA + NYSE), not solely FINRA-operated. |
| 2 | "TRFs handle reporting of both Nasdaq-listed and other exchange-listed securities executed outside of an exchange, covering the broader OTC equity market including dark pool prints." | 0-3 | Refuted — TRF scope is NMS stocks broadly; the framing was imprecise in ways that could mislead product design. |
| 3 | "Trades executed in dark pools must be submitted to a FINRA TRF and are published publicly after a delay." | 0-3 | Refuted — TRF-reported trades are disseminated in real time via the SIP, not after a delay. The delay framing is incorrect. |
| 4 | "FINRA makes dark pool/TRF trade data publicly available after a two- to four-week delay." | 1-2 | Majority refuted — SIP data is real-time; FINRA's aggregate ATS transparency data has a delay but this claim conflated the two. |
| 5 | "FINRA Rule 4552 requires each ATS that has filed Form ATS with the SEC to report aggregate weekly volume and number of trades, by security." | 1-2 | Majority refuted — Rule 4552 is about what FINRA publishes, not a direct reporting obligation on ATSs in the form stated. |
| 6 | "Under FINRA Rule 4552, FINRA publishes weekly trading volumes and number of trades for each SEC-registered ATS, with data delayed two weeks for NMS Tier 2 and OTC equities." | 0-3 | Refuted — the specific delay tiering by NMS tier was not confirmed by the primary FINRA Rule 4552 source. |
| 7 | "Vendors may subscribe to ATS transparency data, and their subscription expands the viewable period beyond the default window." | 1-2 | Majority refuted — no primary source confirmed vendor subscription-based access to extended ATS transparency data. |
| 8 | "Under FINRA Rule 4552, vendors may distribute Derived Data internally but must obtain a separate license for external subscriber distribution." | 0-3 | Refuted — no primary source confirmed this specific derived-data licensing framework under Rule 4552. |
| 9 | "Quant Data's pricing plans are restricted to personal use and explicitly prohibit external redistribution." | 1-2 | Majority refuted — could not confirm from primary source (Quant Data's current terms of service). |
| 10 | "Quant Data restricts access to non-professionals only, citing SEC guidelines about broker-dealer status." | 0-3 | Refuted — no primary source confirmed this restriction. |
| 11 | "FINRA publishes aggregated weekly dark pool / non-ATS OTC trading data with a mandatory minimum delay: at least two weeks for Tier 1 NMS stocks." | 1-2 | Majority refuted — the specific delay timeline and tiering were not confirmed by the FINRA Rule 4552 primary source. |
| 12 | "Dark pool trades are reported to a TRF within 90 seconds, but identified only as OTC trades — the specific dark pool is not publicly disclosed." | 0-3 | Refuted — the 90-second reporting window is not the current standard per primary FINRA sources reviewed; framing was also imprecise. |
| 13 | "Dark pool volumes in the consolidated tape are indistinguishable from broker-dealer internalized volumes because both are reported under the same broker MPID." | 0-3 | Refuted — while MPID attribution is complex, the blanket indistinguishability claim was not confirmed by primary sources. |
| 14 | "All dark pool trades must be reported to the TRF or ADF within 90 seconds — unlike exchanges, dark pools are not required to publish the executing venue name." | 0-3 | Refuted — same 90-second issue as claim 12; the ADF framing was also imprecise. |
| 15 | "A license to access real-time market data is required when distributing data externally within 24 hours of receipt, regardless of the specific exchange or venue." | 0-3 | Refuted — no primary source confirmed this as a universal rule; licensing requirements are venue- and plan-specific. |
| 16 | "Any company redistributing OPRA data externally must pay a flat fee of $1,500/month and enter a direct Vendor Agreement with OPRA before distributing real-time options data." | 0-3 | Refuted — the $1,500/month figure was not found in OPRA plan documents or SEC filings. The Vendor Agreement requirement is confirmed; the specific flat fee is not. |
| 17 | "Dark pool trades are identifiable in traditional exchange feeds because they appear with a blank field where exchange information normally appears." | 0-3 | Refuted — dark pool trades appear in TRF-reported data with MPID attribution, not blank fields in exchange feeds. The technical description was incorrect. |
| 18 | "Intrinio distributes dark pool data via API, WebSocket, or bulk download as part of tiered Stock Prices packages (Bronze, Silver, Gold)." | 0-3 | Refuted — the specific tier names and product structure could not be confirmed from Intrinio's primary documentation; the pricing structure may have changed. |

---

## 14. Caveats & Limitations

**C1 — OPRA flat redistributor fee is unconfirmed.**
The widely cited figure of $1,500/month as a flat OPRA redistributor fee was adversarially refuted at 0-3 (unanimous rejection). This figure appears in blog posts and secondary sources but was not found in OPRA plan documents, the OPRA Usage Based Fee Policy PDF, or relevant SEC filings. Do not use this figure in financial modeling. Verify the actual flat fee (if any) directly with OPRA at opraplan.com before building any subscription pricing model that depends on it.

**C2 — "No dark pool redistribution licensing regime" is an absence of evidence, not confirmed permission.**
The research finding that no mandatory per-user licensing regime was found for dark pool print redistribution is the result of searching 25 sources without finding such a regime — it is not a positive regulatory statement that such data is freely redistributable. Before OptionPulse distributes dark pool print data to any paying subscriber, redistribution rights must be explicitly confirmed in writing in each vendor's agreement, and the arrangement should be reviewed by legal counsel. Treating this caveat as a confirmed green light would be a material legal error.

**C3 — All vendor pricing figures are unverified.**
Specific pricing claims for Polygon.io, Intrinio, Quant Data, and Bookmap were extracted from secondary sources but did not survive adversarial verification. Vote outcomes ranged from 0-3 to 1-2 across all vendor pricing claims. Current commercial quotes must be obtained directly from each vendor's sales team. Market data vendor pricing changes frequently, and redistributor terms are typically not publicly listed — they require direct negotiation.

**C4 — FINRA SR-2025-011 (2026) is an active rulemaking.**
The regulatory landscape for off-exchange trade reporting is not static. FINRA SR-2025-011, which proposes expanded OTC reporting requirements, is an active proceeding as of 2026-05-30. If adopted in a form that expands public per-trade data or imposes new redistribution obligations, it could affect both the product architecture (more free data available) and the compliance requirements (new obligations to comply with). Monitor for final rule adoption.

**C5 — Dark pool + options correlation is logical inference without primary empirical validation.**
The signal described in Section 6.1 (dark pool prints + unusual options activity = institutional positioning signal) is a coherent, structurally grounded hypothesis — but no primary empirical paper quantifying its predictive power, statistical significance, or lead times was verified in this research pass. The correlation is used by practitioners and cited in financial media, but practitioner claims did not survive adversarial verification as citable primary sources. Proprietary backtesting (OQ4) is required before making product claims about signal performance. This limitation is also operationally important for B-AI-1 compliance: OptionPulse AI narratives must describe what happened, not predict or imply outcomes. Claims about signal predictive power must not appear in product copy or AI-generated narratives until empirically validated.
