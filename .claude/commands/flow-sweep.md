---
description: Full-system parallel health sweep — 6 simultaneous audit dimensions (security, compliance, docs, architecture, CI, code quality) → prioritized S1/S2/S3 action plan → auto-fixes safe items
argument-hint: "[optional: focus area — security | compliance | docs | arch | ci | quality | all (default: all)]"
allowed-tools: Read, Edit, Write, Grep, Glob, Bash, Agent, Workflow
---

You are running the **OptionPulse Full-System Health Sweep**. This is the master diagnostic: every dimension of the system, checked simultaneously by dedicated agents, synthesized into a single prioritized action plan.

Focus: **$ARGUMENTS** (if empty, default to `all`)

---

## THE SWEEP

Use the **Workflow tool** to orchestrate this sweep. The workflow script must:

1. **Fan out 6 parallel audit agents**, one per dimension.
2. **Collect all findings** with severity (S1=critical, S2=high, S3=medium/low).
3. **Deduplicate** findings that appear across multiple dimensions.
4. **Synthesize** into a single prioritized report.
5. **Auto-fix** safe items (doc drift, minor formatting, obvious invariant violations).
6. **Log** S1/S2 findings to `PROBLEM_LOG.md` if not already there.

---

### The 6 Audit Dimensions

Spawn these agents **in parallel**:

#### DIM-1: Security
Audit for:
- Hardcoded secrets, tokens, credentials anywhere in the repo (grep for `password`, `secret`, `token`, `api_key`, `sk-`, `ghp_`, etc.)
- SQL injection risks (raw string interpolation in queries)
- Command injection risks (user input passed to shell)
- XSS vectors (unescaped output in templates)
- Auth gaps (endpoints that should be gated but aren't)
- Missing input validation at system boundaries (user input, webhooks, external APIs)
- Any `os.system()`, `eval()`, or `exec()` with untrusted input
- Any credentials or secrets that should be in a secret manager but are in env files or source

For each finding: file, line, severity (S1/S2/S3), description, recommended fix.

#### DIM-2: Compliance
Check every compliance requirement from `docs/BOUNDARIES.md` and `context/wiki/04-COMPLIANCE-PLAYBOOK.md`:
- **B-AI-1 (advice-filter):** Is the deterministic filter wired up? Is it tested? Does it block all directive words (predict, advise, bullish, bearish, target, should, will, recommend)?
- **B-CMP-1 (SEBI advice line):** Does any output cross from descriptive data into investment advice under SEBI (Investment Advisers) Regulations 2013? Would any narrative output recommend, predict, or advise action?
- **B-CMP-2 (append-only):** Do `status_attestations` and `audit_log` have any UPDATE/DELETE/TRUNCATE anywhere in the codebase? (grep exhaustively)
- **B-CMP-3 (tier gating):** Is every user classified (FOUNDER/PAID/TRIAL)? Is data gated at the access layer — TRIAL gets EOD only, PAID gets 15-min delay, FOUNDER gets real-time?
- **B-SEC-1 (no standing credentials):** Are secrets only loaded from secret manager? Any hardcoded or echoed creds?
- PRB-002 (NSE ToS) and PRB-003 (Kite ToS): are they tracked as open problems and resolved before PAID launch?

For each finding: boundary ID, severity, description, exact file and line if code-level.

#### DIM-3: Documentation Drift
Run `python3 .claude/hooks/docs-sync.py` and capture full output. Then additionally check:
- Every invariant INV-1..INV-12: pass or fail?
- FLOW.md Current Phase vs PLAYBOOK.md Current Position: do they agree?
- CHANGELOG.md: does [Unreleased] exist and have content if work was done since last release?
- DECISIONS.md: are all ADRs referenced from MEMORY.md?
- PROBLEM_LOG.md: are all open problems reflected in FLOW.md blockers?
- docs/MEMORY.md: does the current-state snapshot match actual current state?
- Are there any TODO/FIXME comments in docs/ files that should be resolved?

For each finding: invariant ID or doc name, description, authoritative source, fix.

#### DIM-4: Architecture Conformance
Check that code conforms to `docs/BOUNDARIES.md` and `docs/DECISIONS.md`:
- Are all hard boundaries (🔴) respected in the current code?
- Do existing Accepted ADRs have their decisions reflected in the code? (e.g., if an ADR says "use X for Y", is X actually used?)
- Is the Four Brains model intact? (FLOW owns lifecycle, CONTROLLER owns consistency, etc.)
- Is the Data Vendor abstraction layer intact? (no direct calls to vendor SDK bypassing the adapter)
- Are migrations only additive? (no DROP COLUMN, DROP TABLE, ALTER that removes)
- Are any new architectural patterns emerging that should be captured as an ADR?

For each finding: boundary/ADR ref, severity, file/location, description.

#### DIM-5: CI Health
Check the CI system state:
- Run `curl -s http://localhost:3002` — is Gitea reachable?
- Check recent Gitea Actions runs: `curl -s "http://localhost:3002/api/v1/repos/search" 2>/dev/null`
- `git log --oneline -10` — are recent commits on both remotes? Run `git remote -v` and check if gitea-local is configured.
- Is the current branch ahead of main by more than expected?
- Are there any unmerged PRs that are blocking? (`gh pr list --state open`)
- Are there test files for every service that has been added?
- Any TODO-marked tests (skip, xfail, placeholder)?
- Is docker-compose.yml up to date with all services?

For each finding: severity, description, what's needed to fix it.

#### DIM-6: Code Quality
Check for tech debt and anti-patterns:
- TODO/FIXME/HACK/XXX comments in source code (not docs) — list all
- Dead code: functions defined but never called (look for obvious ones)
- Code that duplicates existing utilities
- Magic numbers or strings that should be constants
- Functions longer than ~50 lines that should be decomposed
- Inconsistent error handling (some paths return errors, some raise, some silently pass)
- Missing tests for critical paths (advice-filter, tier gating, SEBI compliance battery)
- Any `print()` / `console.log()` debugging left in production code
- Dependencies that are imported but unused

For each finding: file, line, severity (S3 unless critical), description.

---

## SYNTHESIS

After all 6 agents complete:

1. **Deduplicate** — if the same issue appears in multiple dimensions, merge into one finding with all relevant context.

2. **Prioritize** strictly by severity:
   - **S1 — Critical (fix before anything else):** Security vulnerabilities, compliance violations (B-AI-1, B-CMP-1, B-CMP-2, B-CMP-3), data integrity risks
   - **S2 — High (fix this sprint):** CI failures, architectural violations, moderate security, doc invariants that block advancing phases
   - **S3 — Medium/Low (backlog):** Code quality, minor doc drift, non-blocking tech debt

3. **Auto-fix safe items** (do not ask permission for these):
   - Doc drift that has a single authoritative source and a clear correct value
   - INV invariants where the fix is just updating a stale reference
   - Obvious MEMORY.md staleness
   
   For each auto-fix: state what you changed and why it was safe to change automatically.

4. **Log S1 and S2 findings** to `PROBLEM_LOG.md` if they're not already there. Use the standard format.

---

## FINAL REPORT

Print a structured report:

```
FULL-SYSTEM SWEEP COMPLETE
══════════════════════════════════════════════════════

DIMENSIONS CHECKED: Security · Compliance · Docs · Architecture · CI · Code Quality

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
S1 — CRITICAL (must fix before next step)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[List each S1 finding with: Dim | File:Line | Description | Fix]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
S2 — HIGH (fix this sprint)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[List each S2 finding]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
S3 — BACKLOG
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[Summarize S3 findings by dimension — no need to list each]

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
AUTO-FIXED
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[List what was auto-fixed]

SUMMARY: {X} S1 · {Y} S2 · {Z} S3 · {W} auto-fixed
LOGGED TO PROBLEM_LOG: {list IDs}
INVARIANTS: INV-1..INV-12 {✅ all green | ❌ {N} failing — see S1/S2 above}

Next recommended action: {highest-priority S1, or "system is healthy — run /flow next"}
```

If S1 findings exist, do NOT recommend continuing with `/flow next` — name them first.
If the system is clean, say so clearly and confidently.
