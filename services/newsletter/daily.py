"""
Flow-of-the-day newsletter — daily orchestrator.

Run after market close (suggested cron: 0 17 * * 1-5  i.e. 17:00 ET Mon-Fri):
  python -m services.newsletter.daily

Environment variables consumed (see .env.example):
  WATCHLIST              — comma-separated tickers (default: SPY,QQQ,AAPL,...)
  DATA_VENDOR            — market data provider (default: free_stack)
  NEWSLETTER_LIST_ID     — Listmonk list ID to send to (default: 1)
  LISTMONK_BASE_URL      — Listmonk URL (default: http://listmonk:9000)
  LISTMONK_ADMIN_USER    — Listmonk admin username
  LISTMONK_ADMIN_PASSWORD— Listmonk admin password

Data source:
  Options chains   → FreeStackProvider via get_provider() (15-min delayed, Layer 2)
  Dark pool prints → IBKR TWS if connected, else replay simulation
  Enrichment       → CBOE, FRED, Alpha Vantage, earnings calendar (all free)

B-AI-1: no advisory language is generated at this stage.
The formatter uses deterministic templates only (LLM narrative wired in P2/S2.2).
"""

from __future__ import annotations

import asyncio
import logging
import os
from collections import defaultdict
from datetime import date, datetime, timezone

from services.ingestion.market_data.models import DarkPoolPrint, OptionChain
from services.ingestion.market_data.registry import get_provider

from .formatter import render_html, render_quiet_session, render_text
from .listmonk_client import ListmonkClient
from .models import DarkPoolContext
from .scorer import select_flow_of_day

log = logging.getLogger(__name__)

_DEFAULT_WATCHLIST = "SPY,QQQ,AAPL,MSFT,NVDA,AMZN,META,GOOGL,TSLA,AMD"
_POLYGON_FREE_SLEEP = 13.0   # 13 s between calls → stays under 5 req/min on free tier


def _watchlist() -> list[str]:
    raw = os.getenv("WATCHLIST", _DEFAULT_WATCHLIST)
    return [t.strip().upper() for t in raw.split(",") if t.strip()]


def _list_ids() -> list[int]:
    raw = os.getenv("NEWSLETTER_LIST_ID", "1")
    return [int(x.strip()) for x in raw.split(",") if x.strip()]


# ── Dark-pool snapshot ────────────────────────────────────────────────────────

async def _collect_dark_pool(
    provider,
    tickers: list[str],
    max_prints: int = 200,
) -> dict[str, DarkPoolContext]:
    """
    Collect dark-pool prints for the session (bounded by max_prints).
    Returns a per-ticker summary.
    """
    ticker_set = set(tickers)
    counts: dict[str, int] = defaultdict(int)
    notionals: dict[str, float] = defaultdict(float)
    simulated: dict[str, bool] = {}
    collected = 0

    try:
        async for print_ in await provider.dark_pool_stream():
            if print_.underlying not in ticker_set:
                continue
            counts[print_.underlying] += 1
            notionals[print_.underlying] += print_.price * print_.size
            simulated[print_.underlying] = print_.is_simulated
            collected += 1
            if collected >= max_prints:
                break
    except Exception as exc:
        log.warning("daily: dark_pool_stream error (%s) — skipping dark pool context", exc)

    return {
        ticker: DarkPoolContext(
            total_prints=counts[ticker],
            total_notional=notionals[ticker],
            is_simulated=simulated.get(ticker, True),
        )
        for ticker in tickers
        if counts[ticker] > 0
    }


# ── Option chain fetch ────────────────────────────────────────────────────────

async def _fetch_chains(
    provider,
    tickers: list[str],
) -> dict[str, OptionChain]:
    """
    Fetch option chains for all tickers, rate-limiting on the free stack.
    Skips tickers that error and logs a warning.
    """
    chains: dict[str, OptionChain] = {}
    is_free = getattr(provider, "vendor_name", "") == "free_stack"

    for i, ticker in enumerate(tickers):
        if is_free and i > 0:
            await asyncio.sleep(_POLYGON_FREE_SLEEP)
        try:
            chain = await provider.option_chain(ticker)
            if chain.quotes:
                chains[ticker] = chain
                log.info("daily: chain fetched %s — %d quotes", ticker, len(chain.quotes))
            else:
                log.warning("daily: empty chain for %s — skipping", ticker)
        except Exception as exc:
            log.warning("daily: option_chain(%s) failed (%s) — skipping", ticker, exc)

    return chains


# ── Enrichment fetch ──────────────────────────────────────────────────────────

async def _fetch_enrichment(provider, tickers: list[str], today: date) -> tuple[
    dict[str, float | None],   # iv_percentiles
    dict[str, int | None],     # earnings_lookup (days)
    float | None,              # put_call_ratio
    float | None,              # vix
]:
    # IV percentiles — one per ticker (may re-use cached chain)
    iv_percentiles: dict[str, float | None] = {}
    for ticker in tickers:
        try:
            iv_percentiles[ticker] = await provider.iv_percentile(ticker)
        except Exception:
            iv_percentiles[ticker] = None

    # Earnings calendar
    earnings_lookup: dict[str, int | None] = {t: None for t in tickers}
    try:
        events = await provider.earnings_calendar(lookahead_days=14)
        for ev in events:
            if ev.ticker in earnings_lookup:
                days = (ev.report_date - today).days
                prev = earnings_lookup[ev.ticker]
                if prev is None or abs(days) < abs(prev):
                    earnings_lookup[ev.ticker] = days
    except Exception as exc:
        log.warning("daily: earnings_calendar failed (%s)", exc)

    # Put/call ratio + VIX
    put_call_ratio: float | None = None
    vix: float | None = None
    try:
        pcr = await provider.put_call_ratio()
        if pcr is not None:
            put_call_ratio = pcr.equity_ratio
    except Exception as exc:
        log.warning("daily: put_call_ratio failed (%s)", exc)

    try:
        macro = await provider.macro_snapshot()
        if macro is not None:
            vix = macro.vix_close
    except Exception as exc:
        log.warning("daily: macro_snapshot failed (%s)", exc)

    return iv_percentiles, earnings_lookup, put_call_ratio, vix


# ── Main ──────────────────────────────────────────────────────────────────────

async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    )

    today = datetime.now(tz=timezone.utc).date()
    tickers = _watchlist()
    list_ids = _list_ids()

    log.info("daily: session=%s tickers=%d lists=%s", today, len(tickers), list_ids)

    provider = get_provider()

    # Fetch data concurrently where possible
    chains_task = asyncio.create_task(_fetch_chains(provider, tickers))
    dp_task = asyncio.create_task(_collect_dark_pool(provider, tickers))

    chains = await chains_task
    dark_pool_summary = await dp_task

    if not chains:
        log.error("daily: no option chains fetched — aborting")
        return

    iv_percentiles, earnings_lookup, put_call_ratio, vix = await _fetch_enrichment(
        provider, list(chains.keys()), today
    )

    fod = select_flow_of_day(
        chains=chains,
        iv_percentiles=iv_percentiles,
        earnings_lookup=earnings_lookup,
        dark_pool_summary=dark_pool_summary,
        put_call_ratio=put_call_ratio,
        vix=vix,
        today=today,
    )

    listmonk = ListmonkClient()

    if fod is None:
        log.info("daily: quiet session — sending fallback email")
        subject, html_body, text_body = render_quiet_session(today)
    else:
        e = fod.event
        subject = (
            f"OptionPulse: Notable {e.right.value.capitalize()} Activity in "
            f"{e.ticker} — {today.strftime('%b %d')}"
        )
        html_body = render_html(fod)
        text_body = render_text(fod)

    campaign_name = f"Flow of the Day — {today}"
    try:
        campaign_id = await listmonk.create_and_send(
            name=campaign_name,
            subject=subject,
            html_body=html_body,
            text_body=text_body,
            list_ids=list_ids,
        )
        log.info("daily: campaign %d sent for %s", campaign_id, today)
    except Exception as exc:
        log.error("daily: listmonk delivery failed (%s) — email not sent", exc)


if __name__ == "__main__":
    asyncio.run(main())
