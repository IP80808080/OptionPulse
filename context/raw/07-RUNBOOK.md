# OptionPulse — Operations Runbook (India Pivot, v0.2.0)

> What to do when things happen. Deploy, roll back, recover from feed gaps, respond to incidents.
> Written so a tired on-call person can follow it at 3 AM IST without context.
>
> Indian market hours: NSE opens 09:15 IST, closes 15:30 IST. F&O expiry is every Thursday (Bank
> Nifty / Nifty weekly). High-severity incidents during market hours are P0. Same incidents outside
> market hours are P1 unless they block the next day's open.

---

## Table of Contents

- [Deploy](#deploy)
- [Rollback](#rollback)
- [Feed-Gap Recovery](#feed-gap-recovery)
- [Kite WebSocket Disconnect](#kite-websocket-disconnect)
- [NSE Scraping Blocked](#nse-scraping-blocked)
- [Kite Session Token Expired](#kite-session-token-expired)
- [Latency Breach](#latency-breach)
- [AI / Advice-Filter Incident](#ai--advice-filter-incident)
- [Compliance Incident](#compliance-incident)
- [Razorpay Webhook Failing](#razorpay-webhook-failing)
- [On-Call Quick Reference](#on-call-quick-reference)

---

## Deploy

```bash
# 1. Gitea Actions CI must be green before any deploy
# 2. CI builds and pushes the image to the self-hosted registry
# 3. Staged rollout — one service at a time
docker compose pull <service>
docker compose up -d --no-deps <service>

# 4. Watch logs for 2 minutes after each service comes up
docker compose logs -f <service>

# 5. Verify in Grafana:
#    - Ingestion: tick rate normal, no parse errors, no gap alerts
#    - Classifier: signal distribution unchanged, confidence histogram stable
#    - Delivery: Telegram send success rate > 99%, Listmonk queue draining
#    - No new errors in Loki in the 5 minutes after deploy
```

Healthy deploy looks like: error rate flat, p95 alert latency < 2 seconds during market hours,
no message drops, classifier confidence distribution unchanged versus pre-deploy baseline.

Never deploy `latest` tag to production. Always pin image tags so rollback is one command.
Always keep the previous two image tags in the registry before pruning.

---

## Rollback

```bash
# Re-deploy the previous known-good image tag
docker compose pull <registry>/<service>:<previous-tag>
docker tag <registry>/<service>:<previous-tag> <registry>/<service>:current
docker compose up -d --no-deps <service>

# Confirm the rollback is stable
docker compose logs -f <service>
# Watch for 2 minutes; verify Grafana metrics return to pre-incident baseline
```

If the rollback itself fails (image missing, registry unreachable):

```bash
# Build locally from the last known-good git tag
git checkout <last-good-tag>
docker compose build <service>
docker compose up -d --no-deps <service>
```

---

## Feed-Gap Recovery

**Symptom:** Prometheus alert `ingestion_gap_detected` — no Kite ticks for more than 60 seconds
during market hours, OR a Bhavcopy file is missing for a trading day.

**Kite/live-feed gap (during market hours):**

```text
1. Confirm scope in Grafana: which symbols, which time window.
2. Mark affected window in flow_events as quality_flag = 'DEGRADED' (do not delete rows).
3. Check whether the multi-broker failover already kicked in (check audit_log for failover events).
4. If no failover: force a Kite reconnect; if Kite is still down, manually trigger failover
   to Upstox by setting ACTIVE_BROKER=upstox in the running config and restarting ingestion.
5. Once live feed is restored, attempt to backfill the gap:
   - NSE option chain for the affected window is available via NSE hidden JSON APIs for the
     current trading day; replay against the classifier.
   - For gaps older than the current day, Bhavcopy EOD is the backfill source (OI, price, volume
     are end-of-day only — intraday ticks for gaps older than 1 day cannot be recovered).
6. After backfill, verify signal counts for the window are plausible vs adjacent windows.
7. Clear quality_flag = 'DEGRADED' only if the gap is fully filled. If partial, mark 'PARTIAL'.
8. Log the incident: duration, root cause, broker that failed, backfill status, to audit_log.
```

**Bhavcopy gap (EOD data missing):**

```text
1. NSE Bhavcopy archives are public domain. Missing dates can be re-downloaded from:
   nseindia.com/all-reports (FO Bhavcopy: fo{DDMMMYYYY}bhav.csv.zip)
2. Re-run the Bhavcopy parser and loader for the missing date.
3. Re-run the EOD signal classifiers (OI_SPIKE, PCR_EXTREME, DELIVERY_SPIKE, etc.) for
   the backfilled date to generate any signals that were missed.
4. Do not re-send alerts for backfilled signals older than 24 hours — log them in
   flow_events with delivery_status = 'BACKFILLED_NO_ALERT'.
```

---

## Kite WebSocket Disconnect

**Symptom:** Kite WebSocket drops; ingestion service logs `KiteWebSocketDisconnect` or tick rate
drops to zero in Grafana.

The ingestion service must implement auto-reconnect. This section covers manual intervention when
auto-reconnect fails after 3 attempts.

```text
1. Check audit_log for failover events — automatic failover to Upstox may have already occurred.
2. If automatic failover did not occur, manually trigger:
   Set ACTIVE_BROKER=upstox in the secret manager.
   Restart the ingestion service: docker compose restart ingestion
3. Verify Upstox feed is live in Grafana (tick rate resumes within 30 seconds).
4. Diagnose the Kite disconnect:
   - If Kite API status page shows an incident: wait for resolution, then switch back.
   - If the Kite session token expired mid-day (unusual but possible): run the token
     refresh procedure manually (see Kite Session Token Expired section).
   - If the connection was rate-limited: check the number of ticker subscriptions;
     Kite Connect limits WebSocket subscriptions per connection.
5. Once Kite is confirmed healthy, switch back:
   Set ACTIVE_BROKER=kite, restart ingestion, verify tick rate.
6. Log the failover duration and root cause in audit_log.
```

Failover priority order: Kite (primary) -> Upstox (secondary) -> Dhan -> Fyers -> Angel One.
Each failover must be logged. Automatic re-promotion back to Kite requires 5 minutes of stability
on the fallback broker before switching back.

---

## NSE Scraping Blocked

**Symptom:** Option chain fetcher returns HTTP 403, 429, or a Cloudflare challenge page instead of
the expected JSON. This blocks PCR, GEX, and MAX_PAIN signals which depend on option chain data.

```text
1. Confirm the block is from NSE and not a local network issue:
   curl -s -o /dev/null -w "%{http_code}" https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY
   If 403/429: NSE has blocked the scraper IP or rate-limited the session.
   If 200: the scraper itself has a bug (check session cookie freshness).

2. Immediate fallback — use Kite REST API for option chain data:
   kite.get_instruments('NFO')  # instrument list
   kite.historical_data(...)    # OI and price data via REST
   This is slower and less complete than the NSE hidden API, but unblocks signals.
   Switch OPTION_CHAIN_SOURCE=kite_rest in the running config and restart affected workers.

3. Rotate the NSE scraper IP if you have multiple egress IPs available.

4. Refresh the NSE session cookies:
   The scraper must first hit https://www.nseindia.com (the homepage) to obtain a valid
   session, then hit the API endpoint with those cookies. A stale or missing session is
   the most common cause of 403 errors. Re-run the session refresh procedure.

5. If NSE blocking persists beyond 30 minutes: mark option-chain-dependent signals as
   DEGRADED in the status dashboard; notify founder via Telegram that PCR/GEX signals
   are running on Kite REST (lower fidelity) until NSE access is restored.

6. Log the block duration, fallback used, and signals affected in audit_log.
```

---

## Kite Session Token Expired

**Symptom:** Kite API calls return `TokenException: Invalid or missing token` or `Error 403`.
This happens at midnight IST when Kite invalidates all session tokens, or if the daily refresh
cron at 07:00 IST did not run.

```text
1. Check whether the 07:00 IST cron ran:
   docker compose logs kite-token-refresh | tail -50
   Look for "Token refreshed successfully" in today's log.

2. If the cron did not run (service crash, clock skew, etc.), run the refresh manually:
   docker compose exec ingestion python scripts/refresh_kite_token.py
   The script should: obtain a request token via Kite login flow, exchange it for an
   access token, store the access token in the secret manager (Vault), confirm success.

3. Restart the ingestion service to pick up the new token:
   docker compose restart ingestion

4. Verify connectivity: check Grafana tick rate resumes within 60 seconds.

5. Diagnose why the cron failed and fix before the next market day. The 07:00 IST cron
   must be reliable — a missing token at market open (09:15 IST) means no live data.

6. If the Kite login flow itself is broken (e.g. Kite changed their login page):
   - Temporarily switch to Upstox as the primary broker (see Kite WebSocket Disconnect).
   - Fix the Kite login automation before the next trading day.
```

---

## Latency Breach

**Symptom:** p95 event-to-delivery latency exceeds 2 seconds during market hours (Prometheus alert
`alert_latency_p95_breach`).

| Likely cause | Where to check | Action |
|---|---|---|
| Classifier CPU saturation | Classifier CPU metric in Grafana | Add a classifier replica for the hot symbol partition |
| Redpanda consumer lag | Redpanda consumer group lag metric | Scale consumers; check partition balance |
| Valkey priority queue stalled | Valkey queue depth metric | Inspect queue for stuck messages; restart delivery worker if stuck |
| Ollama AI narrative slow | AI service latency metric | Fall back to descriptive-without-narrative (B-AI-2); narrative is non-blocking — events ship without it |
| Listmonk SMTP queue backed up | Listmonk admin panel queue depth | Check SMTP relay credentials; check upstream SMTP provider status; throttle batch size if provider rate-limiting |
| Telegram Bot API rate limited | Telegram delivery error logs | The Bot API has a 30 messages/second limit per bot; add a rate limiter with backoff if not already present |
| NSE option chain fetch slow | Option chain fetch latency metric | Reduce fetch frequency or switch to Kite REST (see NSE Scraping Blocked) |

The AI narrative is non-blocking (B-AI-2). If Ollama is slow or unhealthy, ship the event with
structured data only and backfill the narrative when Ollama recovers. Never hold an alert waiting
on the LLM. A structured alert with no narrative text is fully correct behaviour.

---

## AI / Advice-Filter Incident

**Symptom:** A narrative containing advice-like language reached a subscriber (e.g., "bullish",
"target", "should buy", "smart money accumulating"), OR the advice-filter rejection rate spiked
above baseline (Prometheus alert `advice_filter_rejection_spike`).

This is a compliance incident under SEBI (Investment Advisers) Regulations 2013. Treat it as P0
regardless of market hours.

```text
1. IMMEDIATE ACTION (do this before investigating):
   Set AI_MODE=stub in the running config.
   Restart all AI narrative workers.
   docker compose restart ai-narrative
   Effect: all alerts continue to ship with structured data only; no AI text is generated.
   Subscribers receive fully functional alerts. This is the safe fallback state.

2. Pull the offending narrative and its input from Loki:
   Search for the alert_id that triggered the incident.
   Log: the full prompt, the raw LLM output, the filter decision, and the final text shipped.

3. Add the case to the adversarial test battery in 04-COMPLIANCE-PLAYBOOK.md:
   - The prompt that generated the bad output
   - The bad output
   - Why it violates B-AI-1
   - The expected output (structured data only, or a corrected descriptive narrative)

4. Patch the system prompt and/or the BANNED word list.
   CI must pass the expanded adversarial battery before AI narratives are re-enabled.

5. Re-enable narratives: set AI_MODE=narrative, restart workers, monitor rejection rate.

6. If the bad narrative was sent to subscribers:
   - Log the incident in audit_log with timestamp, affected alert_ids, and text sent.
   - Do not attempt to retract or delete the sent message (append-only principle).
   - Correct forward: if a follow-up correction is warranted, send a new alert with
     corrected descriptive text only. Never frame it as "we retract our previous advice" —
     frame it as additional data.
```

---

## Compliance Incident

**Symptom:** A subscriber's tier is wrong (e.g., a TRIAL subscriber received real-time data they
should not have), or a monthly reconciliation of subscriber counts does not match Razorpay records,
or the status_attestations table shows a gap.

```text
1. Do NOT alter status_attestations or audit_log rows.
   These tables are append-only (B-CMP-2). Altering them destroys auditability and your
   legal defensibility. Corrections are made by inserting new rows, not editing old ones.

2. Investigate via audit_log:
   SELECT * FROM audit_log WHERE subscriber_id = '<id>' ORDER BY created_at;
   Determine: when was the tier set, who set it, what was attested.

3. If a subscriber was mis-tiered:
   INSERT a new status_attestations row with the correct tier and a note explaining the
   correction. The new row supersedes the old one for access control decisions.
   INSERT a new audit_log row documenting the correction, the reason, and the operator who
   made it.

4. Check whether the mis-tiered subscriber received data or signals they should not have:
   Query flow_events delivery records for the subscriber during the mis-tier window.
   Document the scope in audit_log.

5. Reconcile subscriber counts against Razorpay subscription records:
   Pull Razorpay active subscription list via API.
   Compare against status_attestations for PAID tier.
   Any delta must be investigated and resolved with a new attestation row.

6. If real-time NSE data was delivered to a FREE/TRIAL subscriber:
   Document in audit_log. This is a B-CMP-3 violation. The delivery-layer gate must be
   patched before the next market day. Write a regression test that covers this gate.

7. Proactive disclosure: if a billing discrepancy is found, correct it in Razorpay before
   the subscriber notices. A proactive correction is far safer than a disputed charge.
```

---

## Razorpay Webhook Failing

**Symptom:** Razorpay webhook events (subscription.activated, subscription.charged,
subscription.cancelled) are not being processed; subscriber tiers are not updating after payment.

```text
1. Check the webhook delivery log in the Razorpay dashboard:
   Razorpay Dashboard -> Webhooks -> Recent Deliveries
   Look for failed deliveries and the HTTP response code returned by your endpoint.

2. Common causes and fixes:

   HTTP 400 (signature verification failed):
   - The webhook secret in the secret manager may have been rotated in Razorpay but not
     updated locally. Update RAZORPAY_WEBHOOK_SECRET in the secret manager and restart
     the billing service.

   HTTP 500 (internal error):
   - Check billing service logs: docker compose logs billing | tail -200
   - Look for database errors (is Postgres healthy?), schema mismatches, or unhandled
     event types.

   HTTP 404 (endpoint not found):
   - The billing service may not be running or the endpoint path changed.
   - Verify: curl -s -o /dev/null -w "%{http_code}" https://<your-domain>/webhooks/razorpay

   Razorpay cannot reach your endpoint (timeout/connection refused):
   - Check whether the server's public IP or DNS has changed.
   - Check firewall rules — the Razorpay IP range must be allowed to reach the webhook port.

3. Retry failed webhooks:
   In the Razorpay dashboard, select the failed events and click Retry.
   Razorpay will re-deliver the webhook payload to your endpoint.

4. Manual recovery if webhooks cannot be re-delivered:
   Pull the subscription state directly from Razorpay API:
   GET /v1/subscriptions/<subscription_id>
   Use the API response to manually insert the correct status_attestations and audit_log rows.

5. Log the incident: duration, events missed, manual actions taken, in audit_log.
```

---

## On-Call Quick Reference

| Situation | First move | Section |
|---|---|---|
| Service down | `docker compose up -d --no-deps <svc>` + check logs | Deploy |
| Bad deploy | Rollback to pinned previous tag immediately | Rollback |
| No live ticks (market hours) | Check audit_log for failover; if none, trigger Upstox manually | Kite WebSocket Disconnect |
| NSE option chain returning 403 | Switch OPTION_CHAIN_SOURCE=kite_rest, restart workers | NSE Scraping Blocked |
| Kite token error | Run kite-token-refresh manually, restart ingestion | Kite Session Token Expired |
| Bhavcopy missing for a date | Re-download from NSE archives, re-run Bhavcopy loader | Feed-Gap Recovery |
| Alerts slow (> 2s p95) | Check Valkey queue depth; AI narrative is non-blocking | Latency Breach |
| AI narrative generating advice text | Set AI_MODE=stub NOW, then investigate | AI / Advice-Filter Incident |
| Subscriber wrong tier | Append corrected attestation row; never edit existing rows | Compliance Incident |
| Razorpay webhooks not processing | Check signature secret; retry from Razorpay dashboard | Razorpay Webhook Failing |

Prometheus Alertmanager routes all P0 alerts to the founder's personal Telegram chat. P1 alerts go
to the ops Telegram channel. Every on-call action must be followed by an audit_log entry with the
timestamp, action taken, and outcome.

---

*OptionPulse Runbook v2.0 (India Pivot, ITER-002). Calm steps for loud moments.*
