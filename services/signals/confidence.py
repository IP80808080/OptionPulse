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

P5.H2 single source of truth: the four multipliers + tier floors are now loaded
from the shared `services/classifier/config/thresholds.toml` `[confidence]`
section (the SAME file the Rust classifier reads), via calibration/config.py.
The class constants below are the *defaults / fallback* when the toml is absent;
they match the committed file. Tune the toml, not the code.

BUG-24 (caller-layer fix): FII alignment must be *computed* from the signal's
directional bias and the live FII net flow — see `signal_direction_for` and
`fii_aligned` below. Callers building a `ConfidenceContext` set
`fii_signal_alignment=fii_aligned(signal_direction_for(sig), fii_net)` rather
than leaving it `False` (which previously damped every signal). The live
production scorer is the Rust classifier (`signals::apply_confidence_multipliers`),
where the same fix — plus a neutral multiplier — already lives.
"""

from __future__ import annotations

from dataclasses import dataclass

from services.signals.calibration.config import load_confidence_multipliers

# Signal directional bias — mirrors `signals::direction_for` in the Rust
# classifier so both scorers agree on which signals are bullish/bearish.
_BULLISH_SIGNALS = frozenset({"SHORT_COVER", "PUT_WRITING", "FII_ACCUMULATION"})
_BEARISH_SIGNALS = frozenset({"LONG_UNWIND", "CALL_WRITING", "FII_CAPITULATION"})


def signal_direction_for(signal_type: str) -> str:
    """Directional bias of a signal type: "long" | "short" | "neutral".

    Directionally-ambiguous signals (e.g. OI_SPIKE — added OI can be writing or
    buying) are "neutral" and get no FII alignment boost. INTERNAL scoring metadata
    only — never serialised (B-AI-1).
    """
    if signal_type in _BULLISH_SIGNALS:
        return "long"
    if signal_type in _BEARISH_SIGNALS:
        return "short"
    return "neutral"


def fii_aligned(signal_direction: str, fii_net_today: float) -> bool:
    """True when the live FII net flow agrees with the signal's directional bias.

    This is the BUG-24 primitive: callers compute alignment from real flow instead
    of leaving the flag `False`. Neutral / zero-flow → not aligned.
    """
    if signal_direction == "long":
        return fii_net_today > 0.0
    if signal_direction == "short":
        return fii_net_today < 0.0
    return False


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
    """Deterministic confidence scoring + tier-floor assignment.

    Multiplier values + tier floors load from the shared thresholds.toml
    `[confidence]` section at construction (P5.H2 single source of truth); the
    class constants below are the defaults used when the toml is absent and match
    the committed file. The compute() math is unchanged — only the numbers' home.
    """

    # Defaults / fallback — match services/classifier/config/thresholds.toml.
    VIX_HIGH = 20.0
    VIX_LOW = 13.0
    VIX_HIGH_MULT = 1.2
    VIX_LOW_MULT = 0.8
    FII_ALIGNED_MULT = 1.15
    FII_OPPOSED_MULT = 0.85
    PCR_EXTREME_MULT = 1.2
    EXPIRY_NEAR_DAYS = 2
    EXPIRY_NEAR_MULT = 1.3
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

    def __init__(self) -> None:
        """Load the `[confidence]` multipliers + tier floors from the shared
        thresholds.toml, falling back to the class defaults when a key is absent
        (or the toml/parser is unavailable). Single source of truth (P5.H2)."""
        cfg = load_confidence_multipliers()

        def _f(key: str, default: float) -> float:
            try:
                return float(cfg[key])
            except (KeyError, TypeError, ValueError):
                return default

        self.vix_high = _f("vix_high", self.VIX_HIGH)
        self.vix_low = _f("vix_low", self.VIX_LOW)
        self.vix_high_mult = _f("vix_high_mult", self.VIX_HIGH_MULT)
        self.vix_low_mult = _f("vix_low_mult", self.VIX_LOW_MULT)
        self.fii_aligned_mult = _f("fii_aligned_mult", self.FII_ALIGNED_MULT)
        self.fii_opposed_mult = _f("fii_opposed_mult", self.FII_OPPOSED_MULT)
        self.pcr_extreme_mult = _f("pcr_extreme_mult", self.PCR_EXTREME_MULT)
        self.expiry_near_days = int(_f("expiry_near_days", float(self.EXPIRY_NEAR_DAYS)))
        self.expiry_near_mult = _f("expiry_near_mult", self.EXPIRY_NEAR_MULT)
        self.paid_confidence_min = _f("paid_confidence_min", self.PAID_CONFIDENCE_MIN)
        self.trial_confidence_min = _f("trial_confidence_min", self.TRIAL_CONFIDENCE_MIN)

    def compute(self, base_score: float, ctx: ConfidenceContext) -> float:
        """Apply the four compounding multipliers to *base_score*; cap at 100.

        base_score is the signal-specific 0–100 score; the returned confidence
        is also 0–100. Multiplier values come from the shared config (see __init__).
        """
        score = base_score

        # VIX multiplier: fear amplifies all signals.
        if ctx.india_vix > self.vix_high:
            score *= self.vix_high_mult
        elif ctx.india_vix < self.vix_low:
            score *= self.vix_low_mult
        # else: VIX in the neutral band — no adjustment.

        # FII multiplier: aligned institutional flow strengthens the signal.
        # Callers set ctx.fii_signal_alignment via fii_aligned(...) (BUG-24).
        if ctx.fii_signal_alignment:
            score *= self.fii_aligned_mult
        else:
            score *= self.fii_opposed_mult

        # PCR multiplier: an extreme PCR amplifies options signals.
        if ctx.pcr_extreme:
            score *= self.pcr_extreme_mult

        # Expiry multiplier: signals near expiry carry more urgency.
        if ctx.days_to_expiry <= self.expiry_near_days:
            score *= self.expiry_near_mult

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
            return 1 if confidence >= self.paid_confidence_min else 0
        if signal_type in self.TRIAL_SIGNALS:
            # Very-high-confidence trial signals reach TRIAL; otherwise PAID.
            return 2 if confidence >= self.trial_confidence_min else 1
        return 0  # Unknown signal type — founder-only by default.
