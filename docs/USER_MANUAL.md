# OptionPulse — User Manual (how to use it)

The complete "how to actually use the product" reference — every surface, what each does, and
step-by-step task recipes. This is the **operating manual**, not the install guide: for first-time
setup (clone → `op up` → first login) see [TUTORIAL.md](TUTORIAL.md); for ops procedures see
[RUNBOOK.md](RUNBOOK.md).

> **What OptionPulse does — and doesn't.** It *observes and reports* Indian F&O order-flow (25 signal
> types) and describes what happened. It does **not** predict prices, recommend trades, or give advice
> (a deterministic filter enforces this — SEBI Research Analyst / Investment Adviser rules). Read every
> number as an observation, never a suggestion.

> **Maturity note.** The CLI surfaces (`op`, `op term`, `op jugaad`) and the existing dashboard pages
> work today. Sections marked **(cockpit — after P5.5+)** describe the full Founder Cockpit being built
> in the P5 plan; until those land, use the CLI as the primary surface.

---

## 1. The mental model (read once)

Three things to know:
1. **One shortcut runs everything: `op`.** Type `op` (or `op help`) for the menu. Everything in this
   manual is an `op` subcommand or a dashboard page.
2. **There are three surfaces:** the **web UI** (your daily cockpit), the **founder CLI terminal**
   (`op term`, god-mode, no login), and **jugaad** (`op jugaad`, the broker-token keeper that keeps the
   live feed alive).
3. **There are three tiers (access levels):** **Founder (Tier 0)** = you, all 25 signals, everything;
   **Paid (Tier 1)** = subscribers, core signals, 15-min delay; **Trial (Tier 2)** = 7-day EOD taster.
   Your tier is resolved server-side; every surface shows only what your tier is entitled to.

---

## 2. The CLI — `op` (works today)

Run `op` with no argument for the full colour menu. The everyday commands:

| Command | What it does |
|---|---|
| `op up` / `op down` | Start / stop the whole stack (Docker) |
| `op ps` / `op logs [svc]` | What's running / tail logs (all or one service) |
| `op restart` / `op reset` | Reboot / **wipe DB volumes** and start fresh |
| `op api` | Start the backend API on `:8000` *(after P5.1)* |
| `op web` | Start the web dashboard → http://localhost:3000 |
| `op term [SYMBOL]` | Founder CLI terminal (default NIFTY) — see §3 |
| `op jugaad <cmd>` | Broker-token manager — see §4 |
| `op test [area]` / `op lint` | Run the backend suite / linters (mirrors CI) |
| `op brief` / `op doctor` | Session brief / doc-drift check |

**Recipe — boot and confirm:** `op up` → wait ~30s → `op ps` (all healthy) → `op logs` to watch.

---

## 3. The Founder Terminal — `op term` (Tier 0, no login)

The god-mode console: live OI heatmap + signal feed in your terminal, on free EOD data, no auth.

```bash
op term              # NIFTY
op term BANKNIFTY    # pick an index
```

**How to read it.** Each row is an *observed* order-flow event the classifier detected — described
exactly as measured (no advice). Examples:
- **OI_SPIKE** — open interest on a strike added > 5× its 5-day average in one bar (shows the ratio).
- **SWEEP** — rapid consecutive fills across strikes of one expiry (shows strike span + fill count).
- **PCR_EXTREME** — put/call ratio crossed below 0.5 or above 1.5 (shows the raw ratio).
- **INDIA_VIX_THRESHOLD** — India VIX crossed a 15 / 20 / 25 level (shows level + current value).

The full 25-signal catalogue is in [CLAUDE.md](../CLAUDE.md). Founder sees all 25; lower tiers a subset.

---

## 4. Jugaad — `op jugaad` (broker tokens that keep the feed alive)

OptionPulse reads live data from 7 broker accounts. Their login tokens expire daily; **jugaad** keeps
them fresh so the feed doesn't go dark at market open.

```bash
op jugaad status      # health of all 7 brokers (live / expiring / expired)
op jugaad refresh     # refresh tokens that are due now
op jugaad bootstrap   # first-time setup of the credential/token store
op jugaad daemon      # run the always-on refresher (06:15 + 06:30 IST)
```

**The token model (what to expect):**
- **Auto-refresh:** Upstox (1-year read-only token, the always-on standby), Angel + Shoonya (headless TOTP).
- **Monitor + push-to-paste:** Kite, Dhan, Fyers, Alice — jugaad alerts you; you paste a fresh token.

**Recipe — a broker shows `EXPIRED` in `op jugaad status`:** if it's an auto-refresh broker, run
`op jugaad refresh`; if it's a monitor broker, follow the alert and paste a fresh token (steps in your
local `API_KEYS_SETUP.local.md`). Tokens are stored data-only (no trading/withdrawal access) and are
never printed in logs.

---

## 5. The Web UI — your daily cockpit

Open `op web` → http://localhost:3000 → **Log in** (Authentik SSO). To use it as **founder**, do the
one-time bootstrap in [TUTORIAL.md](TUTORIAL.md) §4d (set `FOUNDER_USER_IDS` to your SSO `sub`).

### Pages and how to use them
| Page | What it shows | How to use it |
|---|---|---|
| **Overview** *(cockpit)* | Market snapshot + live feed + key indicator tiles | Your home — glance at the day at a glance |
| **Feed** | Live signal stream (newest first) | Watch real-time order-flow events as they fire |
| **Heatmap** | Open interest by strike | Spot where OI is concentrated for the chosen index |
| **Indicators / Charts** | India VIX, PCR, GEX, max-pain (charts after P5.6) | Read the regime context behind the signals |
| **Option chain** | Strikes, OI, IV, PCR | Inspect the current chain for a symbol |
| **Filters** | Your saved alert filters | Choose which signals get delivered to you (recipe below) |
| **History** | Past signals, searchable | Review what fired earlier; filter by symbol/type/date |
| **Preferences** | Delivery channels + daily cap | See where alerts go (email / Telegram) |
| **Brokers** *(cockpit, Tier 0)* | 7-broker token status | The UI view of `op jugaad status` |
| **System** *(cockpit, Tier 0)* | Ingestion + system health | Data freshness, queue depth, last-signal age |
| **Admin** *(cockpit, Tier 0)* | Users, tiers, billing, audit | Manage subscribers when public (recipe below) |
| **Settings** *(cockpit)* | Profile, API keys, alert prefs, export | Manage your account |

### Task recipes
- **Create an alert filter:** Filters → *New* → name it, pick instruments + signal types + a minimum
  confidence → Save. New matching signals are delivered to your channels.
- **Read the OI heatmap:** Heatmap → pick a symbol; darker cells = more open interest at that strike.
- **Change a user's tier (founder/admin, cockpit):** Admin → Users → find the user → set tier → confirm.
  The change is recorded to the append-only audit log automatically.
- **Rotate an API key (cockpit):** Settings → API keys → *Revoke* the old, *Create* a new one (shown once).
- **Export your data (cockpit):** Settings → Export → choose CSV/JSON.

---

## 6. What each tier can do

| | Founder (Tier 0) | Paid (Tier 1) | Trial (Tier 2) |
|---|---|---|---|
| Signals | All 25, all sources | Core set, Kite source | Top-3 EOD only |
| Latency | Real-time | 15-min delay | EOD |
| Surfaces | UI + CLI + jugaad + admin | UI + email/Telegram | EOD email digest |
| Duration | Permanent | Subscription | 7 days, then paywall |

A lower tier can never see a higher tier's data — gating is enforced server-side and fails closed.
"Founder" is a *data-access* tier; god-mode tooling is the CLI (`op term`) + the Tier-0 cockpit pages.

---

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| `op web` shows only one page | That's the public landing; the app is at `/dashboard/*` behind login. Click **Log in**. |
| `{"error":"auth_unavailable"}` on login | API/Authentik not ready — see TUTORIAL §7 (needs `op api` + the OIDC blueprint). |
| Port 8000 already in use | `lsof -iTCP:8000 -sTCP:LISTEN` → `kill <pid>`, or set `OP_API_BASE` to another port. |
| Logged in but everything is locked | Do the founder bootstrap (TUTORIAL §4d): set `FOUNDER_USER_IDS` to your SSO `sub`, restart, re-login. |
| A broker is `EXPIRED` | `op jugaad refresh` (auto brokers) or paste a fresh token (monitor brokers). |
| Feed looks empty/zero | Check `op jugaad status` + `op logs ingestion`; outside market hours the live feed is quiet (EOD data still loads). |

---

## 8. Where to go next
- **Setup from scratch:** [TUTORIAL.md](TUTORIAL.md)
- **Developer onboarding:** [ONBOARDING.md](../ONBOARDING.md)
- **Ops procedures:** [RUNBOOK.md](RUNBOOK.md) · **The rules:** [BOUNDARIES.md](BOUNDARIES.md)

> **Compliance.** OptionPulse reports observed market data only and is not investment advice. Nothing in
> the product or this manual is a recommendation to buy, sell, or hold any security.

---
*Generated/maintained via the `/usage-manual` skill. Regenerate after UI/CLI changes; keep descriptive-only (B-AI-1).*
