# 🗺 OptionPulse — Roadmap & Phases

> 🌸 **Gated phases, not date-locked. The OPRA license (3–6 months) is the critical path — Phase 0 starts everything and runs in parallel with build.**

---

## 📚 Table of Contents

- [🧭 Phasing Philosophy](#-phasing-philosophy)
- [🔓 Phase 0 — Licensing & Validation](#-phase-0--licensing--validation)
- [⚙️ Phase 1 — Ingestion & Classifier](#-phase-1--ingestion--classifier)
- [🧠 Phase 2 — Enrichment & AI](#-phase-2--enrichment--ai)
- [📡 Phase 3 — Delivery & Billing](#-phase-3--delivery--billing)
- [🚀 Phase 4 — Launch](#-phase-4--launch)
- [📈 Phase 5 — Scale](#-phase-5--scale)
- [🚦 Phase Gates Summary](#-phase-gates-summary)

---

## 🧭 Phasing Philosophy

> ⚠️ **Important**
> Do **not** wait for the OPRA license to start building. The license is a 3–6 month bureaucratic process that runs **in parallel** with Phases 1–3. You build and test against the vendor's data internally (allowed under your access license) and only flip the public switch in Phase 4 once redistribution rights are active.

Each phase has an **exit gate**. You do not advance until the gate is met. This prevents building delivery on top of an unstable classifier, or launching before you're legally allowed to redistribute.

---

## 🔓 Phase 0 — Licensing & Validation

**Runs in parallel with everything. Start day one.**

| Workstream | Tasks |
|---|---|
| Licensing | Open Databento account → complete OPRA status questionnaire → get introduced to OPRA → begin Vendor Agreement (3–6 mo) |
| Legal | Draft ToS framing product as "research/data," not advice; subscriber-status attestation language |
| Validation | Launch free "flow of the day" newsletter on **delayed** data; measure list growth + conversion intent |
| Foundations | Repo init, self-hosted dev stack up (`02-DEV-ENVIRONMENT-SETUP.md`), CI runner live |

> ✅ **Exit gate**
> OPRA Vendor Agreement formally initiated **and** ≥1,000 engaged newsletter subscribers.

---

## ⚙️ Phase 1 — Ingestion & Classifier

| Workstream | Tasks |
|---|---|
| Ingestion | Python/asyncio consumer for OPRA feed (vendor); FINRA TRF dark-pool ingest; schema validation + quarantine |
| Event backbone | Redpanda/NATS stream; partition by symbol |
| Classifier | Rust hot-path: side inference (Lee-Ready, scored), sweep detection, **per-ticker-normalized** block flag, open/close via OI delta |
| Storage | ClickHouse schema for flow events (`06-DATA-MODEL.md`) |

> ✅ **Exit gate**
> Classified flow flowing end-to-end internally at **sub-second** latency, no message drops at peak rate, classification confidence labeled.

---

## 🧠 Phase 2 — Enrichment & AI

| Workstream | Tasks |
|---|---|
| Enrichment | Join IV percentile, earnings calendar, Form 4, 0DTE intraday gamma context |
| AI narrative | Claude Haiku service, descriptive-only system prompt |
| Guard rail | Deterministic output filter rejecting advice-like phrasing (`04-COMPLIANCE-PLAYBOOK.md`) |

> ✅ **Exit gate**
> Narratives generated per significant event, **100% passing the advice-filter** in a test battery of adversarial cases.

---

## 📡 Phase 3 — Delivery & Billing

| Workstream | Tasks |
|---|---|
| Alert engine | User-defined filters → multi-channel fan-out (Discord/Telegram/web/API/SMS) |
| Delivery | Idempotent, retry-safe, < 1s p95 from event to push |
| Billing | Stripe tiers; subscriber-status attestation gating data access |
| Auth | Self-hosted Authentik; Discord OAuth linking |

> ✅ **Exit gate**
> Discord alerts + Stripe billing + status gating working end-to-end in **staging**.

---

## 🚦 Phase IL — Interim Launch (Layers 1+2)

> **No OPRA Vendor Agreement required. B-CMP-1 does not block this phase.**
> Dark pool prints (IBKR TWS, $0) + 15-min delayed OPRA options (Polygon free) = the combined signal product deliverable to paying subscribers today.

| Workstream | Tasks |
|---|---|
| Dark pool data | Implement `IBKRAdapter.dark_pool_stream()` — subscribe to consolidated tape via `ib_insync`, filter trades with `exchange="D"` (FINRA TRF), yield `DarkPoolPrint` with `is_simulated=False` |
| Combined signal | `correlation.py` — when a ticker has a large dark pool print AND unusual delayed options activity in the same session, emit a high-confidence combined signal; boost scorer when dark pool context is present |
| Staging validation | End-to-end test: IBKR feed → ingestion → classifier → enrichment → combined signal → delivery → Discord alert |

> ✅ **Exit gate**
> Layers 1+2 alerts generating real (non-simulated) combined signals in staging with live IBKR data. Dark pool prints are `is_simulated=False`.

---

## 🚀 Phase 4 — Launch

| Workstream | Tasks |
|---|---|
| License | **Confirm OPRA agreement is ACTIVE** before any real-time public data |
| Soft launch | Open to newsletter list first; delayed→real-time switch flipped |
| Monitoring | Prometheus/Grafana/Loki live; Alertmanager → Discord |
| Compliance | First monthly subscriber-status reconciliation report |

> ❌ **Critical gate**
> **No real-time OPRA data is shown to any paying user until the Vendor Agreement is active.** This is a legal hard stop, not a soft milestone.

---

## 📈 Phase 5 — Scale

| Workstream | Tasks |
|---|---|
| Scale-out | Migrate Compose → K3s; add classifier replicas per symbol partition |
| API tier | Open Whale-tier API (`05-API-SPEC.md`) |
| Growth | YouTube/X distribution loop; Discord community as retention engine |
| Enterprise | White-glove community feeds; SLA API |

> ✅ **Exit gate**
> **Break-even (~150–200 subs) crossed**, churn < 8%, infra stable under 0DTE volume spikes.

---

## 🚦 Phase Gates Summary

| Phase | Exit Gate | Status |
|---|---|:---:|
| 0 | License initiated + 1k newsletter | 🔄 |
| 1 | Sub-second classified flow, no drops | ⏳ |
| 2 | Narratives 100% pass advice-filter | ⏳ |
| 3 | Discord + Stripe + gating in staging | ✅ |
| IL | Layers 1+2 real signals in staging | 🔄 |
| 4 | License ACTIVE; first paying subs | ⏳ |
| 5 | Break-even crossed | ⏳ |

> 💡 **Pro Tip**
> Track these six gates on a single board. They are the only milestones that matter — everything else is a task underneath one of them.

---

*OptionPulse Roadmap v1.0. Gates over dates.*
