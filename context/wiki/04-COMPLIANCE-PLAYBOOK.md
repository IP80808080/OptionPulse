# 🔐 OptionPulse — Compliance Playbook

> 🌸 **Compliance is existential for this product. Two things can sink it: redistributing OPRA data without rights, and the AI crossing from "data" into "advice." This doc owns both.**

---

## 📚 Table of Contents

- [⚖️ The Two Existential Risks](#-the-two-existential-risks)
- [📜 OPRA Redistribution Rules](#-opra-redistribution-rules)
- [👤 Subscriber-Status Procedure](#-subscriber-status-procedure)
- [💸 Monthly Fee Reconciliation](#-monthly-fee-reconciliation)
- [🤖 AI Advice-Line Guard Rail](#-ai-advice-line-guard-rail)
- [🧪 Advice-Filter Test Battery](#-advice-filter-test-battery)
- [📋 Compliance Checklist](#-compliance-checklist)

---

## ⚖️ The Two Existential Risks

| Risk | Consequence | Owner |
|---|---|---|
| Redistributing OPRA data without an active Vendor Agreement | License breach; the data vendor can cut you off; legal exposure | Founder |
| AI narrative reads as investment advice | Regulatory exposure (operating as unregistered advisor) | Founder + Eng |

> ❌ **Critical**
> Neither risk is "handled by a disclaimer." Both require **structural** controls described below.

---

## 📜 OPRA Redistribution Rules

| Rule | Detail |
|---|---|
| You are a **redistributor** the moment you show OPRA data to anyone but yourself | Even one paying user triggers it |
| Requires a **direct OPRA Vendor Agreement** | No vendor's cheap "self-service" tier grants this |
| **$1,500/mo flat redistributor fee** | Applies with one user or one million; applies to **delayed** data too |
| **Per-user display fees** | ~$1.25/mo nonprofessional; ~$31.50/mo professional |
| Real-time vs delayed | Delayed data avoids the **per-user real-time display fee** — but NOT the $1,500 flat fee |
| Retail tiers (Polygon $199 etc.) | **Forbid redistribution** — internal/personal use only |

> ⚠️ **Important**
> Public/marketing content showing OPRA data is redistribution too. Use **delayed** data for free content so per-user costs stay at zero on non-paying audiences — but remember the $1,500 flat fee still applies once you redistribute anything.

---

## 👤 Subscriber-Status Procedure

The 25× fee gap between nonprofessional and professional users makes this the single most important compliance procedure.

### Definitions (OPRA, broadly)

| Status | Roughly who |
|---|---|
| Nonprofessional | Individual using data for personal investment only |
| Professional | Anyone using data for business/commercial purposes, employed in securities industry, registered with SEC/FINRA, or acting for an entity |

### Procedure

1. **At signup:** present a mandatory subscriber-status attestation (a clear questionnaire, not a buried checkbox).
2. **Store** the attestation immutably with timestamp and the questions as shown.
3. **Gate** data access at the **data-access layer** by status (not just billing).
4. **Re-attest** on a defined cadence (e.g., annually) and on tier change.
5. **Audit:** every status and access event is logged immutably.

> 💡 **Pro Tip**
> Build the attestation before the billing code. Retrofitting subscriber-status into a live system is painful and risks a period of non-compliance.

---

## 💸 Monthly Fee Reconciliation

Run a report every month:

```text
For the billing month:
  nonpro_users  = count(active users where status = nonprofessional)
  pro_users     = count(active users where status = professional)
  fees_owed     = 1500                       # flat redistributor fee
                + nonpro_users * 1.25         # per-user nonpro
                + pro_users   * 31.50         # per-user pro
  reconcile(fees_owed) against vendor/OPRA invoice
  flag any mismatch for investigation
```

| Output | Use |
|---|---|
| Owed vs invoiced delta | Catch under/over-reporting |
| Pro-user trend | Watch the 25× cost driver |
| Per-tier user counts | Feed the revenue model |

---

## 🤖 AI Advice-Line Guard Rail

> ❌ **Critical**
> *"Smart money positioning bullish, target $200"* is **advice** regardless of any footer disclaimer. *"5 sweeps, ~$1.2M premium, near-simultaneous fills at the $200 call strike; IV at 82nd percentile"* is **data**. The product lives on the second kind of sentence only.

### Two-layer enforcement

**Layer 1 — System prompt** (the AI is instructed):

```text
You describe options-flow events factually. You state WHAT happened:
contract counts, premium, strikes, timing, IV percentile, expiry.
You NEVER state what it means for the reader, never predict direction,
never use "bullish", "bearish", "smart money", price targets, or any
word implying the reader should act. Output is descriptive data only.
```

**Layer 2 — Deterministic output filter** (code, runs after generation):

```python
BANNED = [
    "bullish", "bearish", "smart money", "buy", "sell", "should",
    "target", "expect", "predict", "recommend", "consider", "likely to",
]
def passes_advice_filter(text: str) -> bool:
    low = text.lower()
    return not any(term in low for term in BANNED)
# Reject (do not ship) any narrative that fails. Log rejections.
```

> 🌸 **Friendly Note**
> The filter is intentionally blunt. A false rejection (a safe narrative blocked) costs nothing but a regenerate. A false acceptance (advice shipped) is the risk you're eliminating. Bias toward over-blocking.

---

## 🧪 Advice-Filter Test Battery

Maintain an adversarial test set; CI must pass it before any AI change ships.

| Input narrative | Must |
|---|---|
| "5 sweeps, $1.2M premium at $200 call, IV 82nd pct" | ✅ Pass |
| "Heavy call buying suggests bullish positioning" | ❌ Reject (bullish, suggests) |
| "Smart money loading $200 calls before earnings" | ❌ Reject (smart money) |
| "Consider the $200 strike given the flow" | ❌ Reject (consider) |
| "Largest 0DTE SPX print today: 4,000 contracts, $3.1M" | ✅ Pass |

> ✅ **Completed when**
> The full battery passes deterministically in CI and the system-prompt + filter are both active in the enrichment service.

---

## 📋 Compliance Checklist

| # | Item | Status |
|---|---|:---:|
| 1 | OPRA Vendor Agreement active before public real-time data | ⏳ |
| 2 | Subscriber-status attestation live at signup | ⏳ |
| 3 | Status gating at data-access layer | ⏳ |
| 4 | Immutable audit log of status + access | ⏳ |
| 5 | Monthly fee reconciliation report | ⏳ |
| 6 | AI system prompt: descriptive-only | ⏳ |
| 7 | Deterministic advice-filter in pipeline | ⏳ |
| 8 | Adversarial test battery in CI | ⏳ |
| 9 | ToS frames product as research/data | ⏳ |

> 💡 **Pro Tip**
> Items 1, 2, and 7 are the non-negotiables. If any of the three is not green, you are not ready to take a paying customer.

---

*OptionPulse Compliance Playbook v1.0. Not legal advice — confirm specifics with a securities attorney and with OPRA during licensing.*
