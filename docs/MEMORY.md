# 🧠 MEMORY — Current State + Durable Learnings

> Owns the current-state snapshot and key learnings. Refreshed on every phase action.

**Iteration:** `ITER-001`

## Current State Snapshot
| Field | Value |
|---|---|
| Phase | P0 — Licensing & Validation |
| Current Step | S0.0 — Evaluate Dark Pool Data Vendors 🟡 In-Progress |
| Version | 0.1.0 |
| Open S1/S2 | PRB-001 (S1 — OPRA Vendor Agreement not active; blocks P4 Launch) |

## Key Learnings
- **L1:** OPRA data is not the $550/mo retail tier — redistribution needs a Vendor Agreement ($1,500/mo flat + per-user). Retail tiers forbid resale.
- **L2:** Pro vs nonpro per-user fee is a 25× gap — status gating is existential, not cosmetic.
- **L3:** AI advice-line risk lives in the narrative feature itself; enforce descriptive-only at the output layer, not via disclaimer.
- **L4:** "Free for dev" = self-hosted in Docker, zero metered caps — not hosted free tiers.
- **L5:** Dark pool/TRF print redistribution has no confirmed OPRA-equivalent per-user licensing regime — significantly lower friction than real-time options data. This is inferred from absence of primary-source evidence; verify in vendor agreements + legal counsel before launch. (Research: 2026-05-30, 108 agents, 7/25 claims confirmed)
- **L6:** Per-print dark pool data (price, size, time, ticker) requires a commercial vendor — Polygon.io, Intrinio, Databento. FINRA's free Rule 4552 data is aggregate weekly volume per ATS only; it cannot power individual trade alerts.
- **L7:** Three-layer product stack enables a paid launch before the OPRA Vendor Agreement is active: Layer 1 = dark pool prints (commercial vendor), Layer 2 = 15-min delayed OPRA options (no per-user display fee), Layer 3 = real-time OPRA (post-vendor-agreement). Layers 1+2 are the interim launch path.
- **L8:** Core differentiated signal: large off-exchange (dark pool) prints + unusual options activity in the same ticker within the same session = institutional positioning before lit-market price movement. Neither signal alone is as actionable as the two combined.
