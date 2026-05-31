---
name: migration-safety
description: Use when writing or reviewing any database migration or DDL for Postgres or ClickHouse. Encodes lock-safety, reversibility, and the append-only-table prohibition.
---
# migration-safety

Before any migration ships:
1. **Append-only tables** — never UPDATE/DELETE/TRUNCATE `status_attestations` or `audit_log` (B-CMP-2). Hard stop.
2. **Locks** — avoid ACCESS EXCLUSIVE on large tables; prefer concurrent/online variants. In Postgres, adding a column with a non-volatile DEFAULT is metadata-only (cheap); a volatile DEFAULT rewrites the table.
3. **Reversibility** — every prod migration needs a verified rollback path + kill-switch (B-OPS-1). DROP without a backup path is a red flag.
4. **ClickHouse** — mutations on flow.events are expensive at volume; prefer partition drops over row deletes; mind TTL changes.
5. Route any non-trivial migration through the **migration-reviewer** agent first.
