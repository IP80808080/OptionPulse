#!/usr/bin/env bash
# PreToolUse(Bash): before git push, ensure invariants are green (exit 2 blocks push).
root="${CLAUDE_PROJECT_DIR:-.}"
input=$(cat)
cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' 2>/dev/null)
case "$cmd" in
  *"git push"*)
    if command -v python3 >/dev/null 2>&1 && [ -f "$root/.claude/hooks/docs-sync.py" ]; then
      out=$(cd "$root" && python3 .claude/hooks/docs-sync.py 2>&1)
      if echo "$out" | grep -q '❌'; then
        echo "⛔ PUSH BLOCKED: docs invariants failing. Fix drift before pushing:" >&2
        echo "$out" | sed 's/^/   /' >&2
        exit 2
      fi
    fi
    ;;
esac
exit 0
