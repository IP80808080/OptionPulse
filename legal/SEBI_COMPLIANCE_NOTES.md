# SEBI Compliance Notes — OptionPulse

> Internal legal reference for P0.8 compliance review. Not legal advice — confirm with a
> qualified Indian securities law practitioner before Paid Tier launch.
> Reviewed: 2026-06-12 | Next review: before PAID phase launch.

---

## Regulatory Framework

### SEBI (Investment Advisers) Regulations, 2013 (IA Regulations)

**What it regulates:** Any person who provides investment advice (for consideration or otherwise) relating to investing in, purchasing, selling, or dealing in securities.

**Are we caught?**

| Activity | Our Status | Reasoning |
|---|---|---|
| Personalised investment advice | ❌ We do not do this | We have no knowledge of user's financial situation, risk tolerance, or portfolio |
| General investment advice | ❌ We do not do this | Our signals describe WHAT happened (OI added 45L), never WHAT TO DO |
| Recommendations to buy/sell | ❌ Prohibited by B-AI-1 + advice_filter.py | Enforced deterministically in code |
| Research reports with price targets | ❌ We do not publish these | No price targets, no forecasts, no "buy/sell/hold" ratings |

**Conclusion:** OptionPulse does NOT require registration as an Investment Adviser under the IA Regulations 2013 because it does not provide investment advice. It provides order-flow data analytics — describing observed market patterns, not recommending actions.

**Key risk:** Any AI narrative output using words like "bullish", "bearish", "should", "target", "likely to move" could push the product into IA territory. This is why B-AI-1 exists and is enforced by a deterministic filter + CI battery.

---

### SEBI (Research Analysts) Regulations, 2014 (RA Regulations)

**What it regulates:** Any person who prepares or publishes Research Reports or Research Recommendations relating to securities.

**Definition of Research Report (RA Reg 2(w)):** Written, oral, or electronic communication that includes analysis of securities for the purpose of making or enabling investment decisions and contains opinions, recommendations, or conclusions.

**Are we caught?**

| Activity | Our Status | Reasoning |
|---|---|---|
| Research reports | ❌ We do not publish these | We publish signal alerts, not research reports with investment thesis |
| Research recommendations | ❌ Prohibited by B-AI-1 | No buy/sell/hold recommendations |
| Price target publication | ❌ Prohibited by B-AI-1 | No price targets ever |
| Analysis "for the purpose of making investment decisions" | ⚠️ Grey area | We describe order flow; users use it as they see fit |

**Conclusion:** OptionPulse does NOT require registration as a Research Analyst under the RA Regulations 2014 because it does not publish Research Reports or Research Recommendations. It publishes observed order-flow events, not investment recommendations.

**Boundary case:** If our AI narrative ever says "NIFTY 18000CE OI spike suggests bullish view for the session", that crosses into RA territory ("analysis... for the purpose of making investment decisions" + "opinion"). The advice_filter.py catches this at runtime.

---

## Product Positioning: Data Product vs. Advisory Service

OptionPulse is positioned as a **F&O order-flow data product**:

```
What we ARE:                        What we are NOT:
─────────────────────────────────   ──────────────────────────────────
F&O order-flow analytics            Investment adviser (IA Reg 2013)
Real-time OI / PCR / GEX data      Research analyst (RA Reg 2014)
Observed market pattern alerts      Portfolio manager
SEBI-safe descriptive narratives    Trading signal service (advisory)
```

This positioning is maintained by:
1. **B-AI-1**: All AI narratives describe what happened, never what to do
2. **advice_filter.py**: Deterministic banned-phrase filter + Indian F&O-specific patterns
3. **CI battery**: 30 adversarial test cases fail the build if the filter weakens
4. **ToS (legal/TOS.md)**: Explicitly states we are not IA/RA and outputs are not advice
5. **Delivery formatting**: Signals state facts (OI delta, PCR level, GEX sign) — no directives

---

## NSE Website Terms and API Usage

NSE's website terms (nseindia.com) apply to:
- Human browsing of the website
- Robots.txt restrictions on automated crawling

Our position on NSE hidden APIs (`/api/option-chain-indices`, `/api/fiidiiTradeReact`, etc.):
- These are publicly accessible JSON endpoints (no auth, only session cookie + User-Agent)
- NSE has not issued C&D notices to OSS projects using identical endpoints (nsetools, nsepython, nsepy — all widely deployed with hundreds of contributors and corporate users)
- We use these endpoints for **internal signal computation only** — never for raw data redistribution
- Rate limiting (1 req/3 min per endpoint) and session-aware access (cookie refresh) show responsible use
- Derived signal delivery = analytics output, not NSE data redistribution

**Risk assessment:** Low. NSE has commercial interest in monitoring but primary target would be raw data aggregators (Bloomberg, Reuters, etc.) not a derived analytics product.

**Mitigation:** Rate limit strictly. Never cache NSE JSON for redistribution. Monitor for ToS updates annually. Have a Bhavcopy-only fallback path if NSE restricts hidden API access.

---

## Pre-Launch Checklist for Paid Tier

Before PAID phase launch, the following SEBI/legal items must be complete:

- [ ] legal/TOS.md reviewed by Indian securities lawyer
- [ ] Confirm "data product, not investment adviser" positioning with lawyer
- [ ] PRB-002 (NSE hidden APIs): confirm derived-only delivery satisfies NSE terms (lawyer review)
- [ ] PRB-003 (Kite ToS): **CLOSED** — derived signals cleared (2026-06-12)
- [ ] PRB-004 (Shoonya ToS): confirm before using Shoonya data in Paid Tier delivery
- [ ] PRB-005 (Alice Blue ToS): confirm before using Alice Blue data in Paid Tier delivery
- [ ] PRB-006 (BSE hidden APIs): confirm derived-only delivery satisfies BSE terms
- [ ] Razorpay KYC complete (required for payment collection in India)
- [ ] Privacy Policy drafted (IT Act 2000 + DPDP Act 2023 obligations)
- [ ] Grievance Redressal Mechanism in place (SEBI requires for financial services even if not IA/RA)
- [ ] 7-day trial enforcement tested and confirmed (legal/TOS.md §5.3 matches code behavior)

---

*Not legal advice. Confirm all regulatory interpretations with a qualified Indian securities law practitioner before Paid Tier launch.*
