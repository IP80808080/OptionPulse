<div align="center">

# 📓 PLAYBOOK — Step Catalog & Current-Step Pointer

> 🌸 **The 4th brain. Drives `/flow next`.** A flat, ordered list of concrete steps. FLOW reads this to know exactly what to do next, which files to touch, which docs to trigger, and how to commit.

**Owns:** the step catalog + current-step pointer + git conventions &nbsp;•&nbsp; **Version:** `1.0`
**Project Version:** `0.1.0` &nbsp;•&nbsp; **Iteration:** `ITER-001`

</div>

---

## 📍 Current Position

| Field | Value |
|---|---|
| Phase | **IL — Interim Launch (Layers 1+2)** |
| Current Step | **IL-1 — Implement IBKR dark pool adapter** |
| Branch | `il/il1-ibkr-dark-pool` |
| Blocked by | — |

---

## 🧭 Git Conventions (apply to every step)

- One commit per step. Never combine steps.
- `git add` **only** the files the step lists. Never `git add .` / `-A`.
- Commit message = the step's template. Never `--no-verify`. Never force-push.
- Branch name = the step's branch. Base = `main`; rebase if behind.

**Full branch lifecycle — follow this exact sequence every step:**

```
1. git checkout -b {branch} origin/main   # base off latest main, never off a prior step branch
2. # … do the work, one commit …
3. make doctor                             # invariants must be green before push
4. git push gitea-local {branch}          # CI trigger: Gitea Actions runs on self-hosted runner
5. git push -u origin {branch}            # GitHub mirror (PR tracking)
6. gh pr create --base main --head {branch} --title "…" --body "…"
7. # WAIT for Gitea CI to go green (check http://localhost:3002)
8. gh pr merge {number} --merge --delete-branch   # merge on GitHub; deletes GitHub remote branch
9. git push gitea-local --delete {branch} # delete Gitea feature branch
10. git checkout main && git pull          # sync local main from GitHub
11. git push gitea-local main             # ⚠️ CRITICAL: keep Gitea main in sync with GitHub main
12. git branch -d {branch}               # delete local branch (remote already gone)
```

> **Why step 11 is mandatory:** Merging on GitHub updates `origin/main` but never touches Gitea.
> Without this push, Gitea `main` drifts behind GitHub on every step — breaking any dev who
> clones from Gitea and causing CI results to reflect stale code. Always push main to both remotes.
>
> **Why `--delete-branch` on every merge:** GitHub is also set to auto-delete merged branches
> (`delete_branch_on_merge = true`), so this is doubly enforced — no stale branches ever float
> in the Pull Requests tab. Never push intermediate/working branches that aren't the final PR branch.

---

## 📋 Step Catalog

### Phase 0 — Licensing & Validation

| Step | Title | Files touched | Docs triggered | Commit template | Status |
|---|---|---|---|---|:---:|
| S0.0 | Evaluate dark pool data vendors | (vendor calls — no code files) | MEMORY | `chore(research): evaluate dark pool TRF data vendors for redistribution rights` | 🟡 In-Progress |
| S0.1 | Start OPRA Vendor Agreement | `docs/PROBLEM_LOG.md` (track as PRB) | PROBLEM_LOG, MEMORY | `chore(compliance): kick off OPRA vendor agreement` | ✅ Done |
| S0.2 | Draft research-not-advice ToS | `legal/TOS.md` | DECISIONS (ADR-0002 link), MEMORY | `docs(legal): draft research-not-advice ToS` | ✅ Done |
| S0.3 | Repo + dev stack + CI runner | `docker-compose.yml`, `.gitea/workflows/ci.yml` | ARCHITECTURE, CHANGELOG | `chore(infra): self-hosted dev stack + CI runner` | ✅ Done |
| S0.4 | Newsletter validation funnel (dark pool + delayed options) | `services/newsletter/*` | CHANGELOG, MEMORY | `feat(growth): delayed-data flow-of-the-day newsletter` | ✅ Done |
| S0.5 | Market data abstraction + free stack | `services/ingestion/market_data/`, `config/data_vendors.yml`, `.env.example` | DECISIONS (ADR-0006), ARCHITECTURE, CHANGELOG, MEMORY | `feat(data): vendor-agnostic market data abstraction + free stack` | ✅ Done |

### Phase 1 — Ingestion & Classifier

| Step | Title | Files touched | Docs triggered | Commit template | Status |
|---|---|---|---|---|:---:|
| S1.1 | Event schema + stream topic | `db/clickhouse/init.sql`, `proto/flow.proto` | ARCHITECTURE, DECISIONS | `feat(data): flow event schema + stream topic` | ✅ Done |
| S1.2 | Ingestion skeleton (sample data) | `services/ingestion/*` | CHANGELOG | `feat(ingest): OPRA/TRF consumer skeleton on sample data` | ✅ Done |
| S1.3 | Rust classifier (scored + normalized) | `services/classifier/*` | ARCHITECTURE, CHANGELOG, MEMORY | `feat(classify): sweep/block/side, per-ticker normalized` | ✅ Done |
| S1.4 | ClickHouse persistence | `services/classifier/sink.rs` | CHANGELOG | `feat(data): persist classified flow to ClickHouse` | ✅ Done |

### Phase 2 — Enrichment & AI

| Step | Title | Files touched | Docs triggered | Commit template | Status |
|---|---|---|---|---|:---:|
| S2.1 | Enrichment joins (IV/earnings/Form4/0DTE) | `services/enrichment/*` | CHANGELOG | `feat(enrich): IV/earnings/Form4/0DTE context` | ✅ Done |
| S2.2 | AI narrative (stub/Ollama) descriptive-only | `services/enrichment/narrative.py` | DECISIONS (ADR-0002), CHANGELOG | `feat(ai): descriptive-only narrative service` | ✅ Done |
| S2.3 | Advice-filter + adversarial battery (CI) | `services/enrichment/advice_filter.py`, `tests/` | CHANGELOG, MEMORY | `feat(compliance): deterministic advice-filter + CI battery` | ✅ Done |

### Phase 3 — Delivery & Billing

| Step | Title | Files touched | Docs triggered | Commit template | Status |
|---|---|---|---|---|:---:|
| S3.1 | Alert engine + filters | `services/delivery/*` | ARCHITECTURE, CHANGELOG | `feat(alerts): filter-match + multi-channel fan-out` | ✅ Done |
| S3.2 | Stripe billing + status gating | `services/api/billing/*` | DECISIONS (ADR-0003), CHANGELOG | `feat(billing): Stripe tiers + subscriber-status gating` | ✅ Done |
| S3.3 | Auth (Authentik) + Discord OAuth | `services/api/auth/*` | ARCHITECTURE, CHANGELOG | `feat(auth): Authentik + Discord OAuth linking` | ✅ Done |

### Phase IL — Interim Launch (Layers 1+2 — no OPRA required)

> Dark pool prints via IBKR TWS ($0) + 15-min delayed OPRA options (Polygon free) = the combined signal product.
> **B-CMP-1 does NOT block this phase.** No real-time OPRA; no Vendor Agreement needed.
> P3 exit gate is met (Discord + Stripe + status-gating in staging ✅). Advancing to IL is valid.

| Step | Title | Files touched | Docs triggered | Commit template | Status |
|---|---|---|---|---|:---:|
| IL-1 | Implement IBKR dark pool adapter | `services/ingestion/market_data/adapters/ibkr.py` | CHANGELOG, MEMORY | `feat(data): implement IBKR TWS dark pool stream (real off-exchange prints at zero cost)` | 🔲 Pending |
| IL-2 | Dark pool × delayed options correlation signal | `services/newsletter/scorer.py`, `services/enrichment/correlation.py` (new) | ARCHITECTURE, CHANGELOG | `feat(signal): dark pool x delayed options combined signal (Layers 1+2)` | 🔲 Pending |
| IL-3 | Layers 1+2 end-to-end staging validation | `tests/test_il_combined_signal.py` | CHANGELOG, MEMORY | `test(staging): Layers 1+2 IBKR dark pool + delayed options end-to-end validation` | 🔲 Pending |

### Phase 4 — Launch (🔴 gated on active OPRA license)

| Step | Title | Files touched | Docs triggered | Commit template | Status |
|---|---|---|---|---|:---:|
| S4.1 | Confirm license ACTIVE; flip real-time | `config/data_mode.yml` | PROJECT, ROADMAP, MEMORY | `feat(launch): enable real-time data (license active)` | 🔲 Pending |
| S4.2 | First monthly fee reconciliation | `services/api/compliance/reconcile.py` | CHANGELOG, MEMORY | `feat(compliance): monthly OPRA fee reconciliation` | 🔲 Pending |

### Phase 5 — Scale

| Step | Title | Files touched | Docs triggered | Commit template | Status |
|---|---|---|---|---|:---:|
| S5.1 | Compose → K3s; classifier replicas | `infra/k3s/*` | ARCHITECTURE, CHANGELOG | `chore(scale): migrate to K3s, partitioned replicas` | 🔲 Pending |
| S5.2 | Open Whale-tier API | `services/api/v1/*` | ARCHITECTURE, CHANGELOG | `feat(api): public Whale-tier REST + WebSocket` | 🔲 Pending |

---

*PLAYBOOK v1.0. `/flow next` reads this.*
