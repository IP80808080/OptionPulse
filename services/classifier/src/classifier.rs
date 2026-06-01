use chrono::{NaiveDate, Utc};
use uuid::Uuid;

use crate::config::ClassifierConfig;
use crate::event::{FlowEvent, RawEvent};

pub struct SideResult {
    pub side: &'static str,
    pub confidence: f32,
}

/// Infer whether the trade was buyer-initiated (ask), seller-initiated (bid),
/// or neutral (mid) from the bid/ask spread at trade time.
pub fn detect_side(raw: &RawEvent) -> SideResult {
    let spread = raw.ask - raw.bid;
    if spread <= 0.0 || raw.contracts == 0 {
        return SideResult { side: "mid", confidence: 0.0 };
    }

    let price = raw.premium_usd / (raw.contracts as f64 * 100.0);
    let mid = (raw.bid + raw.ask) / 2.0;
    let half_spread = spread / 2.0;
    let dist = price - mid;
    let confidence = ((dist.abs() / half_spread) as f32).clamp(0.0, 1.0);
    let side = if dist >= 0.0 { "ask" } else { "bid" };
    SideResult { side, confidence }
}

/// Classify the trade as sweep/block/single using both absolute thresholds
/// and the per-ticker normalisation score from [`TickerNormalizer`].
pub fn classify(
    raw: &RawEvent,
    cfg: &ClassifierConfig,
    norm_score: f32,
    side_confidence: f32,
) -> &'static str {
    // Block: large absolute premium OR unusually large relative to ticker EMA
    if raw.premium_usd >= cfg.block_threshold_usd || norm_score >= cfg.block_norm_score {
        return "block";
    }
    // Sweep: meaningful contract count + aggressive side + elevated relative to EMA
    if raw.contracts >= cfg.sweep_min_contracts
        && side_confidence >= cfg.sweep_min_confidence
        && norm_score >= cfg.sweep_norm_score
    {
        return "sweep";
    }
    "single"
}

pub fn is_zero_dte(expiry: &str) -> bool {
    NaiveDate::parse_from_str(expiry, "%Y-%m-%d")
        .map(|d| d == Utc::now().date_naive())
        .unwrap_or(false)
}

/// Full pipeline: classify a RawEvent and emit a FlowEvent.
/// `norm_score` comes from TickerNormalizer (updated before this call).
pub fn build_flow_event(raw: RawEvent, cfg: &ClassifierConfig, norm_score: f32) -> FlowEvent {
    let side_result = detect_side(&raw);
    let classification = classify(&raw, cfg, norm_score, side_result.confidence);
    let zero_dte = is_zero_dte(&raw.expiry);

    FlowEvent {
        id: Uuid::new_v4().to_string(),
        ts: Utc::now().to_rfc3339(),
        underlying: raw.underlying,
        expiry: raw.expiry,
        zero_dte,
        strike: raw.strike,
        right: raw.right,
        contracts: raw.contracts,
        premium_usd: raw.premium_usd,
        classification: classification.to_string(),
        side: side_result.side.to_string(),
        side_confidence: side_result.confidence,
        open_close: "unknown".to_string(),
        iv_percentile: 0.0,
        narrative: String::new(),
        is_simulated: raw.is_simulated,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::config::ClassifierConfig;
    use crate::event::RawEvent;

    fn cfg() -> ClassifierConfig {
        ClassifierConfig {
            brokers: vec!["localhost:9092".to_string()],
            raw_topic: "flow.raw".to_string(),
            events_topic: "flow.events".to_string(),
            block_threshold_usd: 500_000.0,
            block_norm_score: 5.0,
            sweep_min_contracts: 50,
            sweep_min_confidence: 0.35,
            sweep_norm_score: 1.5,
            clickhouse_url: "http://localhost:8123".to_string(),
            clickhouse_user: "default".to_string(),
            clickhouse_password: String::new(),
        }
    }

    fn raw(contracts: u32, premium_usd: f64, bid: f64, ask: f64) -> RawEvent {
        RawEvent {
            id: "t".into(),
            ts: "2024-01-01T00:00:00Z".into(),
            underlying: "SPY".into(),
            expiry: "2099-12-31".into(),
            strike: 400.0,
            right: "call".into(),
            contracts,
            premium_usd,
            bid,
            ask,
            exchange: "CBOE".into(),
            condition: "REGULAR".into(),
            is_simulated: true,
        }
    }

    #[test]
    fn block_by_abs_premium() {
        let r = raw(5, 600_000.0, 100.0, 102.0);
        assert_eq!(classify(&r, &cfg(), 1.0, 0.0), "block");
    }

    #[test]
    fn block_by_norm_score() {
        let r = raw(10, 50_000.0, 4.0, 6.0);
        // norm_score=6.0 exceeds block_norm_score=5.0
        assert_eq!(classify(&r, &cfg(), 6.0, 0.0), "block");
    }

    #[test]
    fn sweep_aggressive_buy() {
        // 100 contracts at ask, norm_score=2.0
        let contracts = 100u32;
        let ask = 10.0f64;
        let bid = 9.0f64;
        let premium = contracts as f64 * ask * 100.0; // price at ask
        let r = raw(contracts, premium, bid, ask);
        let side = detect_side(&r);
        assert_eq!(side.side, "ask");
        assert_eq!(classify(&r, &cfg(), 2.0, side.confidence), "sweep");
    }

    #[test]
    fn single_low_count() {
        let r = raw(5, 10_000.0, 4.0, 6.0);
        assert_eq!(classify(&r, &cfg(), 1.0, 1.0), "single");
    }

    #[test]
    fn single_mid_price() {
        // 100 contracts at mid → low confidence → not a sweep
        let contracts = 100u32;
        let bid = 4.0f64;
        let ask = 6.0f64;
        let mid = (bid + ask) / 2.0;
        let premium = contracts as f64 * mid * 100.0;
        let r = raw(contracts, premium, bid, ask);
        let side = detect_side(&r);
        assert!(side.confidence < 0.01);
        assert_eq!(classify(&r, &cfg(), 1.5, side.confidence), "single");
    }

    #[test]
    fn side_at_ask_full_confidence() {
        let contracts = 10u32;
        let ask = 5.0f64;
        let bid = 3.0f64;
        let premium = contracts as f64 * ask * 100.0;
        let r = raw(contracts, premium, bid, ask);
        let result = detect_side(&r);
        assert_eq!(result.side, "ask");
        assert!((result.confidence - 1.0).abs() < 0.001);
    }

    #[test]
    fn side_at_bid_full_confidence() {
        let contracts = 10u32;
        let ask = 5.0f64;
        let bid = 3.0f64;
        let premium = contracts as f64 * bid * 100.0;
        let r = raw(contracts, premium, bid, ask);
        let result = detect_side(&r);
        assert_eq!(result.side, "bid");
        assert!((result.confidence - 1.0).abs() < 0.001);
    }

    #[test]
    fn zero_dte_far_expiry() {
        assert!(!is_zero_dte("2099-12-31"));
    }
}
