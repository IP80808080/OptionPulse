# 🛠 RUNBOOK — Operations

> Owns ops procedures. (Mirrors the standalone 07-RUNBOOK; this is the governed copy.)

| Situation | First move |
|---|---|
| Service down | `docker compose up -d --no-deps <svc>`; check logs |
| Bad deploy | Rollback to pinned previous image tag |
| Feed gap | Mark window Degraded → backfill from MinIO archive (idempotent replay) |
| Alerts slow | Add classifier replica; AI narrative is non-blocking (B-AI-2) |
| Advice text shipped | Flip AI to data-only NOW; add case to battery (compliance incident) |
| Fee mismatch | Don't touch append-only tables; investigate via audit_log; disclose proactively |

Full detail and procedures: [context/wiki/07-RUNBOOK.md](../context/wiki/07-RUNBOOK.md).
