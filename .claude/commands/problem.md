---
description: Log a new problem/bug/blocker in PROBLEM_LOG.md
argument-hint: <Sev S1-S4> <short description>
allowed-tools: Read, Edit, Grep
---
Log a new problem: **$ARGUMENTS**
1. Read `docs/PROBLEM_LOG.md`; assign the next `PRB-NNN` id.
2. Add a row to Active Problems with Severity, Status 🔴 Open, an owner, notes.
3. If an incident, add an `INC-NNN` row and link a runbook procedure.
4. If it blocks the current phase (S1/S2), note FLOW must refuse `advance` until resolved.
When resolved, move to Recently Closed and graduate the lesson into `docs/MEMORY.md`.
