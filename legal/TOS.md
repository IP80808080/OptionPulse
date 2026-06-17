# OptionPulse — Terms of Service

**Effective Date:** 2026-06-05
**Version:** 2.1 (India pivot)
**Product version:** 0.2.0

> **Rev 2.1 (2026-06-17):** Corrected the Tier 1 (PUBLIC PAID) entitlement to match the access
> layer — PAID receives the core signal set (15 of the 25 detection types), not all 25. No paid
> subscribers exist yet (pre-launch), so no prior-notice obligation arises.

---

## 1. Product Description

OptionPulse is an **Indian F&O intelligence platform**. It ingests, classifies, and presents options and futures order-flow data from NSE and BSE for informational and research purposes only. The product covers Nifty 50, Bank Nifty, Nifty Financial Services, Nifty Midcap Select, and individual stock F&O instruments listed on NSE/BSE.

OptionPulse delivers the following signal types (collectively, the "Signals"):

OI_SPIKE, OI_VELOCITY, OI_DRAIN, PCR_EXTREME, PCR_TREND, SWEEP, BLOCK_DEAL, BULK_DEAL, GEX_FLIP, GEX_EXTREME, MAX_PAIN_DIVERGENCE, INDIA_VIX_SPIKE, INDIA_VIX_THRESHOLD, IV_PERCENTILE_EXTREME, PUT_WRITING, CALL_WRITING, SHORT_COVER, LONG_UNWIND, FII_CAPITULATION, FII_ACCUMULATION, INSIDER_BUY, DELIVERY_SPIKE, SECTOR_ROTATION, EXPIRY_SETUP, YOUTUBE_SENTIMENT.

### Subscriber Tiers

| Tier | Description | Access |
|---|---|---|
| **Tier 0 — FOUNDER** | Developer/operator accounts (internal only, not publicly available) | All 25 signals, real-time, all delivery channels |
| **Tier 1 — PUBLIC PAID** | Public subscribers at ₹499–999/month | Core signal set (15 of the 25 detection types), 15-minute delay, email + Telegram |
| **Tier 2 — FREE TRIAL** | 7-day trial period only | EOD signals only, email digest only; hard paywall at day 8 |

No tier beyond TRIAL is provided free of charge to the general public. FOUNDER accounts are not sold.

---

## 2. Research Only — Not Investment Advice

OptionPulse is a **financial data research tool**. It is registered and operated in India and is expressly designed to remain outside the scope of:

- **SEBI (Investment Advisers) Regulations, 2013** — OptionPulse does not provide personalised investment advice and is not registered as an Investment Adviser under these regulations.
- **SEBI (Research Analysts) Regulations, 2014** — OptionPulse does not issue research reports, recommendations, or analyst opinions as defined under these regulations.

Nothing on this platform, in any communication channel (email, Telegram, WhatsApp, API response, or AI-generated narrative), constitutes:

- Investment advice of any kind
- A recommendation to buy, sell, hold, or short any security, equity, option, future, or derivative
- A trading signal, price target, or directional prediction
- Financial planning, portfolio management, or brokerage services
- Research reports as defined under SEBI (Research Analysts) Regulations, 2014

**You are solely responsible for your own investment and trading decisions.** Past order-flow patterns, OI data, and bulk/block deal activity are not predictive of future price movements. OptionPulse does not assess your financial situation, risk tolerance, or investment objectives.

**If you require personalised investment advice, consult a SEBI-registered Investment Adviser.**

---

## 3. Data Sources and Redistribution

### 3.1 NSE Bhavcopy and Public NSE/BSE Data

End-of-day (EOD) price, open interest, volume, and delivery data sourced from NSE Bhavcopy CSV files are in the public domain as published by NSE. Bulk deal and block deal data, FII/DII provisional data, and corporate announcement data are sourced from official NSE/BSE public portals.

Use of this public data within OptionPulse is for processing, classification, and presentation in aggregated signal form only.

### 3.2 Broker API Data (Zerodha Kite Connect and Fallback Brokers)

Live and near-live F&O data is sourced via Zerodha Kite Connect WebSocket and REST APIs, and optionally via Upstox, Dhan, Fyers, or Angel One APIs as fallback feeds. Use of this data is governed by the respective broker's API Terms of Service.

**Raw broker API data is not redistributed.** OptionPulse delivers only derived signals, classifications, and aggregated statistics. No tick-level or raw order-book data from broker APIs is transmitted to any subscriber.

### 3.3 No Redistribution

You may not:

- Redistribute, resell, or sublicense any data, signal, or output from OptionPulse in any form
- Bulk-export or systematically copy platform outputs to build competing products
- Reverse-engineer OptionPulse's signal classification logic from delivered outputs
- Train machine learning models on OptionPulse-generated narratives, signals, or derived datasets without prior written permission from OptionPulse operators

Your subscription grants you access to processed alerts, summaries, and signal classifications for personal research use only.

---

## 4. AI-Generated Content

OptionPulse uses AI language models to generate narrative summaries of observed market patterns. These narratives are:

- **Descriptive only** — they describe what was observed in the ingested data
- **Never directive** — they do not say what you should do, predict price direction, characterise market participants as "smart money," or use language that would constitute investment advice
- **Filtered deterministically** — a rule-based advice-filter runs on every AI-generated narrative before delivery and blocks any output containing advisory, directional, or predictive language (governed by internal policy B-AI-1)
- **Adversarially tested in CI** — the filter is tested in every build against a battery of adversarial prompts

Prohibited language in AI narratives includes but is not limited to: "bullish," "bearish," "you should," "target," "buy," "sell," "smart money," "dumb money," "will move," "expects," "predicts."

If a delivered narrative reads as advisory or directional to you, report it as a bug. It will be corrected.

---

## 5. Subscriber Classification and Tier Gating

### 5.1 Tier Classification

Your access tier is determined at account creation and enforced at the data-access layer:

- **FOUNDER (Tier 0):** Operator-controlled. Not publicly available.
- **PUBLIC PAID (Tier 1):** Requires active paid subscription via Razorpay. Lapsed subscriptions revert to no-access after a 48-hour grace period.
- **FREE TRIAL (Tier 2):** 7 calendar days from activation. On day 8, access terminates automatically and a hard paywall is presented. No extension of trial period is provided.

### 5.2 EOD vs. Real-Time Gating

- **Tier 2 (TRIAL):** EOD signals only. No intraday or real-time data is delivered under any circumstance.
- **Tier 1 (PAID):** Signals with a 15-minute delay from the source timestamp.
- **Tier 0 (FOUNDER):** Real-time signals.

Real-time delivery to Tier 1 or Tier 2 accounts is not available at any price. Tier gating is enforced in software and cannot be bypassed.

### 5.3 Audit Log

Subscriber tier assignments, activations, and lapses are recorded in an append-only audit log. These records are never modified or deleted. Corrections are made by forward-entry only.

---

## 6. Payment Terms

### 6.1 Payment Processor

All payments are processed via **Razorpay** in **Indian Rupees (INR)**. OptionPulse does not store card or UPI credentials. Payment disputes are governed by Razorpay's terms and the applicable card network or UPI operator terms.

### 6.2 Subscription Pricing

Current pricing is ₹499–999/month for Tier 1 (PUBLIC PAID) access. Pricing is subject to change with 14 days' notice to active subscribers via registered email.

### 6.3 Trial and Refund Policy

- The 7-day FREE TRIAL is available once per email address. Creating multiple accounts to extend trial access is prohibited and will result in all accounts being terminated.
- After the trial period expires, Tier 1 access requires an active paid subscription.
- **No refunds are issued after the trial period has been used.** If you subscribe to Tier 1 and subsequently cancel, access continues until the end of the paid billing period; no partial refunds are provided.
- Refunds before any trial usage, within 24 hours of first Tier 1 payment if no signals were delivered, may be considered at operator discretion.

### 6.4 Subscription Cancellation

You may cancel your subscription at any time via the account portal or by contacting support. Cancellation takes effect at the end of the current billing period.

---

## 7. Prohibited Use

You may not use OptionPulse to:

- Provide investment advice, recommendations, or trading signals to third parties, whether or not you hold a SEBI registration
- Redistribute, resell, white-label, or sublicense any OptionPulse output, signal, narrative, or data
- Systematically harvest, scrape, or export platform outputs for any purpose other than personal research
- Attempt to circumvent tier gating, paywall enforcement, or access controls
- Create multiple accounts to extend trial access or obtain any tier benefit without payment
- Use platform outputs to train, fine-tune, or evaluate machine learning models without written permission
- Use platform outputs in any way that would constitute holding out OptionPulse signals as investment research reports under SEBI (Research Analysts) Regulations, 2014

---

## 8. Data Accuracy and Limitation of Liability

### 8.1 Data Accuracy

Market data is provided "as is" from NSE/BSE public sources and broker APIs. OptionPulse makes no warranty that:

- OI, price, volume, or delivery data is complete, accurate to the tick, or gap-free
- Bulk/block deal data reflects all transactions executed on the exchange on any given day
- AI narrative summaries correctly characterise the significance of any observed pattern
- Any signal or alert will be delivered before a corresponding price move occurs

### 8.2 Limitation of Liability

TO THE MAXIMUM EXTENT PERMITTED BY APPLICABLE INDIAN LAW, OPTIONPULSE AND ITS OPERATORS SHALL NOT BE LIABLE FOR ANY TRADING LOSSES, LOST PROFITS, LOST OPPORTUNITY, OR CONSEQUENTIAL, INCIDENTAL, SPECIAL, OR PUNITIVE DAMAGES ARISING FROM USE OF THIS PLATFORM, RELIANCE ON ITS OUTPUTS, OR ANY FAILURE OR DELAY IN DELIVERY OF SIGNALS, REGARDLESS OF CAUSE OR THEORY OF LIABILITY.

YOUR SOLE REMEDY FOR DISSATISFACTION WITH THE PLATFORM IS CANCELLATION OF YOUR SUBSCRIPTION.

---

## 9. Account Termination

OptionPulse reserves the right to suspend or terminate accounts that:

- Create multiple accounts to circumvent trial restrictions
- Redistribute or resell platform outputs in violation of §7
- Attempt to bypass tier gating or access controls
- Provide false information during account registration
- Engage in any prohibited use listed in §7

Terminated accounts are not entitled to a refund of any prepaid subscription period.

---

## 10. Changes to These Terms

We will notify active Tier 1 subscribers of material changes via registered email at least **14 days** before the change takes effect. Continued use of the platform after that date constitutes acceptance of the revised Terms. The current version of these Terms is always available at the URL where you accessed this document.

---

## 11. Governing Law and Dispute Resolution

These Terms of Service are governed by and construed in accordance with the **laws of India**, including but not limited to:

- SEBI (Investment Advisers) Regulations, 2013
- SEBI (Research Analysts) Regulations, 2014
- The Information Technology Act, 2000 and rules thereunder
- The Consumer Protection Act, 2019 (to the extent applicable)

Any dispute arising from or relating to these Terms or use of OptionPulse shall be subject to the **exclusive jurisdiction of the courts of India**. Before initiating formal proceedings, parties agree to attempt resolution in good faith via written notice to the contact address below.

---

## 12. Contact

For questions regarding these Terms, data handling, or subscription issues:

**Email:** teamone@infotech.works
**Product:** OptionPulse — Indian F&O Intelligence
**Operator:** OptionPulse (internal development build, v0.2.0)

---

*Internal references: B-AI-1 (descriptive-only AI narratives), B-CMP-1 (SEBI IA/RA boundary), B-CMP-2 (append-only audit tables), B-CMP-3 (tier gating enforcement), B-DATA-1 (broker API ToS compliance), B-SEC-1 (no standing credentials)*
