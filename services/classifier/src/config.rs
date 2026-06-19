//! Runtime configuration: stream/topic wiring + secret-free connection strings
//! (B-SEC-1: credentials come from the environment, never hardcoded) and the
//! [`Thresholds`] table loaded from `config/thresholds.toml`.

use std::env;

use serde::Deserialize;

/// Connection + topic wiring, read from the environment with sensible defaults.
pub struct ClassifierConfig {
    pub brokers: Vec<String>,
    pub raw_topic: String,
    pub events_topic: String,
    pub clickhouse_url: String,
    pub clickhouse_user: String,
    pub clickhouse_password: String,
    pub valkey_url: String,
}

impl ClassifierConfig {
    pub fn from_env() -> Self {
        let brokers_str =
            env::var("REDPANDA_BROKERS").unwrap_or_else(|_| "redpanda:9092".to_string());
        Self {
            brokers: brokers_str.split(',').map(str::to_string).collect(),
            raw_topic: env::var("RAW_TOPIC").unwrap_or_else(|_| "flow.raw".to_string()),
            events_topic: env::var("EVENTS_TOPIC").unwrap_or_else(|_| "flow.events".to_string()),
            clickhouse_url: env::var("CLICKHOUSE_URL")
                .unwrap_or_else(|_| "http://clickhouse:8123".to_string()),
            clickhouse_user: env::var("CLICKHOUSE_USER").unwrap_or_else(|_| "default".to_string()),
            clickhouse_password: env::var("CLICKHOUSE_PASSWORD").unwrap_or_default(),
            valkey_url: env::var("VALKEY_URL").unwrap_or_else(|_| "redis://valkey:6379".to_string()),
        }
    }
}

/// All numeric signal thresholds. Defaults match `config/thresholds.toml`;
/// [`Thresholds::load`] overlays the file when present.
#[derive(Debug, Clone)]
pub struct Thresholds {
    pub oi_spike_multiplier: f64,
    pub oi_velocity_index_lots_per_min: f64,
    pub oi_velocity_stock_lots_per_min: f64,
    pub oi_drain_rate_pct_per_hour: f64,
    pub pcr_extreme_low: f64,
    pub pcr_extreme_high: f64,
    pub pcr_very_extreme_low: f64,
    pub pcr_very_extreme_high: f64,
    pub pcr_trend_delta_30min: f64,
    pub sweep_min_strikes_crossed: u32,
    pub sweep_min_fills: u32,
    pub block_notional_multiplier: f64,
    pub bulk_shares_pct: f64,
    pub gex_extreme_percentile: f64,
    pub max_pain_nifty_points: f64,
    pub max_pain_banknifty_points: f64,
    pub max_pain_stock_pct: f64,
    pub vix_spike_pct_15min: f64,
    pub vix_threshold_levels: Vec<f64>,
    pub iv_extreme_high_rank: f64,
    pub iv_extreme_low_rank: f64,
    pub fii_capitulation_crore: f64,
    pub fii_accumulation_crore: f64,
    pub fii_down_day_threshold_pct: f64,
    pub delivery_spike_multiplier: f64,
    pub positioning_price_move_pct: f64,
    pub expiry_setup_days_to_expiry: i16,
    pub sentiment_min_youtube_mentions: u32,
    // ── Confidence multipliers (P5.H2: externalised; shared with the Python
    // confidence engine + backtest). `version` is the config-drift counter
    // bumped by calibration (P5.G5). ──────────────────────────────────────────
    pub version: u32,
    pub confidence_vix_high: f64,
    pub confidence_vix_low: f64,
    pub confidence_vix_high_mult: f64,
    pub confidence_vix_low_mult: f64,
    pub confidence_fii_aligned_mult: f64,
    pub confidence_fii_opposed_mult: f64,
    pub confidence_fii_neutral_mult: f64,
    pub confidence_pcr_extreme_mult: f64,
    pub confidence_expiry_near_days: i16,
    pub confidence_expiry_near_mult: f64,
}

impl Default for Thresholds {
    fn default() -> Self {
        Self {
            oi_spike_multiplier: 5.0,
            oi_velocity_index_lots_per_min: 100_000.0,
            oi_velocity_stock_lots_per_min: 10_000.0,
            oi_drain_rate_pct_per_hour: 50.0,
            pcr_extreme_low: 0.5,
            pcr_extreme_high: 1.5,
            pcr_very_extreme_low: 0.4,
            pcr_very_extreme_high: 1.6,
            pcr_trend_delta_30min: 0.3,
            sweep_min_strikes_crossed: 3,
            sweep_min_fills: 5,
            block_notional_multiplier: 5.0,
            bulk_shares_pct: 0.5,
            gex_extreme_percentile: 95.0,
            max_pain_nifty_points: 200.0,
            max_pain_banknifty_points: 300.0,
            max_pain_stock_pct: 1.5,
            vix_spike_pct_15min: 10.0,
            vix_threshold_levels: vec![15.0, 20.0, 25.0, 30.0],
            iv_extreme_high_rank: 80.0,
            iv_extreme_low_rank: 20.0,
            fii_capitulation_crore: 3000.0,
            fii_accumulation_crore: 2000.0,
            fii_down_day_threshold_pct: -0.5,
            delivery_spike_multiplier: 2.0,
            positioning_price_move_pct: 0.3,
            expiry_setup_days_to_expiry: 1,
            sentiment_min_youtube_mentions: 3,
            version: 1,
            confidence_vix_high: 20.0,
            confidence_vix_low: 13.0,
            confidence_vix_high_mult: 1.2,
            confidence_vix_low_mult: 0.8,
            confidence_fii_aligned_mult: 1.15,
            confidence_fii_opposed_mult: 0.85,
            confidence_fii_neutral_mult: 1.0,
            confidence_pcr_extreme_mult: 1.2,
            confidence_expiry_near_days: 2,
            confidence_expiry_near_mult: 1.3,
        }
    }
}

/// TOML shape of `config/thresholds.toml`. Every section is optional so a
/// partial file overlays only the keys it sets.
#[derive(Debug, Default, Deserialize)]
struct ThresholdsFile {
    version: Option<u32>,
    oi: Option<OiSection>,
    pcr: Option<PcrSection>,
    sweep: Option<SweepSection>,
    deals: Option<DealsSection>,
    gex: Option<GexSection>,
    max_pain: Option<MaxPainSection>,
    vix: Option<VixSection>,
    iv: Option<IvSection>,
    fii: Option<FiiSection>,
    delivery: Option<DeliverySection>,
    positioning: Option<PositioningSection>,
    expiry: Option<ExpirySection>,
    sentiment: Option<SentimentSection>,
    confidence: Option<ConfidenceSection>,
}

/// `[confidence]` — the four compounding multipliers shared with the Python
/// confidence engine. Extra keys the Python side reads (paid/trial_confidence_min)
/// are ignored here by serde, since the Rust classifier does not gate by them.
#[derive(Debug, Deserialize)]
struct ConfidenceSection {
    vix_high: Option<f64>,
    vix_low: Option<f64>,
    vix_high_mult: Option<f64>,
    vix_low_mult: Option<f64>,
    fii_aligned_mult: Option<f64>,
    fii_opposed_mult: Option<f64>,
    fii_neutral_mult: Option<f64>,
    pcr_extreme_mult: Option<f64>,
    expiry_near_days: Option<i16>,
    expiry_near_mult: Option<f64>,
}

#[derive(Debug, Deserialize)]
struct OiSection {
    spike_multiplier: Option<f64>,
    velocity_index_lots_per_min: Option<f64>,
    velocity_stock_lots_per_min: Option<f64>,
    drain_rate_pct_per_hour: Option<f64>,
}

#[derive(Debug, Deserialize)]
struct PcrSection {
    extreme_low: Option<f64>,
    extreme_high: Option<f64>,
    very_extreme_low: Option<f64>,
    very_extreme_high: Option<f64>,
    trend_delta_30min: Option<f64>,
}

#[derive(Debug, Deserialize)]
struct SweepSection {
    min_strikes_crossed: Option<u32>,
    min_fills: Option<u32>,
}

#[derive(Debug, Deserialize)]
struct DealsSection {
    block_notional_multiplier: Option<f64>,
    bulk_shares_pct: Option<f64>,
}

#[derive(Debug, Deserialize)]
struct GexSection {
    extreme_percentile: Option<f64>,
}

#[derive(Debug, Deserialize)]
struct MaxPainSection {
    nifty_divergence_points: Option<f64>,
    banknifty_divergence_points: Option<f64>,
    stock_divergence_pct: Option<f64>,
}

#[derive(Debug, Deserialize)]
struct VixSection {
    spike_pct_15min: Option<f64>,
    threshold_levels: Option<Vec<f64>>,
}

#[derive(Debug, Deserialize)]
struct IvSection {
    extreme_high_rank: Option<f64>,
    extreme_low_rank: Option<f64>,
}

#[derive(Debug, Deserialize)]
struct FiiSection {
    capitulation_crore: Option<f64>,
    accumulation_crore: Option<f64>,
    down_day_threshold_pct: Option<f64>,
}

#[derive(Debug, Deserialize)]
struct DeliverySection {
    spike_multiplier: Option<f64>,
}

#[derive(Debug, Deserialize)]
struct PositioningSection {
    price_move_pct: Option<f64>,
}

#[derive(Debug, Deserialize)]
struct ExpirySection {
    setup_days_to_expiry: Option<i16>,
}

#[derive(Debug, Deserialize)]
struct SentimentSection {
    min_youtube_mentions: Option<u32>,
}

impl Thresholds {
    /// Start from defaults and overlay whatever the TOML at `path` provides.
    /// A missing or malformed file is logged and the defaults are used —
    /// the classifier never refuses to start over config.
    pub fn load(path: &str) -> Self {
        let mut t = Thresholds::default();
        let raw = match std::fs::read_to_string(path) {
            Ok(s) => s,
            Err(_) => return t,
        };
        let file: ThresholdsFile = match toml::from_str(&raw) {
            Ok(f) => f,
            Err(e) => {
                tracing::warn!("thresholds.toml parse failed ({e}); using defaults");
                return t;
            }
        };
        t.overlay(file);
        t
    }

    fn overlay(&mut self, f: ThresholdsFile) {
        set(&mut self.version, f.version);
        if let Some(s) = f.oi {
            set(&mut self.oi_spike_multiplier, s.spike_multiplier);
            set(&mut self.oi_velocity_index_lots_per_min, s.velocity_index_lots_per_min);
            set(&mut self.oi_velocity_stock_lots_per_min, s.velocity_stock_lots_per_min);
            set(&mut self.oi_drain_rate_pct_per_hour, s.drain_rate_pct_per_hour);
        }
        if let Some(s) = f.pcr {
            set(&mut self.pcr_extreme_low, s.extreme_low);
            set(&mut self.pcr_extreme_high, s.extreme_high);
            set(&mut self.pcr_very_extreme_low, s.very_extreme_low);
            set(&mut self.pcr_very_extreme_high, s.very_extreme_high);
            set(&mut self.pcr_trend_delta_30min, s.trend_delta_30min);
        }
        if let Some(s) = f.sweep {
            set(&mut self.sweep_min_strikes_crossed, s.min_strikes_crossed);
            set(&mut self.sweep_min_fills, s.min_fills);
        }
        if let Some(s) = f.deals {
            set(&mut self.block_notional_multiplier, s.block_notional_multiplier);
            set(&mut self.bulk_shares_pct, s.bulk_shares_pct);
        }
        if let Some(s) = f.gex {
            set(&mut self.gex_extreme_percentile, s.extreme_percentile);
        }
        if let Some(s) = f.max_pain {
            set(&mut self.max_pain_nifty_points, s.nifty_divergence_points);
            set(&mut self.max_pain_banknifty_points, s.banknifty_divergence_points);
            set(&mut self.max_pain_stock_pct, s.stock_divergence_pct);
        }
        if let Some(s) = f.vix {
            set(&mut self.vix_spike_pct_15min, s.spike_pct_15min);
            set(&mut self.vix_threshold_levels, s.threshold_levels);
        }
        if let Some(s) = f.iv {
            set(&mut self.iv_extreme_high_rank, s.extreme_high_rank);
            set(&mut self.iv_extreme_low_rank, s.extreme_low_rank);
        }
        if let Some(s) = f.fii {
            set(&mut self.fii_capitulation_crore, s.capitulation_crore);
            set(&mut self.fii_accumulation_crore, s.accumulation_crore);
            set(&mut self.fii_down_day_threshold_pct, s.down_day_threshold_pct);
        }
        if let Some(s) = f.delivery {
            set(&mut self.delivery_spike_multiplier, s.spike_multiplier);
        }
        if let Some(s) = f.positioning {
            set(&mut self.positioning_price_move_pct, s.price_move_pct);
        }
        if let Some(s) = f.expiry {
            set(&mut self.expiry_setup_days_to_expiry, s.setup_days_to_expiry);
        }
        if let Some(s) = f.sentiment {
            set(&mut self.sentiment_min_youtube_mentions, s.min_youtube_mentions);
        }
        if let Some(s) = f.confidence {
            set(&mut self.confidence_vix_high, s.vix_high);
            set(&mut self.confidence_vix_low, s.vix_low);
            set(&mut self.confidence_vix_high_mult, s.vix_high_mult);
            set(&mut self.confidence_vix_low_mult, s.vix_low_mult);
            set(&mut self.confidence_fii_aligned_mult, s.fii_aligned_mult);
            set(&mut self.confidence_fii_opposed_mult, s.fii_opposed_mult);
            set(&mut self.confidence_fii_neutral_mult, s.fii_neutral_mult);
            set(&mut self.confidence_pcr_extreme_mult, s.pcr_extreme_mult);
            set(&mut self.confidence_expiry_near_days, s.expiry_near_days);
            set(&mut self.confidence_expiry_near_mult, s.expiry_near_mult);
        }
    }
}

/// Overlay `value` onto `slot` only when the TOML supplied it.
fn set<T>(slot: &mut T, value: Option<T>) {
    if let Some(v) = value {
        *slot = v;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn defaults_match_spec() {
        let t = Thresholds::default();
        assert_eq!(t.oi_spike_multiplier, 5.0);
        assert_eq!(t.pcr_extreme_low, 0.5);
        assert_eq!(t.vix_threshold_levels, vec![15.0, 20.0, 25.0, 30.0]);
    }

    #[test]
    fn missing_file_returns_defaults() {
        let t = Thresholds::load("/nonexistent/thresholds.toml");
        assert_eq!(t.oi_spike_multiplier, 5.0);
    }

    #[test]
    fn partial_overlay_keeps_other_defaults() {
        let mut t = Thresholds::default();
        let f: ThresholdsFile = toml::from_str("[oi]\nspike_multiplier = 7.5\n").unwrap();
        t.overlay(f);
        assert_eq!(t.oi_spike_multiplier, 7.5); // overlaid
        assert_eq!(t.pcr_extreme_low, 0.5); // untouched default
    }

    #[test]
    fn ships_toml_parses_and_matches_defaults() {
        // The committed config/thresholds.toml must stay in sync with the defaults.
        let t = Thresholds::load(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/config/thresholds.toml"
        ));
        let d = Thresholds::default();
        assert_eq!(t.oi_spike_multiplier, d.oi_spike_multiplier);
        assert_eq!(t.sweep_min_fills, d.sweep_min_fills);
        assert_eq!(t.vix_threshold_levels, d.vix_threshold_levels);
        assert_eq!(t.fii_capitulation_crore, d.fii_capitulation_crore);
    }

    #[test]
    fn shipped_toml_loads_confidence_and_version() {
        // P5.H2 single-source: the committed toml carries the [confidence]
        // multipliers + a version, and they parse to the in-code defaults.
        let t = Thresholds::load(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/config/thresholds.toml"
        ));
        assert_eq!(t.version, 1);
        assert_eq!(t.confidence_vix_high, 20.0);
        assert_eq!(t.confidence_fii_aligned_mult, 1.15);
        assert_eq!(t.confidence_fii_opposed_mult, 0.85);
        assert_eq!(t.confidence_fii_neutral_mult, 1.0);
        assert_eq!(t.confidence_expiry_near_days, 2);
    }

    #[test]
    fn confidence_overlay_tunes_without_recompile() {
        let mut t = Thresholds::default();
        let f: ThresholdsFile =
            toml::from_str("version = 4\n[confidence]\nfii_aligned_mult = 1.25\n").unwrap();
        t.overlay(f);
        assert_eq!(t.version, 4); // bumped by a (simulated) calibration write
        assert_eq!(t.confidence_fii_aligned_mult, 1.25); // overlaid
        assert_eq!(t.confidence_fii_opposed_mult, 0.85); // untouched default
    }
}
