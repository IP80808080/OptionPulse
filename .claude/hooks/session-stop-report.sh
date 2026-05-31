#!/usr/bin/env bash
# Stop: end-of-session summary.
root="${CLAUDE_PROJECT_DIR:-.}"
cd "$root" || exit 0
echo "🏁 Session end — OptionPulse"
if command -v python3 >/dev/null 2>&1 && [ -f .claude/hooks/docs-sync.py ]; then
  python3 .claude/hooks/docs-sync.py 2>&1 | tail -1 | sed 's/^/  invariants: /'
fi
if [ -f docs/PLAYBOOK.md ]; then
  grep -m1 "Current Step" docs/PLAYBOOK.md 2>/dev/null | sed 's/^/  /'
fi
exit 0
