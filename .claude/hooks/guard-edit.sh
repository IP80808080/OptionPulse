#!/usr/bin/env bash
# PreToolUse(Edit|Write): ADR immutability, generated code, credential guard. Exit 2 = block.
root="${CLAUDE_PROJECT_DIR:-.}"
input=$(cat)
deny() { printf '⛔ BOUNDARY BLOCK: %s\n' "$1" >&2; exit 2; }

path=$(printf '%s' "$input" | jq -r '.tool_input.file_path // empty' 2>/dev/null)
new_content=$(printf '%s' "$input" | jq -r '.tool_input.new_string // .tool_input.content // empty' 2>/dev/null)
[ -z "$path" ] && exit 0

# Rule 1: ADR immutability — supersede, never edit an Accepted ADR
rel="${path#"$root"/}"
if [[ "$rel" == "docs/DECISIONS.md" ]] || [[ "$path" == */docs/DECISIONS.md ]]; then
  old_string=$(printf '%s' "$input" | jq -r '.tool_input.old_string // empty' 2>/dev/null)
  if printf '%s' "$old_string" | grep -q '✅ Accepted'; then
    printf '%s' "$new_content" | grep -qi 'supersed' || \
      deny "ADR immutability: editing an Accepted ADR without a Supersedes marker. Write a new superseding ADR instead."
  fi
fi

# Rule 2: Generated code protection (contracts-first)
case "$path" in
  *.pb.go|*_pb2.py|*.pb.ts|*.pb.d.ts|*.gen.go|*.gen.ts|*/gen/*|*/generated/*)
    deny "Generated code is read-only. Change the source schema/proto and regenerate." ;;
esac
printf '%s' "$new_content" | grep -qE '^// Code generated .* DO NOT EDIT\.' && \
  deny "Header says DO NOT EDIT — generated code is read-only."

# Rule 3: Credential patterns (B-SEC-1) incl. vendor data keys
cred_hit=$(printf '%s' "$new_content" | grep -Em1 \
  '-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----|AKIA[0-9A-Z]{16}|[Pp]assword[[:space:]]*=[[:space:]]*["'"'"'][^"'"'"']{8,}|postgres://[^:]+:[^@]{6,}@|db-[a-zA-Z0-9]{20,}' \
  2>/dev/null || true)
[ -n "$cred_hit" ] && \
  deny "Hardcoded credential pattern detected. Use env vars / secret manager. (B-SEC-1)"

exit 0
