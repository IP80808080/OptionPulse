#!/usr/bin/env bash
# PreToolUse(Edit|Write): OptionPulse compliance guard. Exit 2 = block.
# Catches advice-like language written into AI narrative / prompt surfaces (B-AI-1).
input=$(cat)
path=$(printf '%s' "$input" | jq -r '.tool_input.file_path // empty' 2>/dev/null)
new_content=$(printf '%s' "$input" | jq -r '.tool_input.new_string // .tool_input.content // empty' 2>/dev/null)
deny() { printf '⛔ COMPLIANCE BLOCK: %s\n' "$1" >&2; exit 2; }
[ -z "$path" ] && exit 0

case "$path" in
  *enrichment*|*narrative*|*prompt*|*ai_*|*/ai/*)
    if printf '%s' "$new_content" | grep -qiE '\b(bullish|bearish|smart money|price target|should buy|should sell|we recommend|expect .* to (rise|fall))\b'; then
      deny "Advice-like phrasing on an AI narrative surface violates B-AI-1 (descriptive, never directive). State WHAT happened, not what to do. See context/wiki/04-COMPLIANCE-PLAYBOOK.md."
    fi
    ;;
esac
exit 0
