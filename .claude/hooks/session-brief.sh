#!/usr/bin/env bash
# SessionStart: orient the agent. Prints current phase, version, open blockers, next gate.
root="${CLAUDE_PROJECT_DIR:-.}"
cd "$root" || exit 0
echo "🧭 OptionPulse session brief"
echo "────────────────────────────"
if [ -f docs/FLOW.md ]; then
  grep -m1 "Current Phase" docs/FLOW.md | sed 's/^/  /'
fi
if [ -f docs/CHANGELOG.md ]; then
  ver=$(grep -oE '\[[0-9]+\.[0-9]+\.[0-9]+\]' docs/CHANGELOG.md | head -1)
  echo "  Version: ${ver:-unreleased}"
fi
if [ -f docs/PROBLEM_LOG.md ]; then
  open=$(grep -c '🔴 Open' docs/PROBLEM_LOG.md 2>/dev/null || echo 0)
  echo "  Open problems: $open"
fi
echo "  Critical-path reminder: PRB-002 (NSE ToS) + PRB-003 (Kite ToS) must resolve before PAID launch — see docs/PROBLEM_LOG.md"
echo "  Talk to FLOW: 'FLOW: status' | 'FLOW: next'"
exit 0
