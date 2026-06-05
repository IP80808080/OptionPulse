---
description: Complete plan overhaul — wipe the current PLAYBOOK direction, audit the new plan, rewrite everything, and reset the starting gun
argument-hint: "<plain-English description of the new plan OR path to a plan doc>"
allowed-tools: Read, Edit, Write, Grep, Glob, Bash, Agent
---

You are executing a **full plan overhaul** for OptionPulse. This command is for when the strategy has fundamentally changed — not a small correction, but a real pivot.

The new plan is: **$ARGUMENTS**

If `$ARGUMENTS` is empty, ask the user to describe the new plan in one paragraph before continuing.

---

## Phase 1 — FREEZE & SNAPSHOT

1. Run `git status`. If dirty (uncommitted changes), STOP immediately. Tell the user to commit or stash before a plan overhaul.
2. Read `docs/FLOW.md` — capture: current phase, current iteration, current version.
3. Read `docs/PLAYBOOK.md` — capture: Current Position (phase + step), all Pending/Blocked steps, all ✅ Done steps.
4. Read `docs/MEMORY.md` — capture: current-state snapshot row.
5. Read `docs/DECISIONS.md` — note the most recent ADR number.
6. Print a clear **BEFORE snapshot**:
   - Phase, step, version, iteration
   - Pending steps (count + titles)
   - Done steps (count)
   - Open problems (from `PROBLEM_LOG.md`)

---

## Phase 2 — BOUNDARY AUDIT ON THE NEW PLAN

Spawn a `boundary-guardian` agent with this prompt:

> "New plan to audit: [insert $ARGUMENTS here]. Check every line against docs/BOUNDARIES.md. Report every hard boundary (🔴) that the new plan would violate, with boundary ID and explanation. Report soft concerns (🟡) too. If the plan is clean, say so explicitly."

If the guardian reports ANY 🔴 violation, STOP. Print the violation. Do not proceed until the user resolves it.

---

## Phase 3 — DEFINE THE DELTA

Analyze what changes between the old plan and the new plan:

- **Carries forward**: Steps already ✅ Done that still apply. List them.
- **Invalidated**: Pending steps that no longer make sense. List them.
- **New work**: What the new plan requires that didn't exist before. List them.
- **Phase shift**: Does the new plan change which lifecycle phase we're in? If so, which phase and why?
- **Risk items**: Things that will break, dependencies that change, compliance implications.

Print this delta clearly before touching any file.

---

## Phase 4 — WRITE THE ADR

Write a new Architecture Decision Record to `docs/DECISIONS.md` using the standard ADR format:

```
## ADR-{next number}: Plan Overhaul — {short title}

**Status:** Accepted  
**Date:** {today}  
**Deciders:** {user}

### Context
{Why the old plan no longer worked — one paragraph}

### Decision
{What the new plan is — clear and concrete}

### Consequences
**Carries forward:** {list of Done steps still valid}  
**Invalidated:** {list of Pending steps being dropped}  
**New work added:** {list of new steps/goals}  
**Phase shift:** {if any}
```

Never edit the body of an existing Accepted ADR. Always append a new one.

---

## Phase 5 — REWRITE PLAYBOOK & FLOW

Rewrite `docs/PLAYBOOK.md`:
- Mark all invalidated Pending steps as `🚫 Superseded (ADR-{N})`.
- Keep all ✅ Done steps intact — they are immutable history.
- Add new steps for the new work. Each step must follow the existing step template (number, title, branch, files, docs, commit template, work description).
- Update Current Position to the first new Pending step.
- Bump Iteration if the plan change is major (ITER-001 → ITER-002).

Update `docs/FLOW.md`:
- Update Current Phase if it changed.
- Update the Phase→Document matrix if new phases were added.
- Update the lifecycle diagram if phases changed.

---

## Phase 6 — SYNC ALL DOCS

Run the full CONTROLLER sync:
1. Read `docs/CONTROLLER.md` — find every document the Update-Trigger Matrix says must be updated on a PLAYBOOK or FLOW change.
2. Update each named doc.
3. Update `docs/MEMORY.md` — replace the current-state snapshot row with the new plan state.
4. Run `python3 .claude/hooks/docs-sync.py` to check INV-1..INV-12.
5. Fix any invariant failures before continuing.

---

## Phase 7 — COMMIT & REPORT

Stage and commit only the docs files touched (never `git add .`):
```
git add docs/DECISIONS.md docs/PLAYBOOK.md docs/FLOW.md docs/MEMORY.md [any other synced docs]
git commit -m "chore(plan): overhaul — [short new plan title]

ADR-{N}: [decision title]
Superseded {X} pending steps, added {Y} new steps.
New position: [{phase}] Step {N} — {title}"
```

Never `--no-verify`. Never force-push.

Push to both remotes in order:
1. `git push gitea-local {current-branch}`
2. `git push origin {current-branch}`

---

## Final Report

Print a clean summary:

```
PLAN OVERHAUL COMPLETE
──────────────────────
ADR written:      ADR-{N} — {title}
Steps preserved:  {X} Done steps (history intact)
Steps superseded: {Y} Pending steps marked 🚫
New steps added:  {Z} steps for new work
New position:     [{phase}] Step {N} — {title}
Docs synced:      {list}
Invariants:       INV-1..INV-12 ✅
Next action:      /flow next
```

If any invariant failed and you could not fix it, list what broke and what the user must resolve manually.
