//! Data contracts for the Indian F&O classifier.
//!
//! Three shapes:
//!
//! * [`RawTick`] — deserialised from Redpanda `flow.raw` (KiteConsumerService output).
//! * [`FlowEvent`] — serialised to Redpanda `flow.events`. Byte-for-byte the same JSON
//!   shape the Python emitters publish (`nse_hub._emit`, `option_chain.signals`), so
//!   every downstream consumer is uniform.
//! * [`SignalSnapshot`] / [`SignalContext`] — the pure inputs to every signal check.
//!
//! B-AI-1 / B-AI-3: narratives on [`FlowEvent`] are descriptive only and are built
//! exclusively from real classified fields — no fabricated numbers, no advice language.

use serde::{Deserialize, Serialize};

/// One tick off `flow.raw`. Matches the dict published by
/// `services/ingestion/kite_consumer.py::publish`.
#[derive(Debug, Clone, Deserialize)]
#[allow(dead_code)] // full wire contract; not every field drives a signal today
pub struct RawTick {
    #[serde(default)]
    pub source: String,
    pub instrument_token: u64,
    #[serde(default)]
    pub tradingsymbol: String,
    #[serde(default)]
    pub exchange: String,
    pub last_price: f64,
    /// KiteConsumerService emits `open_interest`; the older KiteAdapter path emits `oi`.
    #[serde(default, alias = "oi")]
    pub open_interest: i64,
    #[serde(default)]
    pub volume: i64,
    #[serde(default)]
    pub timestamp_ms: i64,
}

/// Canonical classified signal published to `flow.events`.
///
/// Field order and names match `services/ingestion/nse_hub.py::_emit` exactly so that
/// the Rust classifier and the Python NSE hub produce an indistinguishable event schema.
#[derive(Debug, Clone, Serialize)]
pub struct FlowEvent {
    pub event_id: String,
    pub timestamp_ms: i64,
    pub symbol: String,
    pub underlying_index: String,
    pub lot_size: i32,
    pub expiry_series: String,
    pub expiry_date: String,
    pub strike: f64,
    pub option_type: String,
    pub is_index: bool,
    pub oi_change: i64,
    pub oi_5d_avg: f64,
    pub pcr: f64,
    pub iv_rank: f64,
    pub signal_type: String,
    pub confidence: f32,
    pub india_vix: f64,
    pub fii_net_today: f64,
    pub max_pain: f64,
    pub gex_total: f64,
    pub days_to_expiry: i16,
    pub notional_inr: f64,
    pub narrative: String,
    pub tier_min: i32,
    /// Data-provenance tag for B-DATA-1 redistribution clearance (ADR-0023). Set by
    /// `signals::source_for` from the signal type: signals triggered by the Kite
    /// WebSocket feed carry `"kite"` and NSE-Bhavcopy-derived ones `"bhavcopy"`
    /// (both paid-cleared), while NSE-hidden-API-derived signals (PCR/VIX/max-pain/
    /// FII/deals) carry `"nse_hidden"` so the paid delivery allowlist blocks them.
    pub source: String,
}

/// Per-tick view a signal check sees: the raw tick plus the deltas the rolling
/// [`crate::state::InstrumentState`] computed against the previous tick, plus the
/// fields the symbol parser could recover. `strike` is `Option` and left `None`
/// unless reliably parsed — never fabricated (B-AI-3).
#[derive(Debug, Clone)]
#[allow(dead_code)] // token/last_price/open_interest carried for downstream + narratives
pub struct SignalSnapshot {
    pub token: u64,
    pub symbol: String,
    pub underlying: String,
    pub is_index: bool,
    pub strike: Option<f64>,
    /// "CE" | "PE" | None (future / cash).
    pub option_type: Option<String>,
    pub last_price: f64,
    pub open_interest: i64,
    /// OI delta vs the previous tick for this instrument (lots/contracts).
    pub oi_change: i64,
    /// Last-price change vs the previous tick, in percent.
    pub price_change_pct: f64,
    pub timestamp_ms: i64,
}

/// Market context a signal check needs that does not live on the tick itself.
/// In production [`crate::context::ContextProvider`] fills this from ClickHouse
/// (5-day OI / 30-day delivery averages, 52-week GEX percentile) and Valkey
/// (live PCR, VIX, FII net — written by the Python NSE hub). In tests it is
/// constructed directly. Every field is consumed by at least one signal.
#[derive(Debug, Clone)]
pub struct SignalContext {
    pub oi_5d_avg: f64,
    pub oi_velocity_lots_per_min: f64,
    pub oi_drain_pct_per_hour: f64,
    pub current_pcr: f64,
    pub pcr_30min_ago: f64,
    pub sweep_strikes_crossed: u32,
    pub sweep_fills: u32,
    pub block_notional: f64,
    pub block_daily_avg: f64,
    pub bulk_shares_pct: f64,
    pub gex_total: f64,
    pub gex_prev: f64,
    pub gex_52w_percentile: f64,
    pub spot: f64,
    pub max_pain: f64,
    pub vix_delta_15m: f64,
    pub india_vix: f64,
    /// India VIX 15 minutes ago — used to detect threshold crossings.
    pub vix_prev: f64,
    pub iv_rank: f64,
    pub fii_net_today: f64,
    pub nifty_change_pct: f64,
    pub insider_buy: bool,
    pub delivery_pct: f64,
    pub delivery_30d_avg: f64,
    pub sector_rotation: bool,
    pub youtube_mentions: u32,
    /// Calendar-derived days to the next index weekly expiry (Thursday).
    pub days_to_expiry: i16,
    /// True when the FII flow direction agrees with the signal's directional bias.
    pub fii_signal_aligned: bool,
    /// True when PCR sits in the "very extreme" band.
    pub pcr_extreme: bool,
}

impl SignalContext {
    /// Neutral context — every threshold un-triggered. Used as the base in tests
    /// and as the fallback when ClickHouse/Valkey are unreachable.
    pub fn neutral() -> Self {
        Self {
            oi_5d_avg: 0.0,
            oi_velocity_lots_per_min: 0.0,
            oi_drain_pct_per_hour: 0.0,
            current_pcr: 1.0,
            pcr_30min_ago: 1.0,
            sweep_strikes_crossed: 0,
            sweep_fills: 0,
            block_notional: 0.0,
            block_daily_avg: 0.0,
            bulk_shares_pct: 0.0,
            gex_total: 0.0,
            gex_prev: 0.0,
            gex_52w_percentile: 50.0,
            spot: 0.0,
            max_pain: 0.0,
            vix_delta_15m: 0.0,
            india_vix: 15.0,
            vix_prev: 15.0,
            iv_rank: 50.0,
            fii_net_today: 0.0,
            nifty_change_pct: 0.0,
            insider_buy: false,
            delivery_pct: 0.0,
            delivery_30d_avg: 0.0,
            sector_rotation: false,
            youtube_mentions: 0,
            days_to_expiry: 7,
            fii_signal_aligned: false,
            pcr_extreme: false,
        }
    }
}
