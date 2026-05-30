# CLAUDE.md — OptionPulse Agent Operating Manual

> The operating manual for any AI agent (or developer) working in this repo. Read this first.

OptionPulse is a **licensed options-flow & dark-pool intelligence product**. It ingests US options
data (OPRA, via a licensed vendor) and dark-pool prints, classifies order flow, enriches it with
context and a **descriptive-only** AI narrative, and delivers alerts to Discord/Telegram/web/API/SMS.
We **do not trade**. Revenue is subscription.

## The Four Brains (don't conflate them)

| Brain | File | Axis |
|---|---|---|
| **FLOW** | `docs/FLOW.md` | *when / sequence* — the one file you talk to |
| **CONTROLLER** | `docs/CONTROLLER.md` | *consistency* — keeps all docs in sync |
| **BOUNDARIES** | `docs/BOUNDARIES.md` | *limits* — the enforceable constitution |
| **PLAYBOOK** | `docs/PLAYBOOK.md` | *concrete steps* — drives `/flow next` |

You talk to **FLOW**. FLOW checks **BOUNDARIES**, does the work, triggers **CONTROLLER** to sync docs.

## Hard guardrails (never break)

1. **Descriptive, never directive (B-AI-1).** AI narratives describe what happened — never predict, never advise. No "bullish/bearish/smart money/target/should." A deterministic filter enforces this.
2. **No real-time OPRA data to paying users before the Vendor Agreement is ACTIVE (B-CMP-1).** This is legal, not optional.
3. **Append-only compliance tables (B-CMP-2).** Never UPDATE/DELETE/TRUNCATE `status_attestations` or `audit_log`. Correct forward.
4. **Subscriber-status gating (B-CMP-3).** Classify every user (nonpro/pro); gate data at the access layer.
5. **No standing credentials (B-SEC-1).** Secrets come from a secret manager, never hardcoded or echoed.
6. **ADRs are immutable.** Supersede an Accepted ADR; never edit its body.
7. **No `--no-verify`, no force-push, no `git add .`** — stage specific files only.

## Conventions

- **Contracts/schema first.** Change the schema or proto, regenerate; never hand-edit generated code.
- **One commit per PLAYBOOK step.** Use the step's commit template. Co-author trailer allowed.
- **Docs are operational.** A change that alters scope/decision/feature/release MUST sync the docs the CONTROLLER matrix names. Run `/doctor` (INV-1..INV-12) before pushing — `push-preflight` will block you otherwise.
- **When unsure about a boundary,** invoke `boundary-guardian`. **Before a migration,** invoke `migration-reviewer`. **Before launch / monthly,** run `/compliance`.

## Daily commands

`FLOW: status` · `FLOW: next` · `/doctor` · `/sync` · `/adr <title>` · `/problem <Sev> <desc>` · `/compliance`
