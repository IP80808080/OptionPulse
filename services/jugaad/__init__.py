"""
services.jugaad — the jugaadu broker-token auto-manager.

Keeps the 7-broker Indian F&O data feed alive across market opens with the
*minimum* credentials stored, *data-only* logins, and a hard floor of manual
paste. Auto-refreshes only the safe brokers (Upstox extended token, Angel/Shoonya
headless TOTP); monitors + pings for the rest (Kite/Dhan/Fyers/Alice).

Talk to it via `op jugaad` (status / refresh / bootstrap / daemon).

Design + rationale: ADR-0028. Kite headless ToS risk: PRB-008.
Guardrails honored: B-SEC-1 (minimum creds, redaction, atomic writes),
B-CMP-2 (refresh history goes to an ops log, never audit_log).
"""

from __future__ import annotations

__all__ = ["__version__"]

__version__ = "0.1.0"
