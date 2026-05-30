# ⚙️ context/technical/ — Technical Specifications

> Implementation reference: dev stack, data schemas, and API contract. What you build against.

---

## Document Map

| # | Document | What it's for | Read when |
|---|---|---|---|
| 02 | [Dev Environment Setup](./02-DEV-ENVIRONMENT-SETUP.md) | One-box `docker compose up`; full service stack, ports, env vars | Setting up locally |
| 05 | [API Specification](./05-API-SPEC.md) | Whale-tier REST + WebSocket; real curl examples; rate limits; schemas | Building the public API |
| 06 | [Data Model](./06-DATA-MODEL.md) | Postgres + ClickHouse + Valkey schemas; object storage layout; data flow | Building storage or compliance |

---

## Suggested Reading Order

### Setting up
`02 Dev Setup` → `06 Data Model`

### Building the API
`06 Data Model` → `05 API Spec`

### Building storage or compliance tables
`06 Data Model` → `context/wiki/04-COMPLIANCE-PLAYBOOK.md`

---

## Self-hosted stack at a glance

| Layer | Tech | Port |
|---|---|---|
| Relational state | PostgreSQL 16 | 5432 |
| Flow event store | ClickHouse 24 | 8123 / 9000 |
| Cache / dedup | Valkey 8 | 6379 |
| Event stream | Redpanda | 9092 |
| Object storage | MinIO | 9001 (console) |
| Auth / SSO | Authentik | 9100 |
| Git + CI runner | Gitea Actions (self-hosted) | 3000 |
| Metrics | Prometheus + Grafana + Loki | 9090 / 3001 / 3100 |

One command: `cp .env.example .env && docker compose up -d`

---

## Compliance-critical tables (from `06-DATA-MODEL.md`)

Two Postgres tables are **append-only by law** — no UPDATE, DELETE, or TRUNCATE path may exist:

| Table | Purpose | Boundary |
|---|---|---|
| `status_attestations` | Subscriber pro/nonpro status attestation (25× fee gap) | B-CMP-2, B-CMP-3 |
| `audit_log` | Immutable access and status-change log | B-CMP-2 |

See `context/wiki/04-COMPLIANCE-PLAYBOOK.md` and `docs/BOUNDARIES.md` for enforcement detail.

---

## Known issues in these specs

| Issue | File | Detail |
|---|---|---|
| `BIGGENERATED` typo | `06-DATA-MODEL.md` line ~99 | Should be `BIGINT GENERATED ALWAYS AS IDENTITY` — fix before implementation |
| Port 9000 conflict | `02-DEV-ENVIRONMENT-SETUP.md` | ClickHouse and MinIO both default to 9000; map MinIO S3 API to 9002 externally |
| Auth naming | `02-DEV-ENVIRONMENT-SETUP.md` | Lists `Keycloak/Authentik`; `docs/ARCHITECTURE.md` standardized on Authentik only |

---

*context/technical/ — build-against specs. Update when schemas or stack change; reference `docs/ARCHITECTURE.md` for structural decisions.*
