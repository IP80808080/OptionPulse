#!/usr/bin/env bash
# PostToolUse(Bash): after a successful commit, remind to sync docs + run /doctor.
input=$(cat)
cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null)
case "$cmd" in
  *"git commit"*)
    echo "📝 Commit recorded. If this changed scope/decision/feature, run: /sync then /doctor"
    ;;
esac
exit 0
