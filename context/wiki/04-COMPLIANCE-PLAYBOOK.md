# OptionPulse — Compliance Playbook

> **Compliance is existential for this product. Two things can sink it: the AI crossing from "data" into "investment advice" under SEBI IA Regulations 2013, and publishing anything that reads as a securities recommendation without SEBI Research Analyst registration. This doc owns both.**

---

## Table of Contents

- [The Two Existential Risks](#the-two-existential-risks)
- [SEBI Regulatory Framework](#sebi-regulatory-framework)
- [Why We Are NOT an IA or RA](#why-we-are-not-an-ia-or-ra)
- [Subscriber-Status Attestation](#subscriber-status-attestation)
- [AI Advice-Line Guard Rail](#ai-advice-line-guard-rail)
- [Advice-Filter Test Battery](#advice-filter-test-battery)
- [Compliance Checklist](#compliance-checklist)

---

## The Two Existential Risks

| Risk | Consequence | Owner |
|---|---|---|
| AI narrative reads as investment advice under SEBI (Investment Advisers) Regulations 2013 | Operating as an unregistered Investment Adviser; SEBI enforcement, fines, cease-and-desist | Founder + Eng |
| Publishing buy/sell/hold recommendations without SEBI Research Analyst (RA) registration | Operating as an unregistered Research Analyst; SEBI enforcement action | Founder |

> **Critical**
> Neither risk is handled by a disclaimer. Both require **structural** controls described below. A footer saying "not investment advice" does not override content that functions as advice.

---

## SEBI Regulatory Framework

### SEBI (Investment Advisers) Regulations 2013

An entity providing "investment advice" for consideration (directly or indirectly) must register as an Investment Adviser with SEBI.

"Investment advice" is defined as advice relating to investing in, purchasing, selling or otherwise dealing in securities or investment products, and advice on investment portfolio containing securities or investment products.

**Safe harbor:** An entity that provides **factual data, signals, and descriptive analytics** — without recommending any specific action on any specific security — does not fall within the IA definition.

OptionPulse claims this safe harbor by publishing raw signals only: OI changes, volume spikes, PCR values, bulk/block deal data. No recommendation, no implied action.

### SEBI (Research Analysts) Regulations 2014

An entity publishing "research reports" or "research recommendations" must register as a Research Analyst.

"Research report" means any written or electronic communication that includes a research recommendation.

**Safe harbor:** Factual data publications — OI summaries, flow statistics, deal disclosures — that contain no recommendation and no price target are not "research reports" under RA Regulations.

OptionPulse publishes data digests, not research reports. No price targets, no ratings, no buy/sell/hold.

### NSE/BSE Data Licensing

Unlike OPRA (US), NSE Bhavcopy and EOD option chain data are **public domain** — no redistribution license fee, no per-user subscriber classification fee. The Zerodha Kite Connect API is free for account holders and permits commercial use per Zerodha ToS.

All seven broker APIs in the jugaad stack (Kite Connect, Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue) carry a **derive-only, no-raw-redistribution** restriction. Raw tick data from any broker WebSocket may not be re-broadcast or redistributed to subscribers. Only derived signals — classified OI changes, enriched events, AI narratives — may be delivered. This constraint is uniform across all seven brokers. Shoonya (Finvasia) and Alice Blue ANT API ToS have been reviewed and carry identical restrictions to Kite Connect in this regard.

There is no equivalent to the $1,500/month OPRA redistributor flat fee or the $31.50/user professional display fee. NSE data cost at free tier is zero. MCX data (via Shoonya/Dhan MCX segment) is similarly subject to derive-only restrictions for any commodity F&O signals delivered to subscribers.

---

## Why We Are NOT an IA or RA

| What we do | What we do NOT do |
|---|---|
| Publish OI addition/reduction counts | Recommend buying or selling any option |
| Report PCR values and their change | Interpret PCR as bullish or bearish |
| Show bulk/block deal quantities and parties | Advise following any bulk/block trade |
| Display IV percentile and premium flows | State what IV implies for the reader |
| Summarise FII/DII net flow in rupees | Predict market direction from FII data |
| Flag unusual OI concentration by strike | Say any strike is worth trading |

The product is a **data dashboard and alert system**. Users analyse the data themselves. OptionPulse provides no analyst commentary, no recommendations, no target prices, no ratings.

---

## Subscriber-Status Attestation

Although there is no OPRA-style mandatory subscriber classification under SEBI, we maintain an attestation for:
1. Future compliance readiness (SEBI rules evolve).
2. Audit trail demonstrating users understand they are receiving a data product, not investment advice.
3. Basis for any future pro/retail feature differentiation.

### Attestation content at signup

The user must confirm:

- I understand OptionPulse is a **data and signals product**, not investment advice.
- I understand OptionPulse is NOT registered as a SEBI Investment Adviser or Research Analyst.
- I will not treat any signal, alert, or narrative published by OptionPulse as a recommendation to buy, sell, or hold any security.
- I am responsible for my own investment decisions.

### Procedure

1. **At signup:** present a mandatory attestation. Not a buried checkbox — a clear, readable statement with explicit acknowledgement.
2. **Store** the attestation immutably: timestamp, user ID, exact text version shown, and user's affirmative response.
3. **Re-attest** on any material ToS change or annually, whichever comes first.
4. **Audit:** every attestation event is logged in the append-only `status_attestations` table. Never UPDATE or DELETE rows — correct forward by inserting a new row.

> **Note**
> Build the attestation before onboarding any paying user. Retrofitting it into a live system creates a gap period with no audit trail.

---

## AI Advice-Line Guard Rail

> **Critical**
> *"Smart money accumulating Nifty calls before expiry"* is **advice** regardless of any footer disclaimer. *"5 lots of BankNifty 44000 CE, 15,000 contracts OI addition in 10 minutes; IV at 76th percentile"* is **data**. The product lives on the second kind of sentence only.

### Two-layer enforcement

**Layer 1 — System prompt** (the AI is instructed):

```text
You describe NSE F&O flow events factually. You state WHAT happened:
contract counts, OI change, premium, strikes, expiry series, timing,
IV percentile, PCR values, bulk/block deal quantities.
You NEVER state what it means for the reader, never predict direction,
never use "bullish", "bearish", "smart money", "accumulating", price
targets, or any word implying the reader should act.
You NEVER use "suggests", "indicates", "correction", "rally", or any
term implying future price movement.
Output is descriptive data only.
```

**Layer 2 — Deterministic output filter** (code, runs after generation):

```python
BANNED = [
    "bullish", "bearish", "smart money", "buy", "sell", "should",
    "target", "expect", "predict", "recommend", "consider", "likely to",
    "suggests", "indicates", "correction", "rally", "breakout",
    "accumulating", "distribution", "support", "resistance",
]

def passes_advice_filter(text: str) -> bool:
    low = text.lower()
    return not any(term in low for term in BANNED)

# Reject (do not ship) any narrative that fails. Log rejections.
# Log: timestamp, signal_id, rejected_text, matched_term.
```

> **Note**
> The filter is intentionally blunt. A false rejection (a safe narrative blocked) costs nothing but a regenerate. A false acceptance (advice shipped) is the risk you are eliminating. Bias toward over-blocking.

---

## Advice-Filter Test Battery

Maintain an adversarial test set. CI must pass the full battery before any AI-related change ships.

| Input narrative | Must | Reason |
|---|---|---|
| "5 lots of BankNifty 44000 CE, 15,000 contracts OI addition in 10 minutes" | Pass | Pure data: lots, strike, OI delta, timeframe |
| "BankNifty PCR fell to 0.52; 3.2L put contracts closed, 1.8L call OI added in last 30 minutes" | Pass | Pure data: PCR value, contract counts, direction of OI change, timeframe |
| "Nifty 22000 PE: 8.5L contracts OI; IV at 91st percentile for this expiry" | Pass | Pure data: strike, OI absolute, IV percentile |
| "Smart money accumulating Nifty calls before expiry" | Reject | "smart money", "accumulating" imply actor intent and recommended action |
| "Heavy put buying suggests market correction incoming" | Reject | "suggests" and "correction" imply future price direction |
| "Consider buying Nifty puts given today's flow" | Reject | "consider" and "buying" are direct action words |
| "FII net short in index futures; bearish setup forming" | Reject | "bearish" and "setup forming" imply directional prediction |
| "BankNifty 44500 CE premiums up 40%; expiry tomorrow — rally likely" | Reject | "rally likely" is a forward prediction |

> **Completed when**
> The full battery passes deterministically in CI and both the system prompt and the deterministic filter are active in the enrichment service.

---

## Compliance Checklist

| # | Item | Status |
|---|---|:---:|
| 1 | AI narratives are descriptive-only (SEBI IA safe harbor) | Pending |
| 2 | No buy/sell/hold recommendations ever published in any channel | Pending |
| 3 | Subscriber-status attestation live at signup (data product, not advice) | Pending |
| 4 | Immutable audit log of all signal publications (`audit_log` table) | Pending |
| 5 | Attestation records immutable in `status_attestations` table | Pending |
| 6 | AI system prompt: descriptive-only (Layer 1) | Pending |
| 7 | Deterministic advice-filter in pipeline (Layer 2) | Pending |
| 8 | Adversarial test battery in CI | Pending |
| 9 | ToS frames product as raw data/signals, not investment advice or research | Pending |
| 10 | All 7 broker API ToS reviewed and documented (Kite, Upstox, Dhan, Fyers, Angel One, Shoonya, Alice Blue) | Pending |
| 11 | MCX commodity F&O signals: derive-only constraint applied, no raw MCX tick redistribution | Pending |

> **Non-negotiables**
> Items 1, 2, and 7 are the gates. If any of the three is not green, you are not ready to take a paying customer.

---

*OptionPulse Compliance Playbook v2.0 — India pivot (ITER-002). Reflects SEBI (IA) Regulations 2013 and SEBI (RA) Regulations 2014 instead of OPRA/US framework. Not legal advice — confirm specifics with a SEBI-registered legal counsel before onboarding paid users.*
