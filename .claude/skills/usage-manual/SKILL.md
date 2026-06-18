---
name: usage-manual
description: Generate (or refresh) a professional end-user "how to use it" manual at docs/USER_MANUAL.md for ANY project. Use at project/phase completion, or when the CLI/web/shortcuts change. Portable — drop this folder into any repo's .claude/skills/.
---
# usage-manual

Produce a **professional end-user Usage Manual** — *how to actually use the finished product*, not how to
install it (that's the README/TUTORIAL). Like Photoshop's tutorials after install. Project-agnostic: it
discovers a repo's real entrypoints and writes/refreshes `docs/USER_MANUAL.md`.

## When to use
- A project or phase is "done" (Definition of Done — see ADR-0033 in repos that adopt it).
- The CLI, web UI, or shortcuts changed and the manual is stale.

## Procedure
1. **Discover the surfaces** (read-only; don't guess — inspect the repo):
   - **CLI / shortcuts:** root scripts (`op`, `cli`, `bin/*`), `Makefile`, `justfile`, `package.json`
     `scripts`, `pyproject`/`console_scripts`. Capture each command + one-line purpose (run `--help`/`help`
     only if safe and read-only).
   - **Web/app:** routes under `web/app`, `src/pages`, `app/`, etc. — list user-facing pages + what each does.
   - **Background/ops shortcuts:** daemons, schedulers, token managers (e.g. a `jugaad`-style helper).
   - **Access tiers / roles:** how the product gates what a user can see/do.
   - Reuse existing docs (README, TUTORIAL, ONBOARDING, ARCHITECTURE) for facts — don't restate setup.
2. **Detect compliance/style gates** the repo enforces on prose (e.g. a descriptive-only / advice filter,
   a copy check) and **write the manual to pass them**. Use synthetic placeholders for any secret/credential.
3. **Write `docs/USER_MANUAL.md`** with: a one-screen **mental model**; a **per-surface section** (web,
   CLI, background tools) — each page/command = what it shows/does + **how to read/use it**; **task
   recipes** (numbered "to do X: …" for the top real user jobs); a **per-tier/role "what you can do"**
   table; **troubleshooting** (symptom → fix); and cross-links to the setup/ops docs. Mark not-yet-built
   surfaces honestly (e.g. "(coming in <step>)").
4. **Register + sync.** If the repo has a doc registry / index (e.g. a CONTROLLER matrix, INV checks),
   register `USER_MANUAL.md` there; run the repo's doc-sync/lint and leave it green. Add a CHANGELOG entry.
5. **Verify reusability/quality:** a fresh reader can follow each section to use the product end-to-end;
   every command/page listed actually exists; prose passes the repo's copy gate.

## Output
- `docs/USER_MANUAL.md` (created or refreshed), registered + doc-sync green, with a CHANGELOG note.

## Never
- Never restate installation/setup (link to it). Never invent commands/pages — only document what exists.
- Never include real secrets/tokens — synthetic placeholders only. Never add directive/advisory prose where
  the repo forbids it.
