# ✅ OptionPulse — Initialization Checklist

> 🌸 **Ordered day-0 → day-30 task list. The ordering matters: the OPRA license starts first because it's the longest pole in the tent.**

---

## 📚 Table of Contents

- [🔴 Day 0 — Critical Path Starts](#-day-0--critical-path-starts)
- [🟠 Days 1–3 — Foundations](#-days-13--foundations)
- [🟡 Days 4–10 — Pipeline Skeleton](#-days-410--pipeline-skeleton)
- [🟢 Days 11–20 — Classifier & Storage](#-days-1120--classifier--storage)
- [🔵 Days 21–30 — Enrichment & Validation Funnel](#-days-2130--enrichment--validation-funnel)
- [📋 Master Checklist](#-master-checklist)

---

## 🔴 Day 0 — Critical Path Starts

> ❌ **Critical**
> The OPRA Vendor Agreement takes **3–6 months** and cannot be rushed. If you do only one thing on day 0, do this. Everything else can catch up; the license cannot.

- [ ] Create Databento account; complete the OPRA subscriber-status questionnaire.
- [ ] Request introduction to OPRA to begin the Vendor Agreement.
- [ ] Note the expected 3–6 month timeline against your launch plan.
- [ ] Draft initial ToS language: "research/data," **not** advice; subscriber-status attestation.

---

## 🟠 Days 1–3 — Foundations

- [ ] Initialize repo on self-hosted **Gitea**.
- [ ] Add `.gitignore` (include `.env`), `README`, `docs/` (governed docs OS).
- [ ] Familiarize with [`docs/PLAYBOOK.md`](../../docs/PLAYBOOK.md) — the authoritative Phase 0 step catalog (S0.1–S0.4) with exact commit templates for every action.
- [ ] Bring up the dev stack: `docker compose up -d` (`02-DEV-ENVIRONMENT-SETUP.md`).
- [ ] Register the **Gitea Actions runner** (unlimited CI minutes).
- [ ] Commit a trivial CI pipeline (lint + test) and confirm it runs on the self-hosted runner.
- [ ] Set up Prometheus + Grafana + Loki dashboards (empty but wired).

> ✅ **Completed when**
> A push to the repo triggers a green CI run on your own runner, and `docker compose ps` shows every service healthy.

---

## 🟡 Days 4–10 — Pipeline Skeleton

- [ ] Define the **event schema** for a classified flow event (`06-DATA-MODEL.md`).
- [ ] Create the Redpanda topic `flow.events`.
- [ ] Build the ingestion service skeleton (Python/asyncio) — consume **sample/recorded** data first (no license needed yet).
- [ ] Write schema validation + a quarantine path for malformed messages.
- [ ] Publish validated events to the stream.
- [ ] Stand up the delivery service skeleton — consume the stream, log events (no real channels yet).

---

## 🟢 Days 11–20 — Classifier & Storage

- [ ] Build the Rust classifier service.
- [ ] Implement side inference (Lee-Ready) with a **confidence score** on every call.
- [ ] Implement sweep detection (cross-exchange near-simultaneous fills).
- [ ] Implement the **per-ticker-normalized** block flag (normalize by avg volume/OI — not a fixed contract count).
- [ ] Implement open/close inference via OI delta.
- [ ] Create the ClickHouse flow-events table; persist classified events.
- [ ] Add classifier metrics to Prometheus (throughput, drop rate, latency).

> ⚠️ **Important**
> Do not ship a fixed ">1000 contracts" block rule. 1,000 contracts is noise on SPY and a major event on a thin name. Normalize per ticker or you ship a noise firehose.

---

## 🔵 Days 21–30 — Enrichment & Validation Funnel

- [ ] Build enrichment service: IV percentile, earnings calendar, Form 4, 0DTE gamma context.
- [ ] Add the AI narrative service in **stub or local-Ollama** mode (no spend yet).
- [ ] Implement the **descriptive-only output filter** with an adversarial test set (`04-COMPLIANCE-PLAYBOOK.md`).
- [ ] Launch the free **"flow of the day" newsletter** on delayed/sample data — start the validation funnel.
- [ ] Instrument newsletter growth + click intent.

> ✅ **Phase 0 exit gate**
> OPRA agreement initiated + newsletter funnel live and growing. You are now building Phases 1–3 in parallel while the license processes.

---

## 📋 Master Checklist

| # | Task | Phase | Blocking? |
|---|---|---|:---:|
| 1 | Start OPRA Vendor Agreement | 0 | 🔴 Yes — critical path |
| 2 | Draft research-not-advice ToS | 0 | 🟠 |
| 3 | Repo + dev stack + CI runner | 0 | 🟠 |
| 4 | Event schema + stream | 1 | 🟡 |
| 5 | Ingestion skeleton (sample data) | 1 | 🟡 |
| 6 | Rust classifier (scored, normalized) | 1 | 🟢 |
| 7 | ClickHouse persistence | 1 | 🟢 |
| 8 | Enrichment + AI stub | 2 | 🔵 |
| 9 | Advice-filter + adversarial tests | 2 | 🔴 Yes — regulatory |
| 10 | Newsletter validation funnel | 0 | 🟢 |

> 💡 **Pro Tip**
> Items 1 and 9 are the two that can actually sink the project (legal + regulatory). Treat them as blocking; the rest is recoverable engineering.

---

*OptionPulse Initialization Checklist v1.0. Order is the point.*
