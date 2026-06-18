//! The 25 Indian F&O signal checks.
//!
//! Every check is a pure function `(&SignalSnapshot, &SignalContext, &Thresholds)
//! -> Option<FlowEvent>` — no I/O, fully unit-testable. A `Some` means the signal
//! fired; the [`FlowEvent`] carries `signal_type`, `confidence`, `tier_min` and a
//! strictly descriptive `narrative` (B-AI-1: no prediction/advice; B-AI-3: numbers
//! come only from the real classified fields).
//!
//! Tiering follows the product tiers: `tier_min = 0` = FOUNDER-only (raw / highest
//! edge), `tier_min = 1` = PAID and above. Cross-source de-duplication (the NSE hub
//! and option-chain scraper also emit some of these types from EOD / 3-min sources)
//! is the delivery layer's job (P3), not the classifier's.

use uuid::Uuid;

use crate::config::Thresholds;
use crate::models::{FlowEvent, SignalContext, SignalSnapshot};

/// Data-provenance tag for a signal type — drives B-DATA-1 paid redistribution
/// clearance (ADR-0023). The triggering data feed determines the tag, NOT the
/// contextual fields a signal happens to carry: an OI_SPIKE is a Kite-WebSocket
/// signal even though its event also reports `pcr`/`india_vix` as context.
///
/// `kite` + `bhavcopy` are paid-cleared (PRB-003 / public-domain Bhavcopy); every
/// signal whose trigger is NSE-hidden-API data (option chain / PCR / VIX / FII /
/// GEX / max-pain / deals) is `nse_hidden` and is blocked from paid by the
/// `PAID_CLEARED_SOURCES` allowlist. The `_` arm fails safe to `nse_hidden`
/// (unknown → blocked), so a new signal type is never accidentally paid-cleared.
pub fn source_for(signal_type: &str) -> &'static str {
    match signal_type {
        // Triggered purely by the Kite WebSocket feed (flow.raw OI / price).
        "OI_SPIKE" | "OI_VELOCITY" | "OI_DRAIN" | "SWEEP" | "SHORT_COVER"
        | "LONG_UNWIND" | "PUT_WRITING" | "CALL_WRITING" => "kite",
        // Triggered by NSE Bhavcopy EOD (delivery %) — public domain.
        "DELIVERY_SPIKE" => "bhavcopy",
        // Triggered by BSE statutory disclosures.
        "INSIDER_BUY" => "bse",
        // News / alt intelligence (Tier-0 only).
        "YOUTUBE_SENTIMENT" => "youtube",
        // Everything else is NSE-hidden-API-derived (PCR / VIX / GEX / max-pain /
        // FII / deals / IV / expiry / sector) — never paid-cleared. Fail safe.
        _ => "nse_hidden",
    }
}

/// Build the common envelope for a fired signal from real fields only.
fn base_event(
    snap: &SignalSnapshot,
    ctx: &SignalContext,
    signal_type: &str,
    confidence: f32,
    tier_min: i32,
    narrative: String,
) -> FlowEvent {
    FlowEvent {
        event_id: Uuid::new_v4().to_string(),
        timestamp_ms: snap.timestamp_ms,
        symbol: snap.symbol.clone(),
        underlying_index: snap.underlying.clone(),
        lot_size: 0,
        expiry_series: String::new(),
        expiry_date: String::new(),
        strike: snap.strike.unwrap_or(0.0),
        option_type: snap.option_type.clone().unwrap_or_default(),
        is_index: snap.is_index,
        oi_change: snap.oi_change,
        oi_5d_avg: ctx.oi_5d_avg,
        pcr: ctx.current_pcr,
        iv_rank: ctx.iv_rank,
        signal_type: signal_type.to_string(),
        confidence,
        india_vix: ctx.india_vix,
        fii_net_today: ctx.fii_net_today,
        max_pain: ctx.max_pain,
        gex_total: ctx.gex_total,
        days_to_expiry: ctx.days_to_expiry,
        notional_inr: 0.0,
        narrative,
        tier_min,
        source: source_for(signal_type).to_string(),
    }
}

/// Directional bias of a signal type, used to test whether the live FII flow
/// agrees with it: `+1` bullish, `-1` bearish, `0` directionally ambiguous.
/// Only single-sided signals get an FII alignment adjustment; ambiguous ones
/// (e.g. OI_SPIKE — added OI can be writing *or* buying) stay neutral so they
/// are neither rewarded nor damped on FII flow.
pub fn direction_for(signal_type: &str) -> i8 {
    match signal_type {
        "SHORT_COVER" | "PUT_WRITING" | "FII_ACCUMULATION" => 1,
        "LONG_UNWIND" | "CALL_WRITING" | "FII_CAPITULATION" => -1,
        _ => 0,
    }
}

/// Confidence multipliers applied to the OI/positioning signals, read from the
/// shared `thresholds.toml` (`[confidence]`) so the Rust classifier, the Python
/// confidence engine and the backtest share one source of truth (P5.H2). Always
/// clamped to `[0, 100]` so a fired signal can never report > 100% confidence.
///
/// BUG-24 fix: FII alignment is now *computed* from the signal's directional
/// bias ([`direction_for`]) and the live FII net flow, rather than reading the
/// `SignalContext::fii_signal_aligned` flag that was never set — which silently
/// damped every signal by the "opposed" multiplier. A directionally-neutral
/// signal (or zero/unknown FII flow) gets the neutral multiplier (no damp).
pub fn apply_confidence_multipliers(
    base: f32,
    signal_type: &str,
    ctx: &SignalContext,
    t: &Thresholds,
) -> f32 {
    let vix_m = if ctx.india_vix > t.confidence_vix_high {
        t.confidence_vix_high_mult
    } else if ctx.india_vix < t.confidence_vix_low {
        t.confidence_vix_low_mult
    } else {
        1.0
    };
    let dir = direction_for(signal_type);
    let fii_m = if dir == 0 || ctx.fii_net_today == 0.0 {
        t.confidence_fii_neutral_mult
    } else if (dir > 0 && ctx.fii_net_today > 0.0) || (dir < 0 && ctx.fii_net_today < 0.0) {
        t.confidence_fii_aligned_mult
    } else {
        t.confidence_fii_opposed_mult
    };
    let pcr_m = if ctx.pcr_extreme { t.confidence_pcr_extreme_mult } else { 1.0 };
    let expiry_m = if ctx.days_to_expiry <= t.confidence_expiry_near_days {
        t.confidence_expiry_near_mult
    } else {
        1.0
    };
    ((base as f64) * vix_m * fii_m * pcr_m * expiry_m).clamp(0.0, 100.0) as f32
}

// ── 1-3: OI dynamics ────────────────────────────────────────────────────────

/// 1. OI_SPIKE — OI added on a strike exceeds `spike_multiplier` x its 5-day avg.
pub fn oi_spike(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    if ctx.oi_5d_avg <= 0.0 || snap.oi_change <= 0 {
        return None;
    }
    let ratio = snap.oi_change as f64 / ctx.oi_5d_avg;
    if ratio < t.oi_spike_multiplier {
        return None;
    }
    let base = ((ratio / t.oi_spike_multiplier) * 60.0).min(80.0) as f32;
    let tier_min = if base > 70.0 { 0 } else { 1 };
    let narrative = format!(
        "{}: OI +{} vs 5d avg {:.0} ({:.1}x).",
        snap.symbol, snap.oi_change, ctx.oi_5d_avg, ratio
    );
    Some(base_event(
        snap,
        ctx,
        "OI_SPIKE",
        apply_confidence_multipliers(base, "OI_SPIKE", ctx, t),
        tier_min,
        narrative,
    ))
}

/// 2. OI_VELOCITY — OI adding faster than the per-segment lots/min threshold.
pub fn oi_velocity(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    let threshold = if snap.is_index {
        t.oi_velocity_index_lots_per_min
    } else {
        t.oi_velocity_stock_lots_per_min
    };
    if ctx.oi_velocity_lots_per_min < threshold {
        return None;
    }
    let base = ((ctx.oi_velocity_lots_per_min / threshold) * 60.0).min(95.0) as f32;
    let narrative = format!(
        "{}: OI velocity {:.0} lots/min (threshold {:.0}).",
        snap.symbol, ctx.oi_velocity_lots_per_min, threshold
    );
    Some(base_event(snap, ctx, "OI_VELOCITY", base, 0, narrative))
}

/// 3. OI_DRAIN — OI unwinding faster than `drain_rate_pct_per_hour`.
pub fn oi_drain(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    if ctx.oi_drain_pct_per_hour < t.oi_drain_rate_pct_per_hour {
        return None;
    }
    let narrative = format!(
        "{}: OI down {:.0}%/hr (threshold {:.0}%).",
        snap.symbol, ctx.oi_drain_pct_per_hour, t.oi_drain_rate_pct_per_hour
    );
    Some(base_event(snap, ctx, "OI_DRAIN", 70.0, 1, narrative))
}

// ── 4-5: PCR ────────────────────────────────────────────────────────────────

/// 4. PCR_EXTREME — Put/Call ratio outside the extreme band.
pub fn pcr_extreme(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    let pcr = ctx.current_pcr;
    if pcr >= t.pcr_extreme_low && pcr <= t.pcr_extreme_high {
        return None;
    }
    let very = pcr < t.pcr_very_extreme_low || pcr > t.pcr_very_extreme_high;
    let (confidence, tier_min) = if very { (85.0, 0) } else { (65.0, 1) };
    let narrative = format!("PCR {pcr:.2} (band {:.1}-{:.1}).", t.pcr_extreme_low, t.pcr_extreme_high);
    Some(base_event(snap, ctx, "PCR_EXTREME", confidence, tier_min, narrative))
}

/// 5. PCR_TREND — PCR moved more than `trend_delta_30min` over 30 minutes.
pub fn pcr_trend(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    let delta = (ctx.current_pcr - ctx.pcr_30min_ago).abs();
    if delta < t.pcr_trend_delta_30min {
        return None;
    }
    let narrative = format!(
        "PCR moved {:.2} in 30m ({:.2} -> {:.2}).",
        delta, ctx.pcr_30min_ago, ctx.current_pcr
    );
    Some(base_event(snap, ctx, "PCR_TREND", 70.0, 1, narrative))
}

// ── 6: Sweep ─────────────────────────────────────────────────────────────────

/// 6. SWEEP — consecutive fills across multiple strikes in the same expiry.
pub fn sweep(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    if ctx.sweep_strikes_crossed < t.sweep_min_strikes_crossed
        || ctx.sweep_fills < t.sweep_min_fills
    {
        return None;
    }
    let narrative = format!(
        "{}: {} fills across {} strikes.",
        snap.symbol, ctx.sweep_fills, ctx.sweep_strikes_crossed
    );
    Some(base_event(snap, ctx, "SWEEP", 75.0, 0, narrative))
}

// ── 7-8: Deals ───────────────────────────────────────────────────────────────

/// 7. BLOCK_DEAL — block-window notional beyond `block_notional_multiplier` x daily avg.
pub fn block_deal(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    if ctx.block_daily_avg <= 0.0 {
        return None;
    }
    let ratio = ctx.block_notional / ctx.block_daily_avg;
    if ratio < t.block_notional_multiplier {
        return None;
    }
    let narrative = format!(
        "{}: block notional {:.0} ({:.1}x daily avg).",
        snap.symbol, ctx.block_notional, ratio
    );
    Some(base_event(snap, ctx, "BLOCK_DEAL", 80.0, 1, narrative))
}

/// 8. BULK_DEAL — single transaction exceeds `bulk_shares_pct` of traded shares.
pub fn bulk_deal(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    if ctx.bulk_shares_pct < t.bulk_shares_pct {
        return None;
    }
    let narrative = format!(
        "{}: bulk trade {:.2}% of volume (threshold {:.2}%).",
        snap.symbol, ctx.bulk_shares_pct, t.bulk_shares_pct
    );
    Some(base_event(snap, ctx, "BULK_DEAL", 70.0, 1, narrative))
}

// ── 9-10: GEX ────────────────────────────────────────────────────────────────

/// 9. GEX_FLIP — gamma exposure crossed zero since the previous snapshot.
pub fn gex_flip(snap: &SignalSnapshot, ctx: &SignalContext, _t: &Thresholds) -> Option<FlowEvent> {
    let flipped = ctx.gex_total.abs() > f64::EPSILON
        && ctx.gex_prev.abs() > f64::EPSILON
        && (ctx.gex_total > 0.0) != (ctx.gex_prev > 0.0);
    if !flipped {
        return None;
    }
    let narrative = format!(
        "{}: GEX crossed zero ({:.0} -> {:.0}).",
        snap.symbol, ctx.gex_prev, ctx.gex_total
    );
    Some(base_event(snap, ctx, "GEX_FLIP", 85.0, 0, narrative))
}

/// 10. GEX_EXTREME — |GEX| at a 52-week extreme percentile.
pub fn gex_extreme(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    if ctx.gex_52w_percentile < t.gex_extreme_percentile {
        return None;
    }
    let narrative = format!(
        "{}: GEX at {:.0}th pct of 52w (>= {:.0}).",
        snap.symbol, ctx.gex_52w_percentile, t.gex_extreme_percentile
    );
    Some(base_event(snap, ctx, "GEX_EXTREME", 80.0, 0, narrative))
}

// ── 11: Max pain ─────────────────────────────────────────────────────────────

/// 11. MAX_PAIN_DIVERGENCE — spot diverges from max pain beyond the threshold.
pub fn max_pain_divergence(
    snap: &SignalSnapshot,
    ctx: &SignalContext,
    t: &Thresholds,
) -> Option<FlowEvent> {
    if ctx.spot <= 0.0 || ctx.max_pain <= 0.0 {
        return None;
    }
    let diff = (ctx.spot - ctx.max_pain).abs();
    let diverged = if snap.underlying == "NIFTY" {
        diff >= t.max_pain_nifty_points
    } else if snap.underlying == "BANKNIFTY" {
        diff >= t.max_pain_banknifty_points
    } else {
        diff / ctx.max_pain * 100.0 >= t.max_pain_stock_pct
    };
    if !diverged {
        return None;
    }
    let narrative = format!(
        "{}: spot {:.0} vs max pain {:.0} (gap {:.0}).",
        snap.underlying, ctx.spot, ctx.max_pain, diff
    );
    Some(base_event(snap, ctx, "MAX_PAIN_DIVERGENCE", 70.0, 1, narrative))
}

// ── 12-13: VIX ───────────────────────────────────────────────────────────────

/// 12. INDIA_VIX_SPIKE — India VIX rose more than `spike_pct_15min` in 15 min.
pub fn india_vix_spike(
    snap: &SignalSnapshot,
    ctx: &SignalContext,
    t: &Thresholds,
) -> Option<FlowEvent> {
    if ctx.vix_delta_15m < t.vix_spike_pct_15min {
        return None;
    }
    let narrative = format!(
        "India VIX +{:.1}% in 15m to {:.1}.",
        ctx.vix_delta_15m, ctx.india_vix
    );
    Some(base_event(snap, ctx, "INDIA_VIX_SPIKE", 95.0, 0, narrative))
}

/// 13. INDIA_VIX_THRESHOLD — India VIX crossed up through a regime level.
pub fn india_vix_threshold(
    snap: &SignalSnapshot,
    ctx: &SignalContext,
    t: &Thresholds,
) -> Option<FlowEvent> {
    let crossed = t
        .vix_threshold_levels
        .iter()
        .find(|&&level| ctx.vix_prev < level && ctx.india_vix >= level);
    let level = crossed?;
    let narrative = format!(
        "India VIX crossed {:.0} (now {:.1}).",
        level, ctx.india_vix
    );
    Some(base_event(snap, ctx, "INDIA_VIX_THRESHOLD", 80.0, 0, narrative))
}

// ── 14: IV ───────────────────────────────────────────────────────────────────

/// 14. IV_PERCENTILE_EXTREME — IV rank above the high or below the low threshold.
pub fn iv_percentile_extreme(
    snap: &SignalSnapshot,
    ctx: &SignalContext,
    t: &Thresholds,
) -> Option<FlowEvent> {
    if ctx.iv_rank < t.iv_extreme_high_rank && ctx.iv_rank > t.iv_extreme_low_rank {
        return None;
    }
    let narrative = format!(
        "{}: IV rank {:.0} (bands {:.0}/{:.0}).",
        snap.symbol, ctx.iv_rank, t.iv_extreme_low_rank, t.iv_extreme_high_rank
    );
    Some(base_event(snap, ctx, "IV_PERCENTILE_EXTREME", 70.0, 0, narrative))
}

// ── 15-18: Positioning ───────────────────────────────────────────────────────

/// 15. PUT_WRITING — PE OI adding while PE premium rises.
pub fn put_writing(snap: &SignalSnapshot, ctx: &SignalContext, _t: &Thresholds) -> Option<FlowEvent> {
    if snap.option_type.as_deref() != Some("PE")
        || snap.oi_change <= 0
        || snap.price_change_pct <= 0.0
    {
        return None;
    }
    let narrative = format!(
        "{}: PE OI +{}, premium +{:.2}%.",
        snap.symbol, snap.oi_change, snap.price_change_pct
    );
    Some(base_event(snap, ctx, "PUT_WRITING", 65.0, 1, narrative))
}

/// 16. CALL_WRITING — CE OI adding while CE premium rises.
pub fn call_writing(snap: &SignalSnapshot, ctx: &SignalContext, _t: &Thresholds) -> Option<FlowEvent> {
    if snap.option_type.as_deref() != Some("CE")
        || snap.oi_change <= 0
        || snap.price_change_pct <= 0.0
    {
        return None;
    }
    let narrative = format!(
        "{}: CE OI +{}, premium +{:.2}%.",
        snap.symbol, snap.oi_change, snap.price_change_pct
    );
    Some(base_event(snap, ctx, "CALL_WRITING", 65.0, 1, narrative))
}

/// 17. SHORT_COVER — OI falling while price rises.
pub fn short_cover(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    if snap.oi_change >= 0 || snap.price_change_pct <= t.positioning_price_move_pct {
        return None;
    }
    let narrative = format!(
        "{}: OI {}, price +{:.2}%.",
        snap.symbol, snap.oi_change, snap.price_change_pct
    );
    Some(base_event(snap, ctx, "SHORT_COVER", 70.0, 1, narrative))
}

/// 18. LONG_UNWIND — OI falling while price falls.
pub fn long_unwind(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    if snap.oi_change >= 0 || snap.price_change_pct >= -t.positioning_price_move_pct {
        return None;
    }
    let narrative = format!(
        "{}: OI {}, price {:.2}%.",
        snap.symbol, snap.oi_change, snap.price_change_pct
    );
    Some(base_event(snap, ctx, "LONG_UNWIND", 70.0, 1, narrative))
}

// ── 19-20: FII ───────────────────────────────────────────────────────────────

/// 19. FII_CAPITULATION — FII net sell beyond `capitulation_crore`.
pub fn fii_capitulation(
    snap: &SignalSnapshot,
    ctx: &SignalContext,
    t: &Thresholds,
) -> Option<FlowEvent> {
    if ctx.fii_net_today > -t.fii_capitulation_crore {
        return None;
    }
    let narrative = format!("FII net Rs {:.0}Cr (sell).", ctx.fii_net_today);
    Some(base_event(snap, ctx, "FII_CAPITULATION", 90.0, 0, narrative))
}

/// 20. FII_ACCUMULATION — FII net buy beyond threshold on a down day.
pub fn fii_accumulation(
    snap: &SignalSnapshot,
    ctx: &SignalContext,
    t: &Thresholds,
) -> Option<FlowEvent> {
    if ctx.fii_net_today < t.fii_accumulation_crore
        || ctx.nifty_change_pct > t.fii_down_day_threshold_pct
    {
        return None;
    }
    let narrative = format!(
        "FII net Rs {:.0}Cr (buy) on Nifty {:.2}%.",
        ctx.fii_net_today, ctx.nifty_change_pct
    );
    Some(base_event(snap, ctx, "FII_ACCUMULATION", 85.0, 0, narrative))
}

// ── 21: Insider ──────────────────────────────────────────────────────────────

/// 21. INSIDER_BUY — director/promoter bought own stock (from BSE disclosures).
pub fn insider_buy(snap: &SignalSnapshot, ctx: &SignalContext, _t: &Thresholds) -> Option<FlowEvent> {
    if !ctx.insider_buy {
        return None;
    }
    let narrative = format!("{}: insider purchase disclosed.", snap.underlying);
    Some(base_event(snap, ctx, "INSIDER_BUY", 70.0, 1, narrative))
}

// ── 22: Delivery ─────────────────────────────────────────────────────────────

/// 22. DELIVERY_SPIKE — delivery% beyond `spike_multiplier` x 30-day avg.
pub fn delivery_spike(
    snap: &SignalSnapshot,
    ctx: &SignalContext,
    t: &Thresholds,
) -> Option<FlowEvent> {
    if ctx.delivery_30d_avg <= 0.0 {
        return None;
    }
    let ratio = ctx.delivery_pct / ctx.delivery_30d_avg;
    if ratio < t.delivery_spike_multiplier {
        return None;
    }
    let narrative = format!(
        "{}: delivery {:.1}% ({:.1}x 30d avg).",
        snap.underlying, ctx.delivery_pct, ratio
    );
    Some(base_event(snap, ctx, "DELIVERY_SPIKE", 65.0, 1, narrative))
}

// ── 23: Sector ───────────────────────────────────────────────────────────────

/// 23. SECTOR_ROTATION — FII rotating out of one sector into another.
pub fn sector_rotation(
    snap: &SignalSnapshot,
    ctx: &SignalContext,
    _t: &Thresholds,
) -> Option<FlowEvent> {
    if !ctx.sector_rotation {
        return None;
    }
    let narrative = format!("{}: sector rotation observed in FII flow.", snap.underlying);
    Some(base_event(snap, ctx, "SECTOR_ROTATION", 70.0, 0, narrative))
}

// ── 24: Expiry ───────────────────────────────────────────────────────────────

/// 24. EXPIRY_SETUP — index pre-expiry positioning window.
pub fn expiry_setup(snap: &SignalSnapshot, ctx: &SignalContext, t: &Thresholds) -> Option<FlowEvent> {
    if !snap.is_index || ctx.days_to_expiry > t.expiry_setup_days_to_expiry {
        return None;
    }
    let narrative = format!(
        "{}: {} day(s) to expiry.",
        snap.underlying, ctx.days_to_expiry
    );
    Some(base_event(snap, ctx, "EXPIRY_SETUP", 75.0, 0, narrative))
}

// ── 25: Sentiment ────────────────────────────────────────────────────────────

/// 25. YOUTUBE_SENTIMENT — analyst mentions of a ticker on financial TV.
pub fn youtube_sentiment(
    snap: &SignalSnapshot,
    ctx: &SignalContext,
    t: &Thresholds,
) -> Option<FlowEvent> {
    if ctx.youtube_mentions < t.sentiment_min_youtube_mentions {
        return None;
    }
    let narrative = format!(
        "{}: {} analyst mention(s) on financial TV.",
        snap.underlying, ctx.youtube_mentions
    );
    Some(base_event(snap, ctx, "YOUTUBE_SENTIMENT", 60.0, 0, narrative))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn snap() -> SignalSnapshot {
        SignalSnapshot {
            token: 1,
            symbol: "NIFTY2461324000CE".into(),
            underlying: "NIFTY".into(),
            is_index: true,
            strike: None,
            option_type: Some("CE".into()),
            last_price: 100.0,
            open_interest: 1_000_000,
            oi_change: 0,
            price_change_pct: 0.0,
            timestamp_ms: 1_700_000_000_000,
        }
    }

    fn ctx() -> SignalContext {
        SignalContext::neutral()
    }

    fn t() -> Thresholds {
        Thresholds::default()
    }

    // B-DATA-1 / ADR-0023 — source provenance gates paid redistribution.
    #[test]
    fn source_for_attributes_kite_vs_nse_hidden() {
        // Kite-WebSocket-derived → paid-cleared.
        for st in ["OI_SPIKE", "OI_VELOCITY", "OI_DRAIN", "SWEEP", "SHORT_COVER",
                   "LONG_UNWIND", "PUT_WRITING", "CALL_WRITING"] {
            assert_eq!(source_for(st), "kite", "{st} should be kite-sourced");
        }
        assert_eq!(source_for("DELIVERY_SPIKE"), "bhavcopy"); // public-domain EOD
        assert_eq!(source_for("INSIDER_BUY"), "bse");
        assert_eq!(source_for("YOUTUBE_SENTIMENT"), "youtube");
        // NSE-hidden-API-derived → NOT paid-cleared (the leak PRB-007 closed).
        for st in ["PCR_EXTREME", "PCR_TREND", "INDIA_VIX_SPIKE", "INDIA_VIX_THRESHOLD",
                   "MAX_PAIN_DIVERGENCE", "GEX_FLIP", "GEX_EXTREME", "FII_CAPITULATION",
                   "FII_ACCUMULATION", "BLOCK_DEAL", "BULK_DEAL", "IV_PERCENTILE_EXTREME",
                   "EXPIRY_SETUP", "SECTOR_ROTATION"] {
            assert_eq!(source_for(st), "nse_hidden", "{st} must not be paid-cleared");
        }
        // Unknown signal type fails safe to nse_hidden (never accidentally cleared).
        assert_eq!(source_for("SOME_FUTURE_SIGNAL"), "nse_hidden");
    }

    #[test]
    fn fired_signal_carries_its_provenance_source() {
        // A Kite OI_SPIKE is tagged kite; an NSE-hidden PCR_EXTREME is tagged nse_hidden.
        let mut s = snap();
        let mut c = ctx();
        c.oi_5d_avg = 1000.0;
        s.oi_change = 6000;
        assert_eq!(oi_spike(&s, &c, &t()).unwrap().source, "kite");

        let mut c2 = ctx();
        c2.current_pcr = 0.3; // very extreme → PCR_EXTREME fires
        assert_eq!(pcr_extreme(&snap(), &c2, &t()).unwrap().source, "nse_hidden");
    }

    // 1. OI_SPIKE — fires at 5.1x, not at 4.9x.
    #[test]
    fn oi_spike_boundaries() {
        let mut s = snap();
        let mut c = ctx();
        c.oi_5d_avg = 1000.0;
        s.oi_change = 5100; // 5.1x
        assert!(oi_spike(&s, &c, &t()).is_some());
        s.oi_change = 4900; // 4.9x
        assert!(oi_spike(&s, &c, &t()).is_none());
    }

    // 2. OI_VELOCITY — index threshold.
    #[test]
    fn oi_velocity_fires_above_index_threshold() {
        let s = snap();
        let mut c = ctx();
        c.oi_velocity_lots_per_min = 100_001.0;
        assert!(oi_velocity(&s, &c, &t()).is_some());
        c.oi_velocity_lots_per_min = 99_999.0;
        assert!(oi_velocity(&s, &c, &t()).is_none());
    }

    // 3. OI_DRAIN.
    #[test]
    fn oi_drain_fires_above_rate() {
        let s = snap();
        let mut c = ctx();
        c.oi_drain_pct_per_hour = 50.1;
        assert!(oi_drain(&s, &c, &t()).is_some());
        c.oi_drain_pct_per_hour = 49.9;
        assert!(oi_drain(&s, &c, &t()).is_none());
    }

    // 4. PCR_EXTREME — tier_min=1 at 0.45, tier_min=0 at 0.38.
    #[test]
    fn pcr_extreme_tiers() {
        let s = snap();
        let mut c = ctx();
        c.current_pcr = 0.45;
        let e = pcr_extreme(&s, &c, &t()).unwrap();
        assert_eq!(e.tier_min, 1);
        c.current_pcr = 0.38;
        let e = pcr_extreme(&s, &c, &t()).unwrap();
        assert_eq!(e.tier_min, 0);
        c.current_pcr = 1.0; // neutral band
        assert!(pcr_extreme(&s, &c, &t()).is_none());
    }

    // 5. PCR_TREND.
    #[test]
    fn pcr_trend_fires_on_move() {
        let s = snap();
        let mut c = ctx();
        c.pcr_30min_ago = 1.0;
        c.current_pcr = 1.31; // delta 0.31 > 0.3
        assert!(pcr_trend(&s, &c, &t()).is_some());
        c.current_pcr = 1.2; // delta 0.2
        assert!(pcr_trend(&s, &c, &t()).is_none());
    }

    // 6. SWEEP.
    #[test]
    fn sweep_needs_strikes_and_fills() {
        let s = snap();
        let mut c = ctx();
        c.sweep_strikes_crossed = 3;
        c.sweep_fills = 5;
        assert!(sweep(&s, &c, &t()).is_some());
        c.sweep_fills = 4;
        assert!(sweep(&s, &c, &t()).is_none());
    }

    // 7. BLOCK_DEAL.
    #[test]
    fn block_deal_on_notional_ratio() {
        let s = snap();
        let mut c = ctx();
        c.block_daily_avg = 1_000_000.0;
        c.block_notional = 5_100_000.0; // 5.1x
        assert!(block_deal(&s, &c, &t()).is_some());
        c.block_notional = 4_900_000.0;
        assert!(block_deal(&s, &c, &t()).is_none());
    }

    // 8. BULK_DEAL.
    #[test]
    fn bulk_deal_on_share_pct() {
        let s = snap();
        let mut c = ctx();
        c.bulk_shares_pct = 0.51;
        assert!(bulk_deal(&s, &c, &t()).is_some());
        c.bulk_shares_pct = 0.49;
        assert!(bulk_deal(&s, &c, &t()).is_none());
    }

    // 9. GEX_FLIP — sign change required.
    #[test]
    fn gex_flip_on_sign_change() {
        let s = snap();
        let mut c = ctx();
        c.gex_prev = -500.0;
        c.gex_total = 500.0;
        assert!(gex_flip(&s, &c, &t()).is_some());
        c.gex_total = -200.0; // same sign
        assert!(gex_flip(&s, &c, &t()).is_none());
    }

    // 10. GEX_EXTREME.
    #[test]
    fn gex_extreme_on_percentile() {
        let s = snap();
        let mut c = ctx();
        c.gex_52w_percentile = 96.0;
        assert!(gex_extreme(&s, &c, &t()).is_some());
        c.gex_52w_percentile = 94.0;
        assert!(gex_extreme(&s, &c, &t()).is_none());
    }

    // 11. MAX_PAIN_DIVERGENCE — Nifty 200pt rule.
    #[test]
    fn max_pain_divergence_nifty_points() {
        let s = snap();
        let mut c = ctx();
        c.max_pain = 24_000.0;
        c.spot = 24_201.0; // 201 pts
        assert!(max_pain_divergence(&s, &c, &t()).is_some());
        c.spot = 24_199.0; // 199 pts
        assert!(max_pain_divergence(&s, &c, &t()).is_none());
    }

    // 12. INDIA_VIX_SPIKE — 10.5% fires, 9.5% does not.
    #[test]
    fn india_vix_spike_boundaries() {
        let s = snap();
        let mut c = ctx();
        c.india_vix = 18.0;
        c.vix_delta_15m = 10.5;
        assert!(india_vix_spike(&s, &c, &t()).is_some());
        c.vix_delta_15m = 9.5;
        assert!(india_vix_spike(&s, &c, &t()).is_none());
    }

    // 13. INDIA_VIX_THRESHOLD — crossing up through 20.
    #[test]
    fn india_vix_threshold_crossing() {
        let s = snap();
        let mut c = ctx();
        c.vix_prev = 19.5;
        c.india_vix = 20.1;
        assert!(india_vix_threshold(&s, &c, &t()).is_some());
        c.vix_prev = 20.1; // already above, no fresh cross
        c.india_vix = 20.5;
        assert!(india_vix_threshold(&s, &c, &t()).is_none());
    }

    // 14. IV_PERCENTILE_EXTREME.
    #[test]
    fn iv_extreme_high_and_low() {
        let s = snap();
        let mut c = ctx();
        c.iv_rank = 85.0;
        assert!(iv_percentile_extreme(&s, &c, &t()).is_some());
        c.iv_rank = 15.0;
        assert!(iv_percentile_extreme(&s, &c, &t()).is_some());
        c.iv_rank = 50.0;
        assert!(iv_percentile_extreme(&s, &c, &t()).is_none());
    }

    // 15. PUT_WRITING.
    #[test]
    fn put_writing_pe_oi_and_premium() {
        let mut s = snap();
        s.option_type = Some("PE".into());
        s.oi_change = 100;
        s.price_change_pct = 1.0;
        assert!(put_writing(&s, &ctx(), &t()).is_some());
        s.price_change_pct = -1.0; // premium falling
        assert!(put_writing(&s, &ctx(), &t()).is_none());
    }

    // 16. CALL_WRITING.
    #[test]
    fn call_writing_ce_oi_and_premium() {
        let mut s = snap();
        s.option_type = Some("CE".into());
        s.oi_change = 100;
        s.price_change_pct = 1.0;
        assert!(call_writing(&s, &ctx(), &t()).is_some());
        s.oi_change = -100; // OI falling
        assert!(call_writing(&s, &ctx(), &t()).is_none());
    }

    // 17. SHORT_COVER — OI down + price up 0.4%; not when flat.
    #[test]
    fn short_cover_oi_down_price_up() {
        let mut s = snap();
        s.oi_change = -500;
        s.price_change_pct = 0.4;
        assert!(short_cover(&s, &ctx(), &t()).is_some());
        s.price_change_pct = 0.0; // flat
        assert!(short_cover(&s, &ctx(), &t()).is_none());
    }

    // 18. LONG_UNWIND — OI down + price down 0.4%.
    #[test]
    fn long_unwind_oi_down_price_down() {
        let mut s = snap();
        s.oi_change = -500;
        s.price_change_pct = -0.4;
        assert!(long_unwind(&s, &ctx(), &t()).is_some());
        s.price_change_pct = -0.1; // too small
        assert!(long_unwind(&s, &ctx(), &t()).is_none());
    }

    // 19. FII_CAPITULATION.
    #[test]
    fn fii_capitulation_on_big_sell() {
        let s = snap();
        let mut c = ctx();
        c.fii_net_today = -3001.0;
        assert!(fii_capitulation(&s, &c, &t()).is_some());
        c.fii_net_today = -2999.0;
        assert!(fii_capitulation(&s, &c, &t()).is_none());
    }

    // 20. FII_ACCUMULATION — buy on a down day.
    #[test]
    fn fii_accumulation_on_down_day() {
        let s = snap();
        let mut c = ctx();
        c.fii_net_today = 2001.0;
        c.nifty_change_pct = -0.6; // down day
        assert!(fii_accumulation(&s, &c, &t()).is_some());
        c.nifty_change_pct = 0.3; // up day — not accumulation
        assert!(fii_accumulation(&s, &c, &t()).is_none());
    }

    // 21. INSIDER_BUY.
    #[test]
    fn insider_buy_flag() {
        let s = snap();
        let mut c = ctx();
        c.insider_buy = true;
        assert!(insider_buy(&s, &c, &t()).is_some());
        c.insider_buy = false;
        assert!(insider_buy(&s, &c, &t()).is_none());
    }

    // 22. DELIVERY_SPIKE.
    #[test]
    fn delivery_spike_ratio() {
        let s = snap();
        let mut c = ctx();
        c.delivery_30d_avg = 40.0;
        c.delivery_pct = 81.0; // > 2x
        assert!(delivery_spike(&s, &c, &t()).is_some());
        c.delivery_pct = 79.0;
        assert!(delivery_spike(&s, &c, &t()).is_none());
    }

    // 23. SECTOR_ROTATION.
    #[test]
    fn sector_rotation_flag() {
        let s = snap();
        let mut c = ctx();
        c.sector_rotation = true;
        assert!(sector_rotation(&s, &c, &t()).is_some());
    }

    // 24. EXPIRY_SETUP — index within 1 day.
    #[test]
    fn expiry_setup_index_only() {
        let mut s = snap();
        let mut c = ctx();
        c.days_to_expiry = 1;
        assert!(expiry_setup(&s, &c, &t()).is_some());
        c.days_to_expiry = 3;
        assert!(expiry_setup(&s, &c, &t()).is_none());
        c.days_to_expiry = 1;
        s.is_index = false; // stock — no index expiry setup
        assert!(expiry_setup(&s, &c, &t()).is_none());
    }

    // 25. YOUTUBE_SENTIMENT.
    #[test]
    fn youtube_sentiment_mentions() {
        let s = snap();
        let mut c = ctx();
        c.youtube_mentions = 3;
        assert!(youtube_sentiment(&s, &c, &t()).is_some());
        c.youtube_mentions = 2;
        assert!(youtube_sentiment(&s, &c, &t()).is_none());
    }

    // apply_confidence_multipliers never exceeds 100, across many inputs.
    #[test]
    fn confidence_multipliers_bounded() {
        let signal_types = ["OI_SPIKE", "SHORT_COVER", "LONG_UNWIND"]; // neutral, +1, -1
        for i in 0..1000u32 {
            let mut c = ctx();
            c.india_vix = 10.0 + (i % 30) as f64; // spans <13, mid, >20
            c.fii_net_today = (i % 7) as f64 - 3.0; // spans negative, zero, positive
            c.pcr_extreme = i % 3 == 0;
            c.days_to_expiry = (i % 5) as i16;
            let base = (i % 101) as f32; // 0..=100
            let st = signal_types[(i % 3) as usize];
            let out = apply_confidence_multipliers(base, st, &c, &t());
            assert!((0.0..=100.0).contains(&out), "out of range: {out}");
        }
    }

    // BUG-24 regression: a directionally-neutral signal (OI_SPIKE) is no longer
    // damped on FII flow — its multiplier is the neutral 1.0, not the old 0.85.
    #[test]
    fn neutral_signal_not_fii_damped() {
        let mut c = ctx();
        c.india_vix = 15.0; // neutral VIX band → vix_m = 1.0
        c.fii_net_today = 5000.0; // strong flow that previously couldn't help
        c.pcr_extreme = false;
        c.days_to_expiry = 7; // not near expiry
        let out = apply_confidence_multipliers(50.0, "OI_SPIKE", &c, &t());
        assert!((out - 50.0).abs() < 1e-4, "neutral signal damped: {out}");
    }

    // A bearish signal with aligned (negative) FII flow gets the aligned boost.
    #[test]
    fn aligned_signal_boosted() {
        let mut c = ctx();
        c.india_vix = 15.0;
        c.fii_net_today = -4000.0; // bearish flow aligns with LONG_UNWIND (dir -1)
        c.pcr_extreme = false;
        c.days_to_expiry = 7;
        let out = apply_confidence_multipliers(50.0, "LONG_UNWIND", &c, &t());
        assert!((out - 57.5).abs() < 1e-3, "expected 50*1.15=57.5, got {out}");
    }
}
