---
name: compliance-safety
description: Use when touching anything in the AI narrative/enrichment path, subscriber-tier handling, NSE/broker data redistribution, or the append-only compliance tables. Encodes the two existential rules and the verification steps.
---
# compliance-safety

OptionPulse has two existential compliance rules. Treat both as structural, not advisory.

## Rule 1 — Descriptive, never directive (B-AI-1)

AI narratives state WHAT happened (counts, premium, strikes, timing, IV percentile, OI change).
They NEVER say what it means for the reader, predict direction, or recommend action.

Crossing into advice triggers SEBI (Investment Advisers) Regulations 2013 registration requirements.
OptionPulse is a data product, not a registered Investment Adviser or Research Analyst.

Banned in narrative output — absolute NO:
- Direction language: bullish, bearish, upar jayega, neeche jayega
- Target language: price target, should touch, will reach, expect X to rise/fall
- Advice language: accumulate, buy dip, fresh longs recommended, breakout buy, should buy/sell,
  recommend, consider, smart money is doing
- Predictive language: likely to, poised to, set up for, positioned for

Enforcement: system prompt + deterministic post-filter + adversarial test battery in CI.
If you are about to write any banned term into a narrative surface, STOP.

## Rule 2 — Data redistribution + tier gating (B-DATA-1, B-CMP-3)

Before commercially redistributing data derived from Zerodha Kite API to paying subscribers,
verify Kite Connect ToS permits commercial use. PRB-003 is currently OPEN — pending ToS review.
Do not advance PAID phase until PRB-003 is resolved.

NSE Bhavcopy is public domain — derived signals from Bhavcopy are safe to redistribute.

NSE option chain scraping for commercial redistribution: PRB-002 is currently OPEN — pending
NSE ToS review. Do not commercially redistribute real-time option chain data until resolved.

Three tiers — gate data at the data-access layer, not at the UI layer:

| Tier | Who | Access | Price |
|------|-----|--------|-------|
| FOUNDER | Developer | All 25 signals, real-time, no delay | Free |
| PAID | Public subscribers | confidence > 60 signals, 15-min delay | ₹499-999/mo |
| TRIAL | New users | EOD signals only, hard paywall after 7 days | Free trial |

Never serve real-time options data to TRIAL tier.
Never serve higher-tier data without confirmed payment status.

## Append-only (B-CMP-2)

`status_attestations` and `audit_log` are append-only. Never UPDATE/DELETE/TRUNCATE.
Correct mistakes forward with a new row + an audit entry.

When in doubt, invoke the compliance-auditor agent or run `/compliance`.
