---
description: Feature fabricator — plain-English description → ADR + PLAYBOOK steps + migration stubs + test skeletons + implementation scaffolds. Everything scaffolded, ready for /flow next.
argument-hint: "<plain-English description of the feature you want to build>"
allowed-tools: Read, Edit, Write, Grep, Glob, Bash, Agent, Workflow
---

You are the **OptionPulse Feature Fabricator**. You take a plain-English feature description and produce everything needed to build it: the decision record, the plan steps, the scaffolding, the compliance check. By the time you're done, the developer should be able to run `/flow next` and immediately start building real code — not doing setup.

Feature to forge: **$ARGUMENTS**

If `$ARGUMENTS` is empty, ask the user to describe the feature in one or two sentences before continuing.

---

## PHASE 1 — RESEARCH (Parallel)

Use the **Workflow tool** to run a multi-agent research phase. Fan out these agents simultaneously:

### Agent R1: Requirements Analyst
Read `docs/FLOW.md`, `docs/PLAYBOOK.md`, and `docs/BOUNDARIES.md`. Given the feature description, determine:
- What is the minimal complete definition of this feature? (What must it do, what is explicitly out of scope?)
- Which phase does this feature belong to? (Is it something that should be built now in current phase, or is it future-phase work?)
- What are the acceptance criteria? (3–5 specific, testable conditions)
- What are the edge cases? (3–5 scenarios that could break it)
- What user-facing value does this deliver? (one sentence)

### Agent R2: Codebase Analyst
Search the existing codebase for:
- Any existing code that partially implements this feature (so we don't duplicate)
- The code patterns this feature should follow (e.g., how other services are structured, how other DB access is done)
- The exact files this feature will touch (services, models, routes, migrations, tests, config)
- Any adjacent code that could break when this feature is added
- Existing tests that cover related functionality (so new tests can follow the same pattern)

Return: list of relevant existing files with one-line descriptions of what's relevant about each.

### Agent R3: Compliance & Boundary Analyst
Given the feature description, check against `docs/BOUNDARIES.md` and `context/wiki/04-COMPLIANCE-PLAYBOOK.md`:
- Does this feature touch the AI narrative/advice pipeline? (→ B-AI-1, advice-filter must be applied)
- Does this feature produce any AI output that could cross into investment advice? (→ B-CMP-1, SEBI IA/RA Regs 2013/2014 — must be descriptive data only)
- Does this feature write to any compliance table? (→ B-CMP-2, must be append-only)
- Does this feature gate data by subscriber status? (→ B-CMP-3, must classify nonpro/pro)
- Does this feature handle secrets? (→ B-SEC-1, must use secret manager)
- Does this feature require a new database migration? (→ migration-reviewer must be spawned before schema changes land)

Return: list of compliance implications with specific boundary IDs and what code must do to satisfy them.

### Agent R4: Architecture Analyst
Read `docs/DECISIONS.md` (last 10 ADRs) and `docs/CONTROLLER.md`. Determine:
- Does any existing ADR already govern how this feature should be built? (cite ADR number and decision)
- Does this feature require a new architectural decision? (If yes, what's the decision and what are the options?)
- Which docs will this feature trigger updates to? (use the CONTROLLER Update-Trigger Matrix)
- How does this feature fit into the Four Brains model? (FLOW/CONTROLLER/BOUNDARIES/PLAYBOOK)
- What is the estimated complexity? (Small: 1 PLAYBOOK step, Medium: 2–4 steps, Large: 5+ steps)

Return: ADR refs, new-ADR flag, triggered docs, complexity estimate.

---

## PHASE 2 — BOUNDARY GATE

After research completes:

1. If Agent R3 found any 🔴 hard boundary violation in the feature AS DESCRIBED, STOP. Print the violation with the boundary ID. Ask the user to revise the feature description to comply.
2. If Agent R3 found 🟡 soft concerns, list them and explain how the implementation will address each.
3. If the feature is clean, proceed.

---

## PHASE 3 — DESIGN SYNTHESIS

Synthesize the research into a coherent design. State clearly:

**Feature Definition (canonical):**
```
Name: {feature name}
Description: {1-2 sentences}
Acceptance criteria:
  1. {criterion}
  2. {criterion}
  3. {criterion}
Compliance constraints: {list B-* IDs and what they require}
Architectural guidance: {ADR refs or "new ADR required"}
Complexity: {Small/Medium/Large} → {N} PLAYBOOK steps
```

Show this to yourself (it drives everything below).

---

## PHASE 4 — FABRICATE (Parallel where possible)

Now build all the artifacts. Run in two batches:

### Batch 4A (Write Docs — Parallel)

**4A-1: Write the ADR** (if Agent R4 said a new architectural decision is needed)
Add to `docs/DECISIONS.md`:
```
## ADR-{next-number}: {decision title}

**Status:** Accepted  
**Date:** {today}  
**Deciders:** {user}

### Context
{Why this decision is needed — what alternatives exist}

### Decision
{What we decided and why}

### Consequences
{What this means for the codebase going forward}
```
If an existing ADR already governs this feature, skip — just reference it.

**4A-2: Add PLAYBOOK steps**
Add the new steps to `docs/PLAYBOOK.md` after the current last Pending step. Each step must follow the exact format already used in the PLAYBOOK:
```
### Step {N} — {title}
**Status:** 🔲 Pending  
**Branch:** `feat/{short-slug}`  
**Files touched:** {list of files}  
**Docs triggered:** {list from CONTROLLER matrix}  
**Commit template:** `feat({scope}): {description}`

**Work:**
{2–4 sentences describing exactly what to implement}

**Acceptance criteria:**
1. {criterion from research}
2. {criterion}
3. {criterion}
```
Break large features into multiple steps (one commit per step, never combine).

### Batch 4B (Write Code Scaffolds — Parallel)

**4B-1: Migration stub** (if the feature requires schema changes)
Create the migration file following the project's migration naming convention. The stub must contain:
- A clear comment describing what this migration does
- The UP direction with placeholder `-- TODO: implement`
- The DOWN direction (rollback) with placeholder `-- TODO: implement`  
- A comment with the compliance note if the table is append-only

Before creating: spawn a `migration-reviewer` agent with the migration plan to verify it's lock-safe and reversible.

**4B-2: Test skeleton**
For each acceptance criterion, create a test file stub in the appropriate test directory. Each test must:
- Have a descriptive name matching the acceptance criterion
- Import the module under test (using existing import patterns from R2's findings)
- Have a `# TODO: implement` body
- Be skipped/marked pending so CI doesn't fail on empty tests

**4B-3: Implementation scaffold**
For each new file the feature requires:
- Create the file with the correct module structure (matching existing patterns from R2)
- Add function/class stubs with descriptive names
- Add `# TODO: implement` in each function body
- Wire compliance constraints into the scaffold (e.g., if advice-filter required, add the filter call stub)

---

## PHASE 5 — SYNC DOCS

1. Read `docs/CONTROLLER.md` — find all docs the Update-Trigger Matrix says must be updated when PLAYBOOK or DECISIONS changes.
2. Update each named doc (CHANGELOG, MEMORY, FLOW if phase info changed).
3. Run `python3 .claude/hooks/docs-sync.py` — fix any invariant failures.

---

## PHASE 6 — REPORT

Print the full fabrication report:

```
FEATURE FORGED
══════════════════════════════════════════════════════
Feature:        {name}
Complexity:     {Small/Medium/Large} — {N} PLAYBOOK steps added
ADR:            {ADR-N: title | "existing ADR-N applies"}
Compliance:     {list of B-* requirements wired into scaffolds}

ARTIFACTS CREATED
──────────────────
Docs:
  docs/DECISIONS.md     → ADR-{N} added
  docs/PLAYBOOK.md      → Steps {N}–{M} added (Steps {N}–{M})
  docs/CHANGELOG.md     → [Unreleased] entry added
  docs/MEMORY.md        → current-state snapshot updated

Code scaffolds:
  {path/to/migration}   → migration stub (UP + DOWN)
  {path/to/test_*.py}   → {N} test skeletons ({N} criteria)
  {path/to/module.py}   → implementation scaffold

COMPLIANCE WIRED
──────────────────
{For each B-* constraint: what was added to the scaffold to address it}

WARNINGS
──────────────────
{Any 🟡 soft concerns from compliance check and how to address}
{Any "run migration-reviewer before this lands" reminders}

NEXT STEPS
──────────────────
Run: /flow next
This will execute: Step {N} — {title} on branch feat/{slug}
After that:       Step {N+1} — {title}
...and so on for all {M} steps.

Invariants: INV-1..INV-12 ✅
```

The developer can now `/flow next` and the first real implementation step is fully set up and waiting.

---

## Never do during forge

- Never write production-ready code in the scaffolds — only stubs with `TODO: implement`. The `/flow next` cycle is where real code gets written.
- Never skip the compliance gate (Phase 2). A non-compliant feature cannot be scaffolded.
- Never create a migration without first running `migration-reviewer`.
- Never add steps that combine more than one logical change into one commit.
- Never name test functions vaguely — each test name should describe exactly what it verifies.
