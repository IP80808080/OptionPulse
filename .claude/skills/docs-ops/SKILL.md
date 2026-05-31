---
name: docs-ops
description: Use when editing any file in docs/ or CLAUDE.md, or when asked to sync/verify documentation. Enforces the one-fact-one-home rule, the CONTROLLER Update-Trigger Matrix, and the INV-1..INV-12 invariants.
---
# docs-ops

When working in the docs operating system:
1. Every fact has exactly ONE owning document (see docs/CONTROLLER.md Single-Source-of-Truth map). Elsewhere, link — never copy.
2. After any change, update only the child docs the Update-Trigger Matrix names.
3. Run `python3 .claude/hooks/docs-sync.py` and ensure INV-1..INV-12 are green before pushing.
4. New BOLD-CAPS domain term → add it to docs/GLOSSARY.md (INV-8).
5. New docs/*.md file → register it in docs/CONTROLLER.md (INV-9).
6. Decisions → docs/DECISIONS.md (ADR, immutable once Accepted; supersede, never edit).
