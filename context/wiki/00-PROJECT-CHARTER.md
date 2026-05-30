# 📜 OptionPulse — Project Charter

> 🌸 **The narrative anchor. Sets what/why/who/scope. The enforceable distillation lives in [`docs/BLUEPRINT.md`](../../docs/BLUEPRINT.md) (vision) and [`docs/BOUNDARIES.md`](../../docs/BOUNDARIES.md) (hard limits). When they conflict, BLUEPRINT and BOUNDARIES govern.**

| Field | Value |
|---|---|
| Project | OptionPulse |
| Type | Financial data product (options-flow & dark-pool intelligence) |
| Document | Project Charter v1.0 |
| Status | 🟢 Active |
| Owner | Founder / Product Lead |

---

## 📚 Table of Contents

- [🎯 What](#-what)
- [❓ Why](#-why)
- [👥 Who](#-who)
- [📅 When](#-when)
- [📦 Scope](#-scope)
- [🚫 Out of Scope](#-out-of-scope)
- [✅ Success Criteria](#-success-criteria)
- [⚠️ Constraints & Assumptions](#-constraints--assumptions)
- [🧭 Guiding Principles](#-guiding-principles)

---

## 🎯 What

OptionPulse is a **subscription data product** that ingests US options data (OPRA, via a licensed vendor) and dark-pool prints, classifies order flow in a low-latency engine, enriches each event with market context and a guard-railed AI narrative, and delivers filtered alerts to **Discord (primary), Telegram, web, API, and SMS**.

> ℹ️ **In one sentence**
> "See what large options participants are doing — fast, clearly, 0DTE-first, delivered where you already are (Discord)."

The company **does not trade**. It carries no market exposure. Revenue is purely subscription.

---

## ❓ Why

| Driver | Detail |
|---|---|
| Proven demand | Incumbents (Unusual Whales, FlowAlgo) have large paying bases at $48–149/mo; combined market >$50M ARR |
| Incumbent weakness | Dated UX, slow alerts, shallow filtering, dashboard-centric delivery |
| Structural shift | 0DTE options now drive a dominant share of SPX volume — a category built before 0DTE existed serves it poorly |
| New capability | LLMs make plain-language flow narration economically viable at scale |

> 💡 **Pro Tip**
> We are **taking share with better execution**, not creating demand. That de-risks the market question and makes execution + differentiation the whole game.

---

## 👥 Who

### Team (initial)

| Role | Responsibility |
|---|---|
| Founder / Product | Vision, compliance ownership, distribution |
| Backend / Data eng | Ingestion, classifier, enrichment, delivery |
| Frontend eng (can be same person early) | Dashboard, Discord/Telegram integration |

### Customers (personas)

| Persona | Tier fit |
|---|---|
| Active retail options trader | Starter / Pro |
| Prosumer / part-time professional | Pro / Whale |
| Algo / quant hobbyist | Whale (API) |
| Trading community owner | Enterprise (future) |

> ❌ **Critical**
> Every customer must be classified at signup as **nonprofessional (~$1.25/mo OPRA fee)** or **professional (~$31.50/mo)** — a 25× difference. This is a charter-level requirement, not an implementation detail.

---

## 📅 When

Phases are gated, not date-locked, because the **OPRA license (3–6 months) is the critical path**. See `01-ROADMAP-PHASES.md`.

| Phase | Theme | Gate to exit |
|---|---|---|
| 0 | Licensing + validation | OPRA agreement in motion; newsletter funnel showing intent |
| 1 | Ingestion + classifier | Classified flow flowing internally, sub-second |
| 2 | Enrichment + AI | Descriptive narratives passing the output filter |
| 3 | Delivery + billing | Discord alerts + Stripe live in staging |
| 4 | Launch | License active; first paying subs |
| 5 | Scale | Break-even (~150–200 subs) crossed |

---

## 📦 Scope

- Real-time options-flow classification (sweeps, blocks, side, open/close).
- Dark-pool / off-exchange print visibility.
- 0DTE-specialized analytics.
- Context enrichment (IV percentile, earnings, Form 4).
- Descriptive-only AI narratives.
- Multi-channel alerting (Discord/Telegram/web/API/SMS).
- Subscription billing + subscriber-status compliance.
- Historical replay / backtest hooks.

---

## 🚫 Out of Scope

- ❌ Executing trades or any brokerage function.
- ❌ Investment advice, recommendations, or predictions (regulatory line).
- ❌ Portfolio management or position tracking for users.
- ❌ Non-US markets at launch (separate licensing).
- ❌ Equities/crypto flow at launch (focus = options).

> ⚠️ **Important**
> "Out of scope" is a discipline, not a limitation. The fastest way to sink this product is feature-sprawl that dilutes the 0DTE + Discord wedge or crosses the advice line.

---

## ✅ Success Criteria

| Horizon | Criterion |
|---|---|
| Phase 0 | OPRA vendor agreement initiated; ≥1,000 newsletter subscribers from delayed-data funnel |
| Launch | License active; sub-second alert latency p95; first 50 paying subs |
| Early traction | Cross **break-even (~150–200 subs)** |
| Scale | ~2,000 subs (~$170k net/mo pre-labor at modeled mix) |
| Health | Monthly churn < 8%; compliance report reconciles 100% |

---

## ⚠️ Constraints & Assumptions

### Hard Constraints (non-negotiable)

- OPRA redistribution requires a **direct Vendor Agreement** — $1,500/mo flat + per-user fees, even for one user, even for delayed data.
- Polygon/retail "self-service" tiers **forbid redistribution** — cannot power a paid product.
- AI output must be **descriptive, never directive** (regulatory).
- Subscriber-status gating is mandatory from day one.

### Assumptions (validate with real data)

- 15% professional-user mix (the single most sensitive economic variable).
- Avg revenue/user $85–100; conversion from newsletter funnel TBD.
- Break-even ~150–200 subs derived from the cost model.

---

## 🧭 Guiding Principles

| # | Principle |
|---|---|
| 1 | **Distribution & interpretation are the moat** — not raw data (it's a commodity). |
| 2 | **0DTE-first, Discord-native** — everything else is table stakes. |
| 3 | **Descriptive, never directive** — stay on the research side of the line. |
| 4 | **Self-hosted, zero-cap dev stack** — one box, `docker compose up`. |
| 5 | **Compliance is existential** — treat it as a feature, not overhead. |
| 6 | **License early** — it's the critical path; nothing ships without it. |

---

*OptionPulse Project Charter v1.0 — the source of truth. Amend deliberately.*
