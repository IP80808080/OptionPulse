.PHONY: up down logs ps reset doctor compliance brief
up:         ; docker compose up -d
down:       ; docker compose down
logs:       ; docker compose logs -f
ps:         ; docker compose ps
reset:      ; docker compose down -v && docker compose up -d
doctor:     ; python3 .claude/hooks/docs-sync.py
compliance: ; @echo "Run /compliance inside a Claude Code session (invokes compliance-auditor)"
brief:      ; bash .claude/hooks/session-brief.sh
monitor:    ; python3 .claude/scripts/context-monitor.py
