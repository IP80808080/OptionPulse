# RUNBOOK — Operations

> Owns ops procedures. (Mirrors the standalone 07-RUNBOOK; this is the governed copy.)

| Situation | First move |
|---|---|
| Kite WebSocket drops | Auto-reconnect triggers; if stuck, restart ingestion service; Upstox failover activates in <2 sec |
| NSE scraping blocked | Fall back to Kite REST for option chain; check IP block; rotate session cookie |
| Bhavcopy download fails | Retry from NSE archives URL; check date format; max 3 retries then alert |
| Feed gap (missed signals) | Mark window Degraded → replay Bhavcopy for missed dates (idempotent) |
| Alert latency high | Check Valkey priority queue depth; check Listmonk SMTP queue; check Telegram bot rate limits |
| Advice text shipped | Flip AI to stub template NOW; add case to advice-filter battery; compliance incident |
| Razorpay webhook failing | Check webhook signature; check ngrok/reverse proxy; manual status check via Razorpay dashboard |
| Kite session expired | Daily refresh cron must run at 07:00 IST; check cron logs; manual re-auth if needed |
| Service down | `docker compose up -d --no-deps <svc>`; check `docker compose logs -f <svc>` |
| Fee mismatch | Don't touch append-only tables; investigate via audit_log; forward to founder |

Full detail and procedures: [context/wiki/07-RUNBOOK.md](../context/wiki/07-RUNBOOK.md).
