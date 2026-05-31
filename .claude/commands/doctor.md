---
description: Check documentation drift (sync invariants INV-1..INV-12)
allowed-tools: Bash, Read
---
Run the invariant checker and report clearly.
Run: `python3 .claude/hooks/docs-sync.py` (or `python .claude/hooks/docs-sync.py`).
If it reports failures, explain each broken invariant in plain language and propose the exact fix
(which file owns the fact, what to change). Do NOT auto-fix without stating the plan.
