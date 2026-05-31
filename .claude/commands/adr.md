---
description: Record a new Architecture Decision Record in DECISIONS.md
argument-hint: <short decision title>
allowed-tools: Read, Edit, Grep
---
Create a new ADR for: **$ARGUMENTS**
1. Read `docs/DECISIONS.md`; find the next ADR id (zero-padded).
2. Append an ADR: Context → Decision → Consequences (✅/⚠️) → Alternatives → Status.
3. Add a row to the ADR Index; Status "Accepted" only if final, else "Proposed".
4. If it changes system structure, reflect in `docs/ARCHITECTURE.md` and link the ADR (INV-3).
5. Add the takeaway to `docs/MEMORY.md` if durable.
Never edit an Accepted ADR — supersede it with a new one.
