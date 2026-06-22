#!/usr/bin/env python3
"""Cross-service schema-contract gate (P5.H5 / BUG-41).

The `FlowEvent` contract is produced by the Rust classifier, transported as the
proto message in ``proto/flow.proto``, and persisted into the ClickHouse
``flow.events`` table. Three independently-edited definitions that MUST stay in
lock-step — but nothing checked them, so a field could be added to the Rust
struct (or proto) and silently never land in ClickHouse, or be renamed on one
side only. This gate fails the build on any such drift.

Authority model:
  * ``proto/flow.proto`` ``FlowEvent`` is the canonical wire contract.
  * The Rust ``FlowEvent`` struct MUST equal the proto field set, plus exactly
    the documented producer-only extras (``source`` — B-DATA-1 provenance tag,
    carried from ``RawEvent`` but not part of the persisted analytic contract).
  * The ClickHouse ``flow.events`` table MUST contain every proto field, under
    either its canonical name or a documented rename (``event_id``→``id``,
    ``timestamp_ms``→``ts``). Genuinely-unpersisted fields live in
    ``CLICKHOUSE_KNOWN_GAPS`` with a tracking reference — a NEW missing field
    that is not in that allow-list fails the build (no silent drift).

Stdlib only — parses the three sources with regex; no proto/Rust toolchain
needed in CI. Run from anywhere::

    python3 ci/schema_contract_ci.py
"""

from __future__ import annotations

import os
import re
import sys

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROTO_PATH = os.path.join(_REPO_ROOT, "proto", "flow.proto")
RUST_MODELS_PATH = os.path.join(_REPO_ROOT, "services", "classifier", "src", "models.rs")
CH_INIT_PATH = os.path.join(_REPO_ROOT, "db", "clickhouse", "init.sql")
CH_INDIA_MIGRATION = os.path.join(
    _REPO_ROOT, "db", "clickhouse", "migrations", "002_indian_fo_schema.sql"
)

# Producer-only extras the Rust struct may carry beyond the proto contract.
RUST_EXTRA_ALLOWED = {"source"}  # B-DATA-1 provenance tag (ADR-0023)

# Documented proto-field → ClickHouse-column renames.
CLICKHOUSE_RENAMES = {"event_id": "id", "timestamp_ms": "ts"}

# Proto fields deliberately not persisted to flow.events today. Tracked debt —
# P5.H6 (data-layer) decides whether to add them. Listed here so a *new* missing
# field still fails the gate; this set is the single audited exception list.
# See docs/PROBLEM_LOG.md PRB-018.
CLICKHOUSE_KNOWN_GAPS = {"symbol", "notional_inr", "tier_min"}


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def proto_flow_event_fields() -> list[str]:
    """Field names of the proto ``FlowEvent`` message, in declared order."""
    text = _read(PROTO_PATH)
    m = re.search(r"message\s+FlowEvent\s*\{(.*?)\}", text, re.DOTALL)
    if not m:
        raise SystemExit("contract: proto FlowEvent message not found")
    body = m.group(1)
    # `<type> <name> = <n>;`  — capture the field name (3rd-ish token before `=`).
    fields = re.findall(r"^\s*[\w.]+\s+(\w+)\s*=\s*\d+\s*;", body, re.MULTILINE)
    return fields


def rust_flow_event_fields() -> list[str]:
    """Field names of the Rust ``FlowEvent`` struct."""
    text = _read(RUST_MODELS_PATH)
    m = re.search(r"struct\s+FlowEvent\s*\{(.*?)\n\}", text, re.DOTALL)
    if not m:
        raise SystemExit("contract: Rust FlowEvent struct not found")
    body = m.group(1)
    return re.findall(r"^\s*pub\s+(\w+)\s*:", body, re.MULTILINE)


def clickhouse_event_columns() -> set[str]:
    """Columns of ``flow.events`` after init.sql + the Indian-F&O ALTER."""
    cols: set[str] = set()

    init = _read(CH_INIT_PATH)
    m = re.search(r"CREATE TABLE IF NOT EXISTS flow\.events\s*\((.*?)\)\s*ENGINE", init, re.DOTALL)
    if not m:
        raise SystemExit("contract: flow.events CREATE not found in init.sql")
    for line in m.group(1).splitlines():
        cm = re.match(r"\s*`?(\w+)`?\s+", line)
        if cm and not line.strip().startswith("--"):
            cols.add(cm.group(1))

    migration = _read(CH_INDIA_MIGRATION)
    for am in re.finditer(r"ADD COLUMN IF NOT EXISTS\s+(\w+)\b", migration):
        cols.add(am.group(1))

    return cols


def main() -> int:
    proto = proto_flow_event_fields()
    rust = rust_flow_event_fields()
    ch = clickhouse_event_columns()

    errors: list[str] = []
    proto_set, rust_set = set(proto), set(rust)

    # 1) Rust ↔ proto: the producer contract must match exactly (allowing extras).
    rust_extra = rust_set - proto_set - RUST_EXTRA_ALLOWED
    if rust_extra:
        errors.append(f"Rust FlowEvent has undeclared fields (not in proto): {sorted(rust_extra)}")
    rust_missing = proto_set - rust_set
    if rust_missing:
        errors.append(f"Rust FlowEvent is missing proto fields: {sorted(rust_missing)}")

    # 2) proto ↔ ClickHouse: every proto field persisted (canonical, renamed, or known gap).
    for field in proto:
        target = CLICKHOUSE_RENAMES.get(field, field)
        if target in ch:
            continue
        if field in CLICKHOUSE_KNOWN_GAPS:
            continue
        errors.append(
            f"proto field '{field}' has no ClickHouse column "
            f"(expected '{target}'); add it or list it in CLICKHOUSE_KNOWN_GAPS"
        )

    # 3) Guard the rename map itself — a stale rename target is silent drift too.
    for field, target in CLICKHOUSE_RENAMES.items():
        if target not in ch:
            errors.append(f"rename target '{target}' for proto '{field}' missing from flow.events")

    if errors:
        print("SCHEMA-CONTRACT GATE FAILED — FlowEvent drift across proto/Rust/ClickHouse:")
        for e in errors:
            print(f"  FAIL: {e}")
        return 1

    print(
        f"OK: FlowEvent contract aligned — proto={len(proto)} fields, "
        f"Rust={len(rust)} (+{sorted(rust_set - proto_set)} producer-only), "
        f"ClickHouse persists {len(proto) - len(CLICKHOUSE_KNOWN_GAPS)}/{len(proto)} "
        f"(tracked gaps: {sorted(CLICKHOUSE_KNOWN_GAPS)} — PRB-018)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
