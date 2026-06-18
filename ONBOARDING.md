# OptionPulse — New Joinee Setup Guide

A no-jargon, copy-paste guide to get the project running on your machine, build it,
test it, drive it, and (when needed) shrink it down to zip-and-send.

If you only read one thing: **everything backend runs in Docker, and `op` is the
one shortcut that wraps every command in this guide.** Run `op` (or `op help`)
to see the whole menu in your terminal.

```bash
op            # pretty command menu
op up         # boot the whole stack
op test       # run the backend suite (same as CI)
op web        # start the frontend dev server
```

> **Just want to *use* the product (founder or client), not develop it?** See the
> end-to-end walkthrough in [docs/TUTORIAL.md](docs/TUTORIAL.md) — zero → running,
> founder login, dashboard tour, the `op term` CLI, and troubleshooting.

---

## 0. The 30-second mental model (read this once)

OptionPulse is an **Indian F&O (futures & options) intelligence product** — built
primarily for the solo founder, sold as a subscription to the public. It ingests
NSE/BSE options/futures data, classifies it into **25 signal types**, adds an
AI-written narrative, and ships alerts via Telegram, email, a CLI terminal, and
(now) a web dashboard. **We do not trade and we do not give advice.**

Two rules you must internalize before touching anything (the full list is in
`CLAUDE.md` → *Hard guardrails*):

- **Descriptive, never directive (B-AI-1).** AI narratives describe what *happened* —
  never "bullish/bearish/buy/target/should." This is a legal SEBI requirement and a
  deterministic filter (Python + the web copy gate) enforces it in CI.
- **Stage specific files only.** No `git add .`, no `--no-verify`, no force-push.

The project is steered by **four docs** (the "Four Brains"). You talk to **FLOW**;
it does the rest:

| Brain | File | What it answers |
|---|---|---|
| **FLOW** | `docs/FLOW.md` | *when / what's next* — the one file you talk to |
| **CONTROLLER** | `docs/CONTROLLER.md` | *consistency* — keeps docs in sync |
| **BOUNDARIES** | `docs/BOUNDARIES.md` | *limits* — the enforceable rules |
| **PLAYBOOK** | `docs/PLAYBOOK.md` | *concrete steps* — what `FLOW: next` runs |

See Section 9 for how to drive FLOW.

---

## 1. What you need installed first (prerequisites)

Install these once. That's it.

| Tool | Why | Check it works |
|---|---|---|
| **Docker Desktop** | Runs every backend service (DB, queues, app) in containers | `docker --version` |
| **Docker Compose** | Starts all services together (ships with Docker Desktop) | `docker compose version` |
| **Git** | Pull and push code | `git --version` |
| **Node 20** | Frontend dev (`web/` — Next.js 16) | `node --version` |
| **Python 3.12** | Only if you run Python tests *outside* Docker | `python3 --version` |
| **Rust (rustup)** | Only if you build the classifier *outside* Docker | `cargo --version` |

> You can do most backend work with **just Docker + Git**. Node is needed for the
> frontend. Python and Rust are only needed if you want to run a single service or
> its tests directly on your laptop instead of inside a container.

Optional but handy:
- **make** — short aliases (`make up`, `make down`, `make logs`) that `op` also covers.

---

## 2. First-time setup (5 minutes)

```bash
# 1. Get the code
git clone <repo-url>
cd Dev

# 2. Create your environment file from the template
cp .env.example .env

# 3. Open .env and fill in what you have (see Section 3).
#    For a basic local run you can leave most of it as-is.

# 4. Put the `op` shortcut on your PATH (one time — lets you type `op` anywhere)
ln -sf "$PWD/op" ~/.local/bin/op     # ~/.local/bin is already on PATH
hash -r                              # refresh the current shell's command lookup

# 5. Start everything
op up                     # = docker compose up -d  (or: make up)
```

> **About `op`:** it's the project's command shortcut (a script at the repo root).
> After the symlink above you can type **`op`** from any directory — no `./` needed.
> Run `op` (or `op help`) for the full menu. It's a symlink, so it always points at
> the latest version in the repo. If `op` isn't found right after `git pull`, open a
> new terminal (or run `hash -r`). Prefer not to touch PATH? Just run `./op …` from
> the repo root instead — everything below works the same either way.

All services (Postgres, ClickHouse, Valkey, the app services) come up together.
Nothing paid is required for local dev — EOD market data (NSE Bhavcopy) works with
no API key at all.

```bash
op ps                     # what's running       (docker compose ps)
op logs                   # live logs, Ctrl-C to stop
op logs ingestion         # logs for one service
op down                   # stop everything
op reset                  # WIPE db volumes and start fresh
```

---

## 3. Environment file (`.env`) — what to fill in

`.env` holds infra settings and the **US bonus** data vendors. **Never commit it** —
it's already git-ignored. The template `.env.example` lists every available setting;
copy it and fill in only what you need.

> **India-first, two credential homes.** OptionPulse is an **Indian** product first.
> The **live Indian stack** (Kite + 6-broker failover, NSE/BSE, Razorpay, delivery)
> reads its secrets from the **secret manager** at `/run/secrets/<name>` — *not* from
> `.env` (B-SEC-1). `.env` holds infra + the **optional US bonus** vendors (Polygon,
> Tradier, Alpaca, Stripe…), which add extra global context but aren't required. Full
> step-by-step for every key (both homes) is in your local **`API_KEYS_SETUP.local.md`**.

**For a basic local run, you can start with almost nothing filled in.** The defaults
already point services at each other inside Docker.

```bash
# ── Infrastructure (already has working defaults for local Docker) ──
POSTGRES_USER=optionpulse
POSTGRES_PASSWORD=change_me      # change for anything beyond local
POSTGRES_DB=optionpulse
CLICKHOUSE_URL=http://clickhouse:8123
VALKEY_PASSWORD=change_me

# ── Live market data (OPTIONAL for dev) ──
# Leave blank to run on free EOD data. Fill in only when you need a live feed.
KITE_API_KEY=                    # Zerodha — the primary live feed
KITE_API_SECRET=
KITE_ACCESS_TOKEN=

# ── AI narrative engine ──
AI_MODE=ollama                   # 'stub' = no AI (simplest for dev)
OLLAMA_BASE_URL=http://localhost:11434

# ── Delivery (OPTIONAL — only if testing alerts) ──
TELEGRAM_BOT_TOKEN=
LISTMONK_URL=

# ── Billing (OPTIONAL — only if testing payments) ──
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
```

**Rule of thumb:**
- Just want it to boot and explore? → `cp .env.example .env`, set `AI_MODE=stub`, run.
- Need a live data feed? → add your `KITE_*` keys.
- Testing alerts or billing? → add the matching keys above.

> Secrets come from your `.env` (or a secret manager in production) — never hardcode
> them, and never paste them into chat or commits (B-SEC-1).

---

## 4. Build

Most builds happen automatically inside Docker. By hand:

```bash
op build                  # build all images   (docker compose build)
op build ingestion        # build one service

# The Rust classifier directly (only if you have Rust installed):
cd services/classifier
cargo build                 # debug build
cargo build --release       # optimized build
```

---

## 5. Test  ⚠️ important: there is **no** `docker-compose.test.yml`

Tests run **per service, directly with pytest / cargo / vitest** — exactly as CI
does in `.gitea/workflows/`. The easiest path is `op`, which mirrors CI 1:1.

```bash
op test                   # full backend suite: all Python pytest + cargo test
op test:py                # all Python suites only
op test:rust              # cargo test (classifier) only
op test:web               # frontend vitest (incl. the B-AI-1 copy gate)

# One area at a time:
op test ingestion         # ingestion adapters
op test delivery          # delivery / alert routing + advice filter
op test billing           # billing
op test auth              # auth / tier gating
op test reports           # PDF report generation (FE2)
op test db                # DB migrations (needs DB containers up: op up)
```

Under the hood these are the literal CI commands, if you prefer to run them raw
(needs Python 3.12 + test deps locally):

```bash
python3 -m pip install pytest pytest-asyncio pandas aiohttp tenacity \
  apscheduler pyyaml rich click httpx requests

python3 -m pytest tests/ingestion/ -v -q
python3 -m pytest tests/ -k delivery -q --ignore=tests/ingestion
python3 -m pytest tests/ -k billing  -q --ignore=tests/ingestion
python3 -m pytest tests/ -k auth     -q --ignore=tests/ingestion
python3 -m pytest tests/db/ -v

cd services/classifier && cargo test && cargo clippy -- -D warnings
```

Lint everything at once (ruff + clippy + eslint):

```bash
op lint
```

> Tip: run `op test` before pushing. It's the same set CI runs, so green locally
> ≈ green in CI. A `push-preflight` hook will also block a push with failing doc
> invariants.

---

## 6. Frontend (`web/`) — Next.js 16 dashboard

The web app lives in `web/` (Next.js 16 App Router + React 19 + TypeScript 5,
ESLint 9 flat config, vitest). It has its **own** CI workflow
(`.gitea/workflows/frontend.yml`) scoped to `web/`.

```bash
op web:install            # npm ci (first time / after dependency changes)
op web                    # dev server (npm run dev) → http://localhost:3000
op web:build              # production build (next build)
op test:web               # vitest unit tests + the B-AI-1 browser copy gate
```

Notes:
- The frontend talks to the backend via a BFF — **no client-side secrets** (B-SEC-1).
- `web/lib/advice_copy_check.ts` is the browser-side descriptive-only gate; it must
  stay green or `op test:web` (and CI) fail.

---

## 7. Founder terminal (live CLI)

The founder "god-mode" terminal renders the OI heatmap and live signal feed in your
console:

```bash
op term                   # default symbol NIFTY
op term BANKNIFTY         # pick a primary symbol

# raw equivalent:
python3 -m services.terminal --symbol NIFTY --signals 20
```

---

## 8. CI / the runner

Docker-based CI on **Gitea Actions** — **not** GitHub Actions. There is no
`.github/workflows/`. Pipelines live in `.gitea/workflows/`:

- `ci.yml` — doc invariants, docker-compose validity, ruff lint, `cargo clippy` +
  `cargo test`, pytest per service (ingestion, delivery, billing, auth, reports, db).
- `advice-filter.yml` — the **advice-filter gate**: fails the build if any AI
  narrative sounds like financial advice (legal/SEBI requirement).
- `frontend.yml` — `npm ci` → lint → typecheck → `next build` → vitest, scoped to `web/`.

CI triggers automatically on every push and PR; you don't run it by hand. To bring
up the local CI stack:

```bash
docker compose up -d gitea act-runner
docker logs optionpulse-act-runner-1 --tail 50    # see what the runner is doing
```

> Heads up: the runner processes one job at a time, so a new push can sit **queued**
> behind the previous run. Queued ≠ stuck — check the runner logs to tell them apart.

---

## 9. Driving the project with FLOW (Claude Code)

Day-to-day work is steered through a Claude Code session, not by editing the
PLAYBOOK by hand. The most-used moves:

| You type (to the agent) | What happens |
|---|---|
| `FLOW: status` | Where the project is right now |
| `FLOW: next` | Do the next PLAYBOOK step (one commit per step) |
| `/doctor` | Doc-drift check (INV-1..INV-12) — also `op doctor` |
| `/sync` | Sync child docs via the CONTROLLER |
| `/compliance` | SEBI / advice-filter audit |
| `/adr <title>` | Record an Architecture Decision |
| `/problem <Sev> <desc>` | Log a blocker in `PROBLEM_LOG.md` |

`op flow` prints this list any time. ADRs are **immutable** (supersede, never edit);
a change that alters scope/decision/feature/release must sync the docs the CONTROLLER
matrix names.

---

## 10. Shrink the project to zip-and-send

The folder gets big because of **build artifacts** — mainly the Rust classifier's
`target/` (>1 GB) and `web/node_modules`. These are 100% regenerated, so it's safe to
strip them before compressing. One command does it all:

```bash
op zip                    # cleans caches/artifacts, then writes ../OptionPulse.zip
```

What `op zip` excludes: `.git`, `services/classifier/target/`, `node_modules`,
`.next`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, and **secrets** (`.env`,
`.env.bak`). This drops the zip from well over a gigabyte to a few megabytes. The
receiver runs the **First-time setup** (Section 2) and rebuilds.

To just clean without zipping:

```bash
op clean                  # rm rust target + python/pytest/ruff caches
```

---

## 11. Quick reference (cheat sheet)

| I want to... | `op` | raw command |
|---|---|---|
| See every command | `op` | — |
| Start everything | `op up` | `docker compose up -d` |
| Stop everything | `op down` | `docker compose down` |
| See running services | `op ps` | `docker compose ps` |
| Tail logs | `op logs [svc]` | `docker compose logs -f` |
| Fresh DB (wipe data) | `op reset` | `docker compose down -v && up -d` |
| Build images | `op build` | `docker compose build` |
| Build classifier | — | `cd services/classifier && cargo build` |
| Full backend test suite | `op test` | per-service pytest + `cargo test` |
| One test area | `op test billing` | `pytest tests/ -k billing ...` |
| Rust tests | `op test:rust` | `cd services/classifier && cargo test` |
| Frontend dev server | `op web` | `cd web && npm run dev` |
| Frontend tests | `op test:web` | `cd web && npm test` |
| Lint everything | `op lint` | ruff + clippy + eslint |
| Founder terminal | `op term` | `python3 -m services.terminal` |
| Doc-drift check | `op doctor` | `python3 .claude/hooks/docs-sync.py` |
| Bring up CI runner | — | `docker compose up -d gitea act-runner` |
| Shrink before zipping | `op zip` | see Section 10 |

---

### Where to look next
- `README.md` — full architecture and feature overview
- `CLAUDE.md` — project operating rules and the full hard-guardrail list
- `docs/FLOW.md` — current phase and what's being built next
- `docs/BOUNDARIES.md` — the enforceable constitution (B-AI-1, B-SEC-1, …)
- `.env.example` — every available environment setting, with comments
