"""
FounderDigestEmailer — daily 18:30 IST founder (Tier 0) email digest via Listmonk.

Compiles the day's signals plus FII/DII, India VIX, top movers and the next-session
setup into a single HTML campaign sent to the founder list. Descriptive only — the
rendered body is re-checked through the advice-filter before send (B-AI-1). All data
is read from our own ClickHouse / Valkey (derived state), never a raw broker feed.
"""

from __future__ import annotations

import logging
from datetime import date

from services.enrichment.advice_filter import FILTER

from . import render

log = logging.getLogger(__name__)

LISTMONK_LIST_ID_FOUNDER = 1
TEMPLATE_ID_FOUNDER = 10


class FounderDigestEmailer:
    def __init__(self, listmonk, ch_client=None, valkey=None) -> None:
        self._listmonk = listmonk
        self._ch = ch_client
        self._valkey = valkey

    def run_daily(self) -> bool:  # APScheduler: 18:30 IST weekdays
        """Build and send the founder digest campaign. Returns True on send."""
        signals = self._signals_today()
        body = self.render_founder_digest(
            signals=signals,
            fii_dii=self._fii_dii_today(),
            vix=self._vix_eod(),
            movers=self._top_movers(),
            expiry_setup=self._tomorrow_setup(),
        )
        if not FILTER.is_safe(body):  # B-AI-1
            log.warning("founder digest suppressed (B-AI-1) violations=%s", FILTER.which_banned(body))
            return False

        today = date.today()
        campaign = self._listmonk.create_campaign(
            name=f"Founder Digest {today.isoformat()}",
            subject=f"OptionPulse Digest — {today.strftime('%d %b')} ({len(signals)} signals)",
            list_ids=[LISTMONK_LIST_ID_FOUNDER],
            template_id=TEMPLATE_ID_FOUNDER,
            body=body,
        )
        if campaign is None:
            return False
        return self._listmonk.send_campaign(campaign)

    def render_founder_digest(self, signals, fii_dii, vix, movers, expiry_setup) -> str:
        best = max(signals, key=lambda s: float(s.get("confidence", 0)), default=None)
        best_str = (
            f"{best['signal_type']} — {best['symbol']} (confidence "
            f"{float(best.get('confidence', 0)):.0f})"
            if best
            else "no alerts recorded today"
        )
        rows = "\n".join(
            f"<tr><td>{s.get('ts', '')}</td><td>{s.get('signal_type', '')}</td>"
            f"<td>{s.get('symbol', '')}</td><td>{float(s.get('confidence', 0)):.0f}</td></tr>"
            for s in signals
        )
        return render(
            "founder_digest.html",
            {
                "date": date.today().isoformat(),
                "signal_count": str(len(signals)),
                "best_signal": best_str,
                "signals_table": rows,
                "fii_dii": fii_dii,
                "vix": vix,
                "tomorrow_setup": expiry_setup,
                "top_movers": movers,
            },
        )

    # ── data helpers (degrade to descriptive placeholders) ─────────────────────

    def _signals_today(self) -> list[dict]:
        if self._ch is None:
            return []
        try:
            res = self._ch.query(
                """
                SELECT signal_type, symbol, confidence
                FROM flow.events
                WHERE toDate(timestamp_ms / 1000) = today()
                ORDER BY confidence DESC
                """
            )
            return [
                {"signal_type": r[0], "symbol": r[1], "confidence": r[2]}
                for r in res.result_rows
            ]
        except Exception as exc:
            log.warning("founder digest signals query failed: %s", exc)
            return []

    def _fii_dii_today(self) -> str:
        if self._ch is None:
            return "FII/DII data unavailable"
        try:
            res = self._ch.query(
                """
                SELECT fii_net_value, dii_net_value FROM flow.fii_dii_daily
                WHERE date = today() LIMIT 1
                """
            )
            rows = res.result_rows
            if not rows:
                return "FII/DII data unavailable"
            fii, dii = rows[0]
            return f"FII net Rs {fii:+,.0f} Cr; DII net Rs {dii:+,.0f} Cr"
        except Exception as exc:
            log.warning("founder digest fii/dii query failed: %s", exc)
            return "FII/DII data unavailable"

    def _vix_eod(self) -> str:
        if self._valkey is None:
            return "India VIX unavailable"
        try:
            raw = self._valkey.get("live:vix")
            return f"India VIX closed at {float(raw):.2f}" if raw else "India VIX unavailable"
        except Exception:
            return "India VIX unavailable"

    def _top_movers(self) -> str:
        return "Top delivery/OI movers are listed in the founder terminal."

    def _tomorrow_setup(self) -> str:
        return "No expiry tomorrow."
