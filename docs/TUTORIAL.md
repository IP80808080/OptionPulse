# OptionPulse — Complete Tutorial (Zero → Running)

A plain-English, copy-paste walkthrough that takes you from a fresh clone to a live
OptionPulse you can actually use — first as the **founder** (full access), and then
the way a **paying client** would experience it.

> **What this is — and isn't.** OptionPulse *observes and reports* Indian F&O market
> activity. It describes what happened in the order flow; it does **not** predict
> prices, recommend trades, or give investment advice. Every narrative is
> descriptive by design (a deterministic filter enforces this, per SEBI Research
> Analyst / Investment Adviser regulations). Read every number here as an
> observation, never a suggestion.

> **Status note (2026-06-18).** The **founder CLI (`op term`) works today** on free
> EOD data. The **web dashboard login** depends on the P5 *local run path* steps
> (P5.1–P5.3: `op api`, the Authentik OIDC blueprint, founder bootstrap) landing via
> `/flow next`. Sections that need those steps are marked **(needs P5.x)**. Until
> then, use the CLI — it is the real Tier-0 surface.

---

## 0. The 60-second mental model

OptionPulse ingests NSE/BSE options & futures data, classifies it into **25 signal
types** (order-flow events like OI spikes, sweeps, put/call writing, bulk/block
deals, VIX thresholds), adds a **descriptive** plain-English narrative, and delivers
it three ways: a **founder CLI terminal**, a **web dashboard**, and **alerts**
(email / Telegram).

There are three **tiers** (access levels), and you — the founder — are Tier 0:

| Tier | Who | What they see |
|---|---|---|
| **Tier 0 — Founder** | You | All 25 signals, all data sources, real-time, no restrictions |
| **Tier 1 — Paid** | Subscribers (₹499–999/mo) | Core signals, Kite source, 15-min delay, email + Telegram |
| **Tier 2 — Free trial** | Funnel traffic | EOD top-3 signals, Nifty/BankNifty only, 7 days |

Everything is steered by one shortcut script: **`op`**. Run `op` (or `op help`) any
time to see the whole menu.

---

## 1. Prerequisites (install once)

| Tool | Why | Verify |
|---|---|---|
| **Docker Desktop** + **Compose** | Runs every backend service in containers | `docker compose version` |
| **Git** | Clone / pull | `git --version` |
| **Node 20** | The web dashboard (`web/`, Next.js) | `node --version` |
| **Python 3.12** | The founder CLI + tests outside Docker | `python3 --version` |

You can do everything in this tutorial with **Docker + Python**. Node is only needed
for the browser dashboard.

---

## 2. First-time setup (5 minutes)

```bash
# 1. Get the code
git clone <repo-url>
cd Dev

# 2. Create your environment file from the template
cp .env.example .env

# 3. Put the `op` shortcut on your PATH (one time)
ln -sf "$PWD/op" ~/.local/bin/op
hash -r

# 4. Boot the stack
op up
```

`op up` starts Postgres, ClickHouse, Valkey, Redpanda, Authentik, Grafana, and the
rest. Give it ~30 seconds for the health checks to pass.

```bash
op ps          # what's running
op logs        # live logs (Ctrl-C to stop)
op down        # stop everything (keeps your data)
```

### What to put in `.env`

For a **basic local run you can leave almost everything at its defaults.** The values
that matter for the founder dashboard (already in `.env.example`):

```bash
# Generate a real secret — the API will refuse to start without it:
SESSION_SECRET=<run: openssl rand -base64 64 | tr -d '\n'>

# Where the web app (op web) serves — CORS allowlist, never "*":
DASHBOARD_ORIGIN=http://localhost:3000
# Where the web app reaches the backend API:
OP_API_BASE=http://localhost:8000
# Plain-http local dev → don't require https on the session cookie:
COOKIE_SECURE=false

# Founder access — see §4 for how to fill this in correctly:
FOUNDER_USER_IDS=1
```

> **Never** paste a real broker key, password, or token into `.env` examples or into
> chat. Use placeholder shapes like `KITE_API_KEY=<your-kite-api-key>` (B-SEC-1).
> The live Indian broker stack reads its secrets from the secret manager, not `.env`.

---

## 3. The fastest way to see the product — the founder CLI

This is the **Tier-0 god-mode terminal**. It renders the OI heatmap and live signal
feed right in your console, on free EOD data, with **no login required**:

```bash
op term              # defaults to NIFTY
op term BANKNIFTY    # pick an index
```

What you're looking at: each row is an **observed** order-flow event the classifier
detected. A few examples, described exactly as the system reports them (no advice):

- **OI_SPIKE** — open interest on a strike added more than 5× its 5-day average in one
  bar. The terminal shows the ratio and the raw OI change.
- **SWEEP** — consecutive aggressive fills across multiple strikes of the same expiry
  within a short window. Shown with the strike span and fill count.
- **PCR_EXTREME** — the put/call ratio crossed below 0.5 or above 1.5. Shown as the
  raw ratio.
- **INDIA_VIX_THRESHOLD** — India VIX crossed a 15 / 20 / 25 level. Shown as the
  crossed level and current value.

These are **measurements of what happened**, not calls on what to do.

---

## 4. Founder login to the web dashboard **(needs P5.x)**

The web dashboard is gated behind single-sign-on (Authentik) and re-checks your tier
on the server for every page. To log in as the founder, three things must be running
and wired — this is exactly what PLAYBOOK steps **P5.1–P5.3** deliver:

### 4a. Start the API (P5.1)

```bash
op api          # starts the FastAPI backend on http://localhost:8000
curl localhost:8000/healthz     # → {"status":"ok"}
```

### 4b. The Authentik OIDC app is auto-seeded (P5.3)

Once the blueprint lands, the "OptionPulse Dashboard" OIDC application is created
automatically when Authentik boots — no manual admin-UI clicks. You can confirm at
`http://localhost:9100`. (Before P5.3, `/login` returns `auth_unavailable` — see §7.)

### 4c. Start the web app and log in

```bash
op web          # dev server → http://localhost:3000
```

Open **http://localhost:3000**, click **Log in** (the landing-page link added in
P5.4), and complete the Authentik sign-in. You'll land in the dashboard.

### 4d. Make *yourself* the founder (the bootstrap)

This is the step that trips everyone up. Tier is resolved server-side: a user is
**founder** only if their id is listed in `FOUNDER_USER_IDS`. Authentik issues you a
UUID `sub` (not `"1"`), so the default never matches you. Do this once:

```bash
# 1. Log in once (any tier — you'll start as trial).
# 2. Read your Authentik subject id:
curl -s localhost:8000/auth/me --cookie "op_session=<your-cookie>"
#    → {"authenticated":true,"user_id":"<your-uuid-sub>","tier":"trial"}
# 3. Put that id in .env and restart the API:
#    FOUNDER_USER_IDS=<your-uuid-sub>
op restart       # or: docker compose restart api
# 4. Log out and back in → /auth/me now returns "tier":"founder".
```

> `FOUNDER_USER_IDS` (env) is the **authoritative** founder gate. An optional DB row
> (`users.tier='founder'`) is belt-and-suspenders only and is not required.

---

## 5. Touring the dashboard (what each page shows)

Once you're in as founder, the dashboard surfaces (all under `/dashboard/*`) are:

| Page | What it reports |
|---|---|
| **Feed** | The live stream of classified signals, newest first |
| **Heatmap** | Open-interest distribution across strikes for the chosen index |
| **Option chain** | The current option chain (strikes, OI, IV, PCR) |
| **Indicators** | India VIX, PCR, GEX, max-pain readings |
| **Filters** | Your saved alert filters (which signals you want delivered) |
| **History** | Past signals, searchable |
| **Preferences** | Your delivery channels (email / Telegram) and daily cap |

A paying (Tier 1) client sees the same shell but a **narrower** set — core signals
only, a 15-minute delay on options data, Kite as the source — because the server
re-derives their tier and only sends what they're entitled to. A trial (Tier 2)
client sees locked teasers with an EOD top-3 sample. That gating is enforced
server-side and fails closed, so a lower tier can never see a higher tier's data.

> **Founder ≠ admin.** Tier 0 means you see *all the data*. There is no separate
> "super-admin" control panel — no user management or impersonation UI. Founder is a
> data-access tier, not an administrative role.

---

## 6. How a client would use it (the subscriber journey)

1. **Discover** — lands on the public page (`http://localhost:3000`), reads what
   OptionPulse observes.
2. **Trial** — signs up for a 7-day free trial (Tier 2): an EOD email digest with the
   day's top-3 signals on Nifty / BankNifty.
3. **Upgrade** — subscribes (Tier 1, ₹499–999/mo via Razorpay): core signals,
   15-minute-delayed options data, alerts to email + the Telegram channel, and the
   web dashboard.
4. **Use daily** — sets **Filters** for the signals they care about, receives alerts,
   and reviews **History** on the dashboard.

Everything they receive is descriptive market observation — the product never tells a
client to buy or sell.

---

## 7. Troubleshooting

**`{"error":"auth_unavailable"}` when you click Log in.**
The web app's `/login` proxies the backend `/auth/login`, which needs (a) the API
running on `OP_API_BASE` and (b) the Authentik OIDC application to exist.
- Is the API up? `curl localhost:8000/healthz`. If not, `op api` (needs P5.1).
- Is something else on port 8000? See below.
- Is the Authentik OIDC app seeded? It is once the P5.3 blueprint lands; before that
  you'd have to create it in the Authentik admin UI (`http://localhost:9100`).

**Port 8000 already in use.**
Another process (commonly a stray `php -S` dev server) can squat on 8000, so the web
app talks to the wrong server.
```bash
lsof -iTCP:8000 -sTCP:LISTEN        # find the squatter's PID
kill <pid>                          # free the port
# …or run the API elsewhere and point the web app at it:
#   OP_API_BASE=http://localhost:8010  (and serve uvicorn on 8010)
```

**The API won't start — `SESSION_SECRET` / `DASHBOARD_ORIGIN` error.**
The API refuses to boot without a `SESSION_SECRET`, and rejects an empty or `*`
`DASHBOARD_ORIGIN` (a security guard — the CORS allowlist must be explicit). Set both
in `.env` (see §2) and restart.

**The landing page is "just one page" with nothing to click.**
That's the public marketing page. The app lives under `/dashboard/*` behind login.
Use the **Log in** link (P5.4), or go straight to `http://localhost:3000/dashboard/feed`.

**I logged in but everything is locked.**
Your tier resolved to `trial`/`anon`. Do the founder bootstrap in §4d (set
`FOUNDER_USER_IDS` to your real `sub`, restart, re-login).

### Known issues → where each is fixed

Every run-path issue discovered in the 2026-06-18 audit, the symptom you'd see, and
the step that fixes it. Full evidence is in the
[run-path bug register](PROBLEM_LOG.md#run-path-bug-register--full-itemized-breakdown-of-prb-009--prb-010)
(BUG-01…BUG-13).

| Symptom you see | Bug | Fixed by |
|---|---|---|
| `op web` shows only the landing page, nothing to click | BUG-10 | P5.4 login link |
| Clicking Log in → `{"error":"auth_unavailable"}` | BUG-04 | P5.3 Authentik OIDC blueprint |
| API won't start — `SESSION_SECRET` / `DASHBOARD_ORIGIN` error | BUG-02, BUG-03 | P5.2 + `.env.example` keys ✅ |
| `op api` doesn't exist / nothing serves port 8000 | BUG-01 | P5.1 `Dockerfile.api` + `op api` |
| Something else is on port 8000 | BUG-07 | documented above ✅ |
| Logged in but you start as `trial`, not `founder` | BUG-11, BUG-12 | P5.3 founder bootstrap (§4d) |
| Login succeeds but the session "doesn't take" on http | BUG-06 | `COOKIE_SECURE=false` ✅ |
| Trial signup / billing pages 404 | BUG-08 | P5.2 mount signup/billing routers |
| Looking for a super-admin control panel | BUG-13 | none — founder is a data tier; god-mode is `op term` |

✅ = already fixed in the repo (config/docs). The rest land as you run `/flow next`
through P5.1 → P5.4.

---

## 8. Everyday commands

```bash
op up            # boot the stack            op down       # stop it
op api           # start the backend API     op web        # start the dashboard
op term          # founder CLI               op ps         # what's running
op logs <svc>    # tail one service          op test       # run the backend suite
op jugaad status # broker token health       op help       # the full menu
```

---

## 9. Where to go next

- **Onboarding for developers:** [ONBOARDING.md](../ONBOARDING.md) — setup, build,
  test, and how the project is steered (the "Four Brains" + FLOW).
- **The rules that can't be broken:** [docs/BOUNDARIES.md](BOUNDARIES.md) — especially
  B-AI-1 (descriptive-only) and the tier-gating rules.
- **What's planned:** [docs/PLAYBOOK.md](PLAYBOOK.md) — the P5 local-run-path steps
  (P5.1–P5.4) that finish the dashboard login experience described above.

> **Compliance reminder.** OptionPulse reports observed market data only and does not
> constitute investment advice. Nothing in the product or this tutorial is a
> recommendation to buy, sell, or hold any security.
