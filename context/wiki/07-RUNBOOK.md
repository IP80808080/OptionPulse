# 🛠 OptionPulse — Operations Runbook

> 🌸 **What to do when things happen. Deploy, roll back, recover from feed gaps, respond to incidents. Written so a tired on-call person can follow it at 3am.**

---

## 📚 Table of Contents

- [🚀 Deploy](#-deploy)
- [↩️ Rollback](#-rollback)
- [📉 Feed-Gap Recovery](#-feed-gap-recovery)
- [🐌 Latency Breach](#-latency-breach)
- [🤖 AI / Advice-Filter Incident](#-ai--advice-filter-incident)
- [🔐 Compliance Incident](#-compliance-incident)
- [📟 On-Call Quick Reference](#-on-call-quick-reference)

---

## 🚀 Deploy

```bash
# 1. CI (self-hosted Gitea Actions runner) must be green
# 2. Build + push image to self-hosted registry (done by CI)
# 3. Staged rollout
docker compose pull <service>
docker compose up -d --no-deps <service>
# 4. Watch
docker compose logs -f <service>
# 5. Verify metrics in Grafana: latency, drop rate, error rate
```

> ✅ **Healthy deploy looks like**
> Error rate flat, p95 alert latency < 1s, no message drops, classifier confidence distribution unchanged.

---

## ↩️ Rollback

```bash
# Re-deploy the previous known-good image tag
docker compose pull <service>:<previous-tag>
docker tag <service>:<previous-tag> <service>:current
docker compose up -d --no-deps <service>
```

> ⚠️ **Important**
> Always keep the previous image tag. Never deploy `latest` to prod — pin tags so rollback is one command.

---

## 📉 Feed-Gap Recovery

**Symptom:** Prometheus alert "ingestion gap" — no events for a ticker/window, or a packet-loss flag.

```text
1. Confirm scope: which window, which symbols (Grafana ingestion dashboard).
2. Mark the affected window "Degraded" in flow.events (data integrity policy).
3. Backfill:
   - Pull the archived raw feed for the window from MinIO (raw-feed/{date}).
   - Replay through the classifier into flow.events (idempotent — safe to re-run).
4. Verify counts reconcile against the vendor's record for the window.
5. Clear the "Degraded" mark only if the gap is fully filled.
```

> 💡 **Pro Tip**
> Idempotent delivery + event ids mean replay won't double-alert users. Test this property — it's the whole reason recovery is safe.

---

## 🐌 Latency Breach

**Symptom:** p95 event→delivery > 1s.

| Likely cause | Check | Action |
|---|---|---|
| Classifier saturation | Classifier CPU, queue depth | Add a classifier replica for the hot symbol partition |
| Stream backpressure | Redpanda lag | Scale consumers; check partition balance |
| Enrichment stall | AI service latency | Fall back to descriptive-without-narrative; narrative is enrichment, not blocking |
| Delivery fan-out | Channel API errors | Check Discord/Telegram/Twilio status; retry queue |

> 🌸 **Friendly Note**
> The AI narrative is **non-blocking**. If the AI service is slow, ship the event with the structured data and backfill the narrative — never hold an alert waiting on the LLM.

---

## 🤖 AI / Advice-Filter Incident

**Symptom:** A narrative containing advice-like language reached a user, OR the advice-filter rejection rate spiked.

```text
1. IMMEDIATE: flip AI_MODE to descriptive-without-narrative (structured data only).
   Alerts keep flowing; no AI text ships.
2. Pull the offending narrative + input from logs.
3. Add the case to the adversarial test battery (04-COMPLIANCE-PLAYBOOK.md).
4. Patch system prompt and/or BANNED list; CI must pass the expanded battery.
5. Re-enable narratives only after the battery is green.
```

> ❌ **Critical**
> Advice reaching a user is a compliance incident, not a bug. Default to silencing the AI text immediately; the structured data alone is fully functional.

---

## 🔐 Compliance Incident

**Symptom:** Monthly reconciliation mismatch, or a user's status looks wrong.

```text
1. Do NOT alter status_attestations or audit_log (append-only — altering them
   destroys your defensibility).
2. Investigate via the audit log: when did status change, what was attested.
3. If a user was mis-tiered (e.g. professional charged as nonprofessional),
   correct forward with a new attestation row; document in audit_log.
4. Reconcile fees owed vs invoiced; flag delta to OPRA/vendor proactively.
```

> ⚠️ **Important**
> Proactive disclosure of a fee mismatch is far safer than a discovered one. The append-only log is your evidence that you operated in good faith.

---

## 📟 On-Call Quick Reference

| Situation | First move | Doc |
|---|---|---|
| Service down | `docker compose up -d --no-deps <svc>`; check logs | Deploy |
| Bad deploy | Rollback to pinned previous tag | Rollback |
| No events flowing | Mark Degraded → backfill from MinIO | Feed-Gap |
| Alerts slow | Add classifier replica; AI is non-blocking | Latency |
| Advice text shipped | Flip AI to data-only NOW | AI Incident |
| Fee mismatch | Don't touch append-only tables; investigate via audit log | Compliance |

> 💡 **Pro Tip**
> Wire every Prometheus Alertmanager alert to a dedicated ops Discord channel. You already have Discord infrastructure for the product — reuse it for ops.

---

*OptionPulse Runbook v1.0. Calm steps for loud moments.*
