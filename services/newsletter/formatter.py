"""
Email formatter for the flow-of-the-day newsletter.

─── B-AI-1 COMPLIANCE ────────────────────────────────────────────────────────
All language is strictly DESCRIPTIVE.  No LLM is used at this stage (P2/S2.2).

FORBIDDEN words / phrases (auto-caught by the advice-filter in CI):
  bullish  bearish  smart money  target  should  predicts  suggests
  positioned for  expect  likely  buy  sell  recommend  outlook

ALLOWED language:
  observed  recorded  reported  came in at  was noted  reflects  shows
  is scheduled  is estimated  data indicates  activity included
──────────────────────────────────────────────────────────────────────────────

Output: (html: str, text: str) — both suitable for a Listmonk campaign body.
The HTML uses inline styles only (email-client compatibility).
Listmonk template variables ({{ .UnsubscribeURL }}) are preserved verbatim.
"""

from __future__ import annotations

from datetime import date

from services.ingestion.market_data.models import OptionRight

from .models import FlowOfDay

# ── Narrative assembly ────────────────────────────────────────────────────────

def _narrative(fod: FlowOfDay) -> str:
    e = fod.event
    enrichment = fod.enrichment
    today_str = fod.as_of.strftime("%B %d, %Y")
    expiry_str = e.expiry.strftime("%B %d, %Y")
    dte = (e.expiry - fod.as_of).days
    right_str = "call" if e.right == OptionRight.CALL else "put"

    parts = [
        f"On {today_str}, {e.ticker} {right_str} contracts at the "
        f"${e.strike:g} strike expiring {expiry_str} ({dte} days) "
        f"recorded {e.volume:,} contracts in reported volume "
        f"against {e.open_interest:,} in open interest. "
        f"Estimated total premium at ${e.premium:.2f} per contract "
        f"came in at approximately ${e.notional:,.0f}."
    ]

    if enrichment.iv_percentile is not None:
        rel = "above" if enrichment.iv_percentile >= 50 else "below"
        parts.append(
            f"Implied volatility on this contract was reported at "
            f"{e.iv:.1%} annualized, placing it at the "
            f"{enrichment.iv_percentile:.0f}th percentile — "
            f"{rel} the median of the current chain distribution."
        )

    if enrichment.earnings_days is not None:
        if enrichment.earnings_days == 0:
            parts.append(f"{e.ticker} reported earnings on this session date.")
        elif enrichment.earnings_days <= 7:
            parts.append(
                f"The company is scheduled to report earnings in "
                f"{enrichment.earnings_days} calendar day(s)."
            )

    if fod.dark_pool is not None and not fod.dark_pool.is_simulated:
        dp = fod.dark_pool
        parts.append(
            f"Off-exchange (dark pool / TRF) activity in {e.ticker} "
            f"included {dp.total_prints} print(s) with an estimated "
            f"total notional of ${dp.total_notional:,.0f} during the session."
        )

    parts.append(
        "All data is sourced from 15-minute delayed OPRA feeds and "
        "is provided for informational and research purposes only. "
        "It does not constitute investment advice or a recommendation of any kind."
    )

    return "  ".join(parts)


# ── HTML rendering ─────────────────────────────────────────────────────────────

_HTML_TMPL = """\
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f4f4f4;font-family:Arial,sans-serif;color:#333;">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f4f4f4;padding:20px 0;">
<tr><td align="center">
<table width="600" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:8px;overflow:hidden;max-width:600px;">

  <!-- Header -->
  <tr>
    <td style="background:#0d1117;padding:24px 32px;text-align:center;">
      <div style="font-size:22px;font-weight:bold;color:#e94560;letter-spacing:1px;">OptionPulse</div>
      <div style="font-size:13px;color:#8b949e;margin-top:4px;">Flow of the Day &mdash; {date_label}</div>
    </td>
  </tr>

  <!-- Data notice -->
  <tr>
    <td style="padding:16px 32px 0;">
      <table width="100%" cellpadding="10" cellspacing="0"
             style="background:#fff8e1;border:1px solid #ffe082;border-radius:6px;font-size:12px;color:#5d4037;">
        <tr><td>
          <strong>DATA NOTICE &mdash; 15-MINUTE DELAY:</strong>
          All options data reflects OPRA feeds delayed by approximately 15 minutes.
          This information is provided for research and informational purposes only.
          OptionPulse does not provide investment advice.
        </td></tr>
      </table>
    </td>
  </tr>

  <!-- Headline -->
  <tr>
    <td style="padding:20px 32px 4px;">
      <div style="font-size:20px;font-weight:bold;color:#0d1117;border-bottom:2px solid #e94560;padding-bottom:8px;">
        {ticker} &mdash; {right_label} Activity Observed
      </div>
    </td>
  </tr>

  <!-- Key stats table -->
  <tr>
    <td style="padding:12px 32px;">
      <table width="100%" cellpadding="0" cellspacing="0" style="font-size:14px;">
        {stat_rows}
      </table>
    </td>
  </tr>

  <!-- Narrative -->
  <tr>
    <td style="padding:4px 32px 16px;">
      <div style="background:#f6f8fa;border-left:3px solid #e94560;padding:14px 16px;
                  border-radius:0 6px 6px 0;font-size:13px;line-height:1.7;color:#24292f;">
        {narrative}
      </div>
    </td>
  </tr>

  <!-- Footer -->
  <tr>
    <td style="padding:16px 32px 24px;border-top:1px solid #e0e0e0;">
      <div style="font-size:11px;color:#999;line-height:1.6;">
        OptionPulse provides market data research only.  No content constitutes
        investment advice, a recommendation, or a solicitation to buy or sell
        any security.  All data is sourced from publicly available delayed market
        feeds.  Past activity does not indicate future results.
      </div>
      <div style="margin-top:10px;font-size:11px;color:#bbb;">
        <a href="{{ .UnsubscribeURL }}" style="color:#bbb;text-decoration:underline;">Unsubscribe</a>
      </div>
    </td>
  </tr>

</table>
</td></tr>
</table>
</body>
</html>
"""

_STAT_ROW_TMPL = """\
<tr style="background:{bg};">
  <td style="padding:8px 10px;font-size:12px;color:#666;font-weight:bold;width:38%;">{label}</td>
  <td style="padding:8px 10px;font-size:13px;">{value}</td>
</tr>"""


def _stat_row(label: str, value: str, alt: bool = False) -> str:
    bg = "#f6f8fa" if alt else "#fff"
    return _STAT_ROW_TMPL.format(bg=bg, label=label, value=value)


def render_html(fod: FlowOfDay) -> str:
    e = fod.event
    enrichment = fod.enrichment
    dte = (e.expiry - fod.as_of).days
    right_label = "Call" if e.right == OptionRight.CALL else "Put"
    expiry_label = f"{e.expiry.strftime('%b %d, %Y')} ({dte} DTE)"

    iv_label = f"{e.iv:.1%}"
    if enrichment.iv_percentile is not None:
        iv_label += f" &mdash; {enrichment.iv_percentile:.0f}th percentile"

    rows = [
        _stat_row("Contract", f"${e.strike:g} {right_label} &middot; Exp {expiry_label}"),
        _stat_row("Volume", f"{e.volume:,} contracts", alt=True),
        _stat_row("Open Interest", f"{e.open_interest:,}"),
        _stat_row("Premium (est.)", f"${e.premium:.2f} per contract &mdash; ${e.notional:,.0f} total", alt=True),
        _stat_row("Implied Volatility", iv_label),
    ]

    if enrichment.earnings_days is not None and enrichment.earnings_days <= 14:
        rows.append(_stat_row(
            "Earnings",
            f"In {enrichment.earnings_days} day(s)" if enrichment.earnings_days > 0 else "Reported today",
            alt=True,
        ))

    if enrichment.put_call_ratio is not None:
        rows.append(_stat_row("CBOE Equity P/C", f"{enrichment.put_call_ratio:.2f}"))

    if enrichment.vix is not None:
        rows.append(_stat_row("VIX (prior close)", f"{enrichment.vix:.2f}", alt=True))

    if fod.dark_pool is not None and not fod.dark_pool.is_simulated:
        dp = fod.dark_pool
        rows.append(_stat_row(
            "Off-Exchange Prints",
            f"{dp.total_prints} print(s) &mdash; est. ${dp.total_notional:,.0f}",
        ))

    return _HTML_TMPL.format(
        date_label=fod.as_of.strftime("%B %d, %Y"),
        ticker=e.ticker,
        right_label=right_label,
        stat_rows="\n".join(rows),
        narrative=_narrative(fod),
    )


# ── Plain-text rendering ───────────────────────────────────────────────────────

def render_text(fod: FlowOfDay) -> str:
    e = fod.event
    enrichment = fod.enrichment
    dte = (e.expiry - fod.as_of).days
    right_label = "Call" if e.right == OptionRight.CALL else "Put"

    lines = [
        "OptionPulse — Flow of the Day",
        f"Session: {fod.as_of.strftime('%B %d, %Y')}",
        "",
        "DATA NOTICE: All options data reflects 15-minute delayed OPRA feeds.",
        "For research and informational purposes only. Not investment advice.",
        "",
        f"{'=' * 50}",
        f"{e.ticker} — {right_label} Activity",
        f"{'=' * 50}",
        f"Contract:        ${e.strike:g} {right_label}, expires {e.expiry} ({dte} DTE)",
        f"Volume:          {e.volume:,} contracts",
        f"Open Interest:   {e.open_interest:,}",
        f"Premium (est.):  ${e.premium:.2f}/contract — ${e.notional:,.0f} total",
        f"Implied Vol:     {e.iv:.1%}",
    ]

    if enrichment.iv_percentile is not None:
        lines.append(f"IV Percentile:   {enrichment.iv_percentile:.0f}th")
    if enrichment.earnings_days is not None and enrichment.earnings_days <= 14:
        lines.append(f"Earnings:        In {enrichment.earnings_days} day(s)")
    if enrichment.put_call_ratio is not None:
        lines.append(f"CBOE Equity P/C: {enrichment.put_call_ratio:.2f}")
    if enrichment.vix is not None:
        lines.append(f"VIX (prior):     {enrichment.vix:.2f}")
    if fod.dark_pool is not None and not fod.dark_pool.is_simulated:
        dp = fod.dark_pool
        lines.append(f"Off-Exch Prints: {dp.total_prints} print(s), est. ${dp.total_notional:,.0f}")

    lines += ["", _narrative(fod), "", "---", "Unsubscribe: {{ .UnsubscribeURL }}"]
    return "\n".join(lines)


# ── Quiet-session fallback ─────────────────────────────────────────────────────

def render_quiet_session(session_date: date) -> tuple[str, str]:
    """Rendered email when no flow clears the scoring threshold."""
    subject = f"OptionPulse: Quiet Session — {session_date.strftime('%B %d, %Y')}"
    html = (
        "<p>No options flow cleared our scoring threshold for today's session. "
        "The next edition will be sent when notable activity is recorded.</p>"
        "<p style='font-size:11px;color:#999'>Not investment advice. "
        "<a href='{{ .UnsubscribeURL }}'>Unsubscribe</a></p>"
    )
    text = (
        "No options flow cleared our scoring threshold for today's session.\n"
        "The next edition will be sent when notable activity is recorded.\n\n"
        "Unsubscribe: {{ .UnsubscribeURL }}"
    )
    return subject, html, text
