---
description: Sync all child docs via the CONTROLLER and verify invariants
allowed-tools: Read, Edit, Write, Grep, Glob, Bash
---
Run a documentation sync pass (no phase change):
1. Read `docs/CONTROLLER.md` (Update-Trigger Matrix + Single-Source-of-Truth map).
2. Reconcile child docs so no fact is duplicated and every owner is current.
3. Run `/doctor` to verify INV-1..INV-12.
4. Append a CONTROLLER Sync Log row if an iteration/phase closed.
Report which files changed and the invariant result.
