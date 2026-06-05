# OptionPulse

> Indian F&O intelligence. Weekly-expiry-first, email-native, descriptive-only AI context. We don't trade — revenue is subscription.

**Version:** `0.2.0` · **Last Release:** `0.1.0` · **Phase:** P0 — Foundation & Jugaad Stack · **Iteration:** `ITER-002`

## Quick start
1. Read [`CLAUDE.md`](../CLAUDE.md) — the operating manual.
2. Talk to [`docs/FLOW.md`](./FLOW.md): `FLOW: status`, then `FLOW: next`.
3. Dev stack: `cp .env.example .env && docker compose up -d` (self-hosted, zero-cap).

## The docs operating system
You only ever talk to **FLOW**. It checks **BOUNDARIES**, does the work, triggers the **CONTROLLER**
to sync every doc, and verifies invariants. See [`CONTROLLER.md`](./CONTROLLER.md) for the full map.

## The five things that matter
1. Data is free — NSE Bhavcopy (public domain) + Zerodha Kite API (free with account). No license wait.
2. Founder tier (you) gets all 25 signals real-time. Public gets paid (₹499-999/mo) or 7-day trial only.
3. Jugaad stack: 5 broker APIs simultaneously + NSE hidden JSON + YouTube intel + Telegram monitoring.
4. AI is descriptive, never directive (SEBI IA Regs 2013 — data product, not investment adviser).
5. Moat = GEX + OI velocity + weekly expiry signals + email delivery that incumbents don't do.
