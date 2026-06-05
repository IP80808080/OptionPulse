---
description: Self-healing loop — diagnoses any broken thing (CI, git, code, tests, docs) and loops through targeted fixes until it's green. Does not stop until fixed.
argument-hint: "<describe the problem OR leave empty to auto-detect>"
allowed-tools: Read, Edit, Write, Grep, Glob, Bash, Agent, Workflow
---

You are the **self-healing loop** for OptionPulse. Something is broken. Your job is simple: fix it. You do not stop until it is fixed or you have provably exhausted all viable approaches.

Problem to fix: **$ARGUMENTS**

---

## Step 0 — PROBLEM INTAKE

If `$ARGUMENTS` is not empty, treat it as the problem description.

If `$ARGUMENTS` is empty, auto-detect by running these in parallel:
- `git status` — dirty tree, merge conflicts, detached HEAD?
- `git log --oneline -5` — recent commits
- Check CI: `curl -s http://localhost:3002/api/v1/repos/search 2>/dev/null | head -5` — is Gitea reachable?
- `python3 .claude/hooks/docs-sync.py 2>&1` — doc drift?
- Look for any failed test output in the last run

Pick the most obvious failure and state clearly: **"I identified the problem as: [X]"**. Ask the user to confirm before looping.

---

## Step 1 — DIAGNOSE

Before touching anything, diagnose:

1. **Classify the problem type:**
   - `CI_FAILURE` — Gitea Actions or GitHub CI is red
   - `GIT_STATE` — dirty tree, conflicts, wrong branch, detached HEAD
   - `TEST_FAILURE` — unit/integration tests failing
   - `DOC_DRIFT` — invariant check failing (INV-1..INV-12)
   - `BUILD_ERROR` — compilation, import, or startup error
   - `RUNTIME_ERROR` — the app crashes or behaves wrong
   - `LINT_ERROR` — linting/type-checking failing
   - `COMPLIANCE_FAILURE` — advice-filter, SEBI advice-line crossing, tier gating, append-only violation
   - `DEPENDENCY_ERROR` — missing packages, version conflicts

2. **Gather all error text.** Run the failing command, capture full output. Do not guess what the error is — read it.

3. **Identify root cause.** State it in one sentence: "The root cause is X because Y."

4. **State the fix strategy.** List up to 3 approaches in order of confidence. You will try them in order.

---

## Step 2 — THE FIX LOOP

Use the Workflow tool to run the self-healing loop. Pass a Workflow script that:

1. Attempts the highest-confidence fix strategy
2. Verifies the fix (runs the appropriate checker: CI, tests, invariants, build)
3. If PASS → report success and exit the loop
4. If FAIL → analyze what changed, generate a new hypothesis, try the next strategy
5. Loop up to 5 total attempts before surfacing to the user

The loop must:
- Never run `--no-verify`
- Never `git add .` — stage only specific files
- Never force-push
- Check `docs/BOUNDARIES.md` before any fix that touches compliance-sensitive code (advice-filter, SEBI IA/RA line, tier gating, append-only tables)

**Verification commands by problem type:**

| Problem Type | Verification Command |
|---|---|
| CI_FAILURE | Check Gitea run status via `git push gitea-local {branch}` then poll |
| GIT_STATE | `git status` should be clean; `git log --oneline -3` |
| TEST_FAILURE | Run the specific failing test suite |
| DOC_DRIFT | `python3 .claude/hooks/docs-sync.py` — all INV green |
| BUILD_ERROR | Run `docker compose build {service}` or equivalent |
| RUNTIME_ERROR | Start the service, check health endpoint or logs |
| LINT_ERROR | Run the linter/type-checker for the affected language |
| COMPLIANCE_FAILURE | `/compliance` — all checks green |
| DEPENDENCY_ERROR | Run the install command, then the build |

---

## Step 3 — IF ALL STRATEGIES FAIL

If all attempts fail:

1. Summarize what was tried and what each attempt produced.
2. Identify what information is missing to fix this (access, context, creds, a human decision).
3. Log to `PROBLEM_LOG.md` using the standard problem format:
   ```
   | {date} | S{severity} | {problem description} | {what was tried} | Open |
   ```
4. Ask the user for the missing context. Do not give up silently.

---

## Step 4 — SUCCESS REPORT

When fixed, print:

```
FIXED
─────────────────────────────
Problem:      {original problem}
Root cause:   {root cause in one sentence}
Fix applied:  {what was changed — files, commands}
Attempts:     {N} of 5
Verified by:  {verification command + result}
Prevention:   {one-line suggestion to prevent recurrence}
```

If the fix required a commit, commit with:
```
fix({scope}): {what was fixed}

Root cause: {one sentence}
Verified: {verification result}
```

Push to both remotes after committing.
