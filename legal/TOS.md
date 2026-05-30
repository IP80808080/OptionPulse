# OptionPulse — Terms of Service

**Effective Date:** 2026-05-31
**Version:** 1.0
**Product version:** 0.1.0

---

## 1. Product Description

OptionPulse is a financial data **research and intelligence platform**. It aggregates, classifies, and presents institutional order-flow data for informational purposes only. The current product delivers:

- **Dark Pool Print Alerts** — institutional block trade data sourced from licensed commercial vendors (Layer 1)
- **Options Flow Analysis** — 15-minute delayed OPRA options data, no real-time component (Layer 2)
- **AI-Generated Narrative Summaries** — descriptive only; governed by §4 and ADR-0002

**Real-Time Options Tier (Layer 3 — currently disabled):** A real-time OPRA options tier is technically implemented but is **not active**. It will be enabled exclusively upon completion and confirmation of an active OPRA Vendor Agreement (tracked as PRB-001). Until that agreement is active, no real-time OPRA data is delivered to any subscriber under any tier or price point. The switch from delayed to real-time is a single configuration change gated by compliance, not a product upgrade available by paying more.

---

## 2. Research Only — Not Investment Advice

OptionPulse is a **research tool**. Nothing on this platform, in any communication channel (Discord, Telegram, email, API, SMS), or in any AI-generated narrative constitutes:

- Investment advice of any kind
- A recommendation to buy, sell, hold, or short any security, option, or derivative
- A trading signal, price target, or directional prediction
- Financial planning, portfolio management, or brokerage guidance

You are solely responsible for your own investment decisions. Past institutional order-flow patterns are not predictive of future price movements. OptionPulse does not know your financial situation, risk tolerance, or investment objectives.

**If you are looking for investment advice, OptionPulse is not the right product for you.**

---

## 3. Subscriber Status Classification (OPRA Compliance)

Where applicable under OPRA display fee rules, all subscribers are classified as either:

- **Non-Professional (nonpro):** Individual natural persons using data for personal, non-business investment decisions. Subject to lower display fees.
- **Professional (pro):** All other users, including but not limited to: those using data in the course of business, on behalf of an employer, for redistribution, or where the platform cannot confirm nonpro status.

**You must self-attest your status accurately.** Providing false status information to obtain lower fees violates OPRA policies and these Terms. Status attestations are recorded in an append-only audit log (ADR-0003) and cannot be retroactively altered.

When Layer 3 (real-time OPRA) becomes active, subscriber-status gating will be enforced at the data-access layer. Until then, these classifications are collected and stored in preparation for that activation.

---

## 4. Descriptive-Only AI Narratives

OptionPulse uses AI to generate narrative summaries of observed order-flow patterns. These narratives are:

- **Descriptive only** — they describe what was observed in the data
- **Never directive** — they do not say what you should do, predict price direction, or characterize trades as "bullish," "bearish," "smart money," or "dumb money"
- **Filtered deterministically** — a rule-based advice-filter runs on every narrative before delivery and blocks any output containing advisory language (ADR-0002, B-AI-1)
- **Adversarially tested in CI** — the filter is tested in every build against a battery of adversarial prompts

If a narrative passes the filter and still reads as advisory to you, that is a bug. Report it.

---

## 5. Data Licensing and Redistribution

**Dark Pool Prints (Layer 1):** Sourced from licensed commercial data vendors. Redistribution of raw data outside the OptionPulse platform is prohibited. Your subscription grants access to processed alerts and summaries, not raw data export.

**Delayed OPRA Options (Layer 2):** 15-minute delayed options data carries no per-user OPRA display fees. You may use alerts and summaries for personal research. Automated redistribution or resale is prohibited.

**Real-Time OPRA (Layer 3 — not yet active):** When enabled, access will be subject to OPRA's subscriber classification, display fee, and redistribution terms in full. Additional terms will be presented at that time.

You may not scrape, bulk-export, or systematically copy OptionPulse data for redistribution, resale, or to build competing products.

---

## 6. Data Accuracy and Timeliness

Market data is provided "as is." OptionPulse makes no warranty that:

- Dark pool print data is complete, instantaneous, or free of vendor-side gaps
- Delayed OPRA options data is accurate to the tick or gap-free
- AI narrative summaries correctly characterize the significance of any trade
- Any alert will be delivered before a corresponding price move

Institutional order flow is one signal among many. Large trades do not always precede price movements. Correlation observed in historical data may not persist.

---

## 7. No Warranty; Limitation of Liability

THE PLATFORM IS PROVIDED "AS IS" WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED. TO THE MAXIMUM EXTENT PERMITTED BY LAW, OPTIONPULSE AND ITS OPERATORS SHALL NOT BE LIABLE FOR ANY TRADING LOSSES, LOST PROFITS, OR CONSEQUENTIAL DAMAGES ARISING FROM USE OF THIS PLATFORM OR RELIANCE ON ITS OUTPUTS, REGARDLESS OF CAUSE.

---

## 8. Prohibited Uses

You may not use OptionPulse to:

- Make, facilitate, or advise on investment decisions on behalf of third parties without appropriate regulatory registration
- Redistribute, resell, or sublicense data in any form
- Reverse-engineer or systematically harvest platform data
- Train machine learning models on OptionPulse-generated narratives or derived datasets without written permission

---

## 9. Account Termination

We reserve the right to terminate accounts that: provide false subscriber-status attestations, violate data redistribution terms, attempt to circumvent access controls, or engage in prohibited uses listed in §8.

---

## 10. Changes to These Terms

We will notify active subscribers of material changes via the registered contact method at least 14 days before the change takes effect. Continued use after that date constitutes acceptance.

---

## 11. Governing Law

These Terms are governed by the laws of the applicable jurisdiction of the operators, without regard to conflict-of-law provisions. Disputes shall be resolved in the courts of that jurisdiction.

---

*References: ADR-0002 (descriptive-only AI), ADR-0003 (append-only compliance tables + status gating), ADR-0005 (three-layer data strategy), PRB-001 (OPRA Vendor Agreement tracker)*
