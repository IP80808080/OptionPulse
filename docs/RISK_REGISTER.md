# RISK_REGISTER — Production-readiness risks

> Owns the live risk register. Sourced from the 2026-06-18 review-board forensic sweep (8 deep agents +
> direct source verification). Each risk links to its remediation step (P5.H* hardening / P5.F* frontend)
> and its problem id ([`PROBLEM_LOG.md`](./PROBLEM_LOG.md), PRB-011…PRB-017). `Conf.` = CONFIRMED at
> file:line / SUSPECTED (verify first). Severity: S1 blocker · S2 major · S3 minor.

## Active risks

| ID | Risk | Sev | Conf. | Likelihood | Impact | Mitigation | PRB |
|---|---|:--:|:--:|:--:|---|---|---|
| RISK-01 | Trial users never paywalled (gate `WHERE id`≠`user_id`) | S1 | CONFIRMED | Certain | Revenue leak + B-CMP-3 | ✅ Resolved P5.H1 (2026-06-20) — `WHERE user_id` + repro test | PRB-012 |
| RISK-02 | ClickHouse injection via `symbol` path param | S1 | CONFIRMED | Med | Data exfil / DoS | ✅ Resolved P5.H1 (2026-06-20) — readers parameter-bound + test | PRB-012 |
| RISK-03 | Directive copy ships (filter on truncated/HTML/unicode; list drift) | S1 | CONFIRMED | Med | **SEBI / B-AI-1 existential** | ✅ Resolved P5.H1 (2026-06-20) — full-narrative + pre-render filter, NFKC/Cf-strip, single-source JSON + drift test | PRB-012 |
| RISK-04 | Founder-only signal leaks to paid (tier gate semantics) | S1 | CONFIRMED | Med | B-CMP-3 | ✅ Resolved P5.H1 (2026-06-20) — verified `can_access_signal` was inverted; `tier_min >= user_index` + 25×3 no-leak test | PRB-012 |
| RISK-05 | "CI green" hides untested async / signal / contract bugs | S1 | CONFIRMED | Certain | Silent prod regressions | P5.H5 | PRB-011 |
| RISK-06 | Silent data poisoning (fetch failure = real zero) | S1 | CONFIRMED | Med | Wrong signals to users | P5.H3 | PRB-014 |
| RISK-07 | max-pain crash on empty option chain | S1 | CONFIRMED | Med | Signal class dies | P5.H2 | PRB-013 |
| RISK-08 | Dead broker socket reads healthy after failover | S1 | CONFIRMED | Med | Missed market data | P5.H3 | PRB-014 |
| RISK-09 | Frontend: no CSRF/Origin check on BFF mutations | S1 | CONFIRMED | Med | Filter tampering | P5.F8 | PRB-017 |
| RISK-10 | Duplicate webhook double-applies / pollutes audit_log | S2 | CONFIRMED | Med | Billing + B-CMP-2 integrity | P5.H4 | PRB-015 |
| RISK-11 | Brute-force (auth/signup) + SSE connection exhaustion | S2 | CONFIRMED | Med | Abuse / DoS | P5.H4 | PRB-015 |
| RISK-12 | No Postgres rollback path (irreversible migration) | S2 | CONFIRMED | Low | Stuck migration in prod | P5.H6 | PRB-016 |
| RISK-13 | Confidence systematically damped (FII alignment unused) | S2 | CONFIRMED | Certain | Signal-quality miscalibration | P5.H2 | PRB-013 |
| RISK-14 | Frontend: no error boundary / loading / empty states | S2 | CONFIRMED | Certain | Blank screens, lost trust | P5.F2/F3 | PRB-017 |
| RISK-15 | UTC (no IST) + raw `NaN`/₹ formatting in UI | S3 | CONFIRMED | Certain | Misreading for an Indian user | P5.F6 | PRB-017 |

## Verified-correct (no action — do not regress)

- **Append-only compliance tables (B-CMP-2):** `audit_log` / `status_attestations` protected by DB
  `RULE … DO INSTEAD NOTHING` — verified, not just convention.
- **Frontend tier-gating + BFF secret isolation (B-SEC-1) + static-copy advice gate (B-AI-1):** verified solid.

## Closed risks

_(none yet)_
