"""
PreMarketSetupGenerator — the founder's 08:00 IST pre-market brief (P2.2).

An APScheduler job fires at 07:45 IST on weekdays; the generator fans out to
SGX Nifty, overnight Asia indices, the previous day's max-pain/FII/PCR/VIX
summary, overnight corporate announcements, and the ET Now morning-show
transcript, then compiles a single deterministic brief (no LLM) and delivers it
to the founder's WhatsApp (short form) + Telegram (full form) before the open.

The brief is strictly descriptive — observed overnight prices, gaps, and prior
levels only. It carries no prediction or recommendation and uses no directional
vocabulary ("gap up/down" is a factual price relationship, not advice), so the
compiled text passes the advice-filter (B-AI-1/B-AI-3). It is founder-only
(Tier 0). Network reads stay inside the fetch_* methods so the compile + deliver
path is pure and unit-testable; every fetch degrades to a neutral default rather
than blocking the brief (B-AI-2 in spirit).
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime

try:
    from zoneinfo import ZoneInfo  # type: ignore[import]
except ImportError:  # pragma: no cover - py<3.9 fallback
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore[import,no-redef]
    except ImportError:
        ZoneInfo = None  # type: ignore[assignment]

log = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata") if ZoneInfo else None

WHATSAPP_MAX_CHARS = 160
GAP_THRESHOLD_PTS = 50.0  # |SGX − prev close| beyond this is a gap, else flat


def _now_ist() -> datetime:
    return datetime.now(IST) if IST else datetime.utcnow()


class PreMarketSetupGenerator:
    """Compiles and delivers the founder's pre-market brief at 08:00 IST."""

    # Cron spec for the 07:45 IST weekday run (output reaches the founder by
    # 08:00). Exposed as data so it can be asserted without importing APScheduler.
    CRON = {"hour": 7, "minute": 45, "day_of_week": "mon-fri"}

    def __init__(
        self,
        nse_adapter: object = None,
        youtube_adapter: object = None,
        ch_client: object = None,
        valkey: object = None,
        whatsapp_sender: object = None,
        telegram_bot: object = None,
    ) -> None:
        self._nse = nse_adapter
        self._youtube = youtube_adapter
        self._ch = ch_client
        self._valkey = valkey
        self._whatsapp = whatsapp_sender
        self._telegram = telegram_bot

    # ── Scheduling ───────────────────────────────────────────────────────────

    def setup_schedule(self, scheduler: object) -> object:
        """Register run() at 07:45 IST Mon-Fri on an APScheduler instance."""
        from apscheduler.triggers.cron import CronTrigger  # type: ignore[import]

        scheduler.add_job(  # type: ignore[union-attr]
            self.run,
            trigger=CronTrigger(timezone=IST, **self.CRON),
            id="premarket_setup",
        )
        return scheduler

    # ── Orchestration ────────────────────────────────────────────────────────

    async def run(self) -> None:
        """07:45 IST weekday job: gather → compile → deliver before the open."""
        sgx, asia, prev, announcements, transcript = await asyncio.gather(
            self.fetch_sgx_nifty(),
            self.fetch_overnight_asia_markets(),
            self.fetch_prev_day_summary(),
            self.fetch_overnight_announcements(),
            self.fetch_et_now_morning_transcript(),
            return_exceptions=True,
        )
        setup = self.compile_setup_report(
            self._ok(sgx, {}),
            self._ok(asia, {}),
            self._ok(prev, {}),
            self._ok(announcements, []),
            self._ok(transcript, ""),
        )
        self.deliver_setup(setup)

    @staticmethod
    def _ok(result, default):
        """A gather slot's value, or the neutral default if it raised."""
        return default if isinstance(result, Exception) else result

    # ── Pure helpers (unit-tested directly) ──────────────────────────────────

    @staticmethod
    def compute_gap(sgx_price: float, prev_close: float) -> tuple[float, str]:
        """Expected open gap in points and its factual type (gap_up/gap_down/flat)."""
        gap = float(sgx_price) - float(prev_close)
        if gap > GAP_THRESHOLD_PTS:
            return gap, "gap_up"
        if gap < -GAP_THRESHOLD_PTS:
            return gap, "gap_down"
        return gap, "flat"

    @staticmethod
    def asia_descriptor(nikkei: float, hangseng: float, kospi: float) -> str:
        """Neutral, non-directional summary of the three overnight indices."""
        ups = sum(1 for x in (nikkei, hangseng, kospi) if x > 0)
        downs = sum(1 for x in (nikkei, hangseng, kospi) if x < 0)
        if ups == 3:
            return "all higher"
        if downs == 3:
            return "all lower"
        return "mixed"

    def compile_setup_report(
        self,
        sgx: dict,
        asia: dict,
        prev: dict,
        announcements: list,
        transcript: str,
    ) -> str:
        """Deterministic brief containing all seven required context fields."""
        now = _now_ist()
        gap_pts = sgx.get("expected_gap_points", 0.0)
        gap_type = sgx.get("gap_type", "flat")
        ann_count = len(announcements)
        top_ann = announcements[0] if announcements else "none"
        top_ticker = self._top_ticker(transcript)
        lines = [
            f"PRE-MARKET SETUP {now:%Y-%m-%d %a}",
            f"SGX Nifty: {sgx.get('sgx_price', 0):.0f} "
            f"({gap_pts:+.0f} pts {gap_type})",
            f"Asia: Nikkei {asia.get('nikkei_pct', 0):+.1f}% | "
            f"HangSeng {asia.get('hangseng_pct', 0):+.1f}% | "
            f"KOSPI {asia.get('kospi_pct', 0):+.1f}% "
            f"({asia.get('overall_asia', 'mixed')})",
            f"Prev Close: Max Pain {prev.get('prev_max_pain', 0):.0f} | "
            f"FII {prev.get('prev_fii_net', 0):+,.0f}Cr | "
            f"PCR {prev.get('prev_pcr', 0):.2f} | "
            f"VIX {prev.get('prev_vix', 0):.1f}",
            f"OI Walls: {prev.get('ce_wall', 0):.0f}CE "
            f"({prev.get('ce_wall_oi', 0):.0f}L OI) | "
            f"{prev.get('pe_wall', 0):.0f}PE "
            f"({prev.get('pe_wall_oi', 0):.0f}L OI)",
            f"Announcements: {ann_count} overnight — {top_ann}",
            f"ET Now: {top_ticker}",
        ]
        return "\n".join(lines)

    def whatsapp_brief(self, setup_text: str) -> str:
        """The ≤160-char WhatsApp form: header + first data line, truncated."""
        head = " · ".join(setup_text.splitlines()[:2])
        if len(head) > WHATSAPP_MAX_CHARS:
            head = head[: WHATSAPP_MAX_CHARS - 3] + "..."
        return head

    @staticmethod
    def _top_ticker(transcript: str) -> str:
        """First ticker-like token in the transcript, or a neutral placeholder."""
        if not transcript:
            return "no morning show yet"
        import re

        m = re.search(r"\b[A-Z]{3,}\b", transcript)
        return f"{m.group(0)} mentioned" if m else "no ticker mentioned"

    # ── Delivery ─────────────────────────────────────────────────────────────

    def deliver_setup(self, setup_text: str) -> None:
        """WhatsApp short form + Telegram full form + ClickHouse archival."""
        short = self.whatsapp_brief(setup_text)
        if self._whatsapp is not None:
            try:
                self._whatsapp.send(short)  # type: ignore[union-attr]
            except Exception as exc:
                log.warning("premarket whatsapp send failed: %s", exc)
        if self._telegram is not None and hasattr(self._telegram, "send_message"):
            try:
                self._telegram.send_message(setup_text)  # type: ignore[union-attr]
            except Exception as exc:
                log.warning("premarket telegram send failed: %s", exc)
        self._archive(setup_text)

    def _archive(self, setup_text: str) -> None:
        if self._ch is None:
            return
        try:
            self._ch.insert(  # type: ignore[union-attr]
                "flow.alternative_data",
                [[
                    str(_now_ist().date()),
                    "PREMARKET_SETUP",
                    "brief",
                    0.0,
                    json.dumps({"text": setup_text}),
                ]],
            )
        except Exception as exc:
            log.warning("premarket archive insert failed: %s", exc)

    # ── Network fetches (isolated, best-effort) ──────────────────────────────

    async def fetch_sgx_nifty(self) -> dict:
        """SGX Nifty quote + expected open gap vs the prior NIFTY close."""
        raw = await self._http_json("sgx_nifty")
        sgx_price = float(raw.get("sgx_price", 0.0))
        prev_close = float(raw.get("nifty_last_close", 0.0))
        gap_pts, gap_type = self.compute_gap(sgx_price, prev_close)
        return {
            "sgx_price": sgx_price,
            "nifty_last_close": prev_close,
            "expected_gap_points": gap_pts,
            "gap_type": gap_type,
        }

    async def fetch_overnight_asia_markets(self) -> dict:
        raw = await self._http_json("asia")
        nikkei = float(raw.get("nikkei_pct", 0.0))
        hangseng = float(raw.get("hangseng_pct", 0.0))
        kospi = float(raw.get("kospi_pct", 0.0))
        return {
            "nikkei_pct": nikkei,
            "hangseng_pct": hangseng,
            "kospi_pct": kospi,
            "overall_asia": self.asia_descriptor(nikkei, hangseng, kospi),
        }

    async def fetch_prev_day_summary(self) -> dict:
        """Yesterday's max pain / FII / PCR / VIX / OI walls from our own stores."""
        out = {
            "prev_max_pain": 0.0,
            "prev_fii_net": 0.0,
            "prev_pcr": 0.0,
            "prev_vix": 0.0,
            "ce_wall": 0.0,
            "ce_wall_oi": 0.0,
            "pe_wall": 0.0,
            "pe_wall_oi": 0.0,
        }
        mp = self._ch_scalar(
            """
            SELECT max_pain_strike FROM flow.max_pain_history
            WHERE symbol = 'NIFTY' ORDER BY snapshot_time DESC LIMIT 1
            """
        )
        if mp is not None:
            out["prev_max_pain"] = float(mp)
        fii = self._ch_scalar(
            """
            SELECT fii_net_value FROM flow.fii_dii_daily
            ORDER BY date DESC LIMIT 1
            """
        )
        if fii is not None:
            out["prev_fii_net"] = float(fii)
        if self._valkey is not None:
            try:
                pcr = self._valkey.get("live:pcr:NIFTY")  # type: ignore[union-attr]
                vix = self._valkey.get("live:vix")  # type: ignore[union-attr]
                out["prev_pcr"] = float(pcr) if pcr is not None else 0.0
                out["prev_vix"] = float(vix) if vix is not None else 0.0
            except Exception as exc:
                log.warning("premarket valkey read failed: %s", exc)
        return out

    async def fetch_overnight_announcements(self) -> list:
        raw = await self._http_json("announcements")
        items = raw.get("announcements", []) if isinstance(raw, dict) else []
        return [str(x) for x in items]

    async def fetch_et_now_morning_transcript(self) -> str:
        if self._youtube is None:
            return ""
        try:
            return await self._youtube.morning_transcript()  # type: ignore[union-attr]
        except Exception as exc:
            log.warning("premarket ET Now transcript fetch failed: %s", exc)
            return ""

    async def _http_json(self, what: str) -> dict:
        """Single seam for external HTTP fetches; overridden/mocked in tests."""
        if self._nse is None:
            return {}
        try:
            return await self._nse.premarket_fetch(what)  # type: ignore[union-attr]
        except Exception as exc:
            log.warning("premarket fetch %s failed: %s", what, exc)
            return {}

    # ── ClickHouse helper ────────────────────────────────────────────────────

    def _ch_scalar(self, sql: str):
        if self._ch is None:
            return None
        try:
            res = self._ch.query(sql)  # type: ignore[union-attr]
            rows = res.result_rows
            return rows[0][0] if rows and rows[0] else None
        except Exception as exc:
            log.warning("premarket clickhouse query failed: %s", exc)
            return None
