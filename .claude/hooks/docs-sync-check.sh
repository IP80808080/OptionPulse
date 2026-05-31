#!/usr/bin/env bash
# PostToolUse(Edit|Write): warn (non-blocking) if docs drift after a doc edit.
root="${CLAUDE_PROJECT_DIR:-.}"
input=$(cat)
path=$(printf '%s' "$input" | jq -r '.tool_input.file_path // empty' 2>/dev/null)
case "$path" in
  *docs/*.md|*CLAUDE.md)
    if command -v python3 >/dev/null 2>&1 && [ -f "$root/.claude/hooks/docs-sync.py" ]; then
      out=$(cd "$root" && python3 .claude/hooks/docs-sync.py 2>&1)
      echo "$out" | grep -q '❌' && { echo "⚠️  docs drift after editing $path:"; echo "$out" | sed 's/^/   /'; }
    fi
    ;;
esac
exit 0
