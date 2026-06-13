"""
ConfidenceEngine — reproducible signal confidence scoring + tier assignment (P2.6).

A base per-signal score (0–100, computed by each detector) is amplified or damped
by four *compounding* market-context multipliers, then capped at 100:

  * India VIX   — fear amplifies every signal (>20 ×1.2, <13 ×0.8, else neutral)
  * FII flow    — institutional flow aligned with the signal ×1.15, opposed ×0.85
  * PCR extreme — an extreme Put/Call ratio (<0.5 or >1.5) amplifies options signals ×1.2
  * Expiry      — signals within EXPIRY_NEAR_DAYS of expiry carry more urgency ×1.3

The formula is pure and deterministic: same inputs → same score, so a signal's
confidence is auditable and reproducible (no hidden state, no RNG).

`tier_min_from_confidence` turns a signal type + its confidence into the minimum
tier that may receive it (0 = FOUNDER, 1 = PAID, 2 = TRIAL). This computes the
gating *primitive* only — the access layer (P3 / PAID / TRIAL phases) is what
actually enforces delivery against an active subscription (B-CMP-3). Founder-only
signals always return 0 regardless of confidence.

Compliance:
  * B-AI-1 — `ConfidenceContext.signal_direction` ("long"/"short"/"neutral") is an
    INTERNAL scoring input only. This engine emits a float and an int; it never
    serialises a direction onto any narrative/alert surface. Direction never
    leaves the engine, so no directive language can reach an output (B-AI-1 is an
    output rule, not a computation rule). There is intentionally no `to_dict`.
  * B-CMP-3 — tier assignment here is metadata; real gating is enforced downstream.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ConfidenceContext:
    """Market context for one signal at the moment it fired (scoring input only)."""

    india_vix: float
    fii_net_today: float
    pcr: float
    days_to_expiry: int
    # INTERNAL ONLY — drives fii_signal_alignment upstream; never emitted in a
    # narrative or alert (B-AI-1). Kept neutral ("long"/"short"/"neutral") rather
    # than directional advice words, since it is pure scoring metadata.
    signal_direction: str  # "long" | "short" | "neutral"
    fii_signal_alignment: bool  # does FII flow direction match the signal?
    pcr_extreme: bool  # PCR currently extreme (< 0.5 or > 1.5)?


class ConfidenceEngine:
    """Deterministic confidence scoring + tier-floor assignment."""

    VIX_HIGH = 20.0
    VIX_LOW = 13.0
    EXPIRY_NEAR_DAYS = 2
    PAID_CONFIDENCE_MIN = 60.0
    TRIAL_CONFIDENCE_MIN = 80.0

    # Tier-0 (FOUNDER) exclusive signals — god-mode intelligence that never
    # routes to a public tier regardless of confidence.
    FOUNDER_ONLY_SIGNALS = frozenset({
        "OI_VELOCITY", "GEX_FLIP", "GEX_EXTREME", "INDIA_VIX_SPIKE",
        "IV_PERCENTILE_EXTREME", "SECTOR_ROTATION", "YOUTUBE_SENTIMENT",
        "TELEGRAM_OPERATOR", "POWER_HIGH", "POWER_LOW",
        "MONSOON", "PORT_TRAFFIC", "FINTECH_SENTIMENT", "TENDER_AWARD",
    })
    # Core paid-tier signals — visible to PAID at confidence >= PAID_CONFIDENCE_MIN,
    # otherwise founder-only.
    PAID_SIGNALS = frozenset({
        "OI_SPIKE", "PCR_EXTREME", "BLOCK_DEAL", "FII_CAPITULATION",
        "SHORT_COVER", "LONG_UNWIND", "PUT_WRITING", "CALL_WRITING",
        "DELIVERY_SPIKE", "MAX_PAIN_DIVERGENCE", "INDIA_VIX_THRESHOLD",
        "INSIDER_BUY", "EXPIRY_SETUP",
    })
    # Trial-eligible signals — visible to TRIAL only at very high confidence,
    # otherwise paid.
    TRIAL_SIGNALS = frozenset({
        "BULK_DEAL", "FII_ACCUMULATION", "PCR_TREND",
    })

    def compute(self, base_score: float, ctx: ConfidenceContext) -> float:
        """Apply the four compounding multipliers to *base_score*; cap at 100.

        base_score is the signal-specific 0–100 score; the returned confidence
        is also 0–100.
        """
        score = base_score

        # VIX multiplier: fear amplifies all signals.
        if ctx.india_vix > self.VIX_HIGH:
            score *= 1.2
        elif ctx.india_vix < self.VIX_LOW:
            score *= 0.8
        # else: VIX in [13, 20] — neutral, no adjustment.

        # FII multiplier: aligned institutional flow strengthens the signal.
        if ctx.fii_signal_alignment:
            score *= 1.15
        else:
            score *= 0.85

        # PCR multiplier: an extreme PCR amplifies options signals.
        if ctx.pcr_extreme:
            score *= 1.2

        # Expiry multiplier: signals near expiry carry more urgency.
        if ctx.days_to_expiry <= self.EXPIRY_NEAR_DAYS:
            score *= 1.3

        return min(score, 100.0)

    def tier_min_from_confidence(self, signal_type: str, confidence: float) -> int:
        """Minimum tier (0=FOUNDER, 1=PAID, 2=TRIAL) that may receive this signal.

        Founder-only signals bypass the confidence test. Unknown signals default
        to founder-only (0) — the conservative choice.
        """
        if signal_type in self.FOUNDER_ONLY_SIGNALS:
            return 0
        if signal_type in self.PAID_SIGNALS:
            # High-confidence paid signals reach PAID; weaker ones stay founder-only.
            return 1 if confidence >= self.PAID_CONFIDENCE_MIN else 0
        if signal_type in self.TRIAL_SIGNALS:
            # Very-high-confidence trial signals reach TRIAL; otherwise PAID.
            return 2 if confidence >= self.TRIAL_CONFIDENCE_MIN else 1
        return 0  # Unknown signal type — founder-only by default.
