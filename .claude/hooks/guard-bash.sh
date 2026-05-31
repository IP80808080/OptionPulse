#!/usr/bin/env bash
# Blocks destructive / boundary-violating shell commands (exit 2 = deny).
# Boundaries: see docs/BOUNDARIES.md
input=$(cat)
cmd=$(printf '%s' "$input" | (jq -r '.tool_input.command // empty' 2>/dev/null || cat))
deny() { echo "⛔ BOUNDARY BLOCK: $1 (see docs/BOUNDARIES.md)" >&2; exit 2; }
case "$cmd" in
  *"rm -rf /"*|*"rm -rf ~"*)            deny "destructive recursive delete" ;;
  *"DROP DATABASE"*|*"DROP SCHEMA"*)    deny "raw destructive DDL — route via migration-reviewer + verified rollback (B-OPS-1)" ;;
  *"git push --force"*|*"push -f"*)     deny "force-push to shared history" ;;
  *"--no-verify"*)                       deny "bypassing commit hooks weakens gates (B-OPS-2)" ;;
  *"disableAllHooks"*)                   deny "disabling enforcement hooks" ;;
  # Compliance tables are append-only (B-CMP-2)
  *"UPDATE status_attestations"*|*"DELETE FROM status_attestations"*|*"TRUNCATE status_attestations"*)
    deny "status_attestations is append-only (B-CMP-2) — correct forward with a new row, never mutate" ;;
  *"UPDATE audit_log"*|*"DELETE FROM audit_log"*|*"TRUNCATE audit_log"*)
    deny "audit_log is append-only (B-CMP-2) — no UPDATE/DELETE/TRUNCATE" ;;
  # The descriptive-only AI advice filter must never be disabled (B-AI-1)
  *"ADVICE_FILTER=off"*|*"ADVICE_FILTER=0"*|*"DISABLE_ADVICE_FILTER"*|*"AI_MODE=directive"*)
    deny "disabling the advice filter violates B-AI-1 — AI narratives are descriptive, never directive" ;;
  # Secrets must never be echoed in shell (B-SEC-1)
  *"echo \$DATABENTO_API_KEY"*|*"echo \$ANTHROPIC_API_KEY"*)
    deny "printing a secret to stdout (B-SEC-1) — use a secret manager, never echo keys" ;;
esac
exit 0
