use std::env;

pub struct ClassifierConfig {
    pub brokers: Vec<String>,
    pub raw_topic: String,
    pub events_topic: String,
    /// Absolute USD threshold above which a trade is always classified as a block.
    pub block_threshold_usd: f64,
    /// Normalizer ratio above which a trade is classified as a block (e.g. 5× ticker EMA).
    pub block_norm_score: f32,
    /// Minimum contracts for sweep eligibility.
    pub sweep_min_contracts: u32,
    /// Minimum side confidence (0–1) for sweep classification.
    pub sweep_min_confidence: f32,
    /// Minimum normalizer ratio for sweep eligibility.
    pub sweep_norm_score: f32,
    /// ClickHouse HTTP base URL (e.g. http://clickhouse:8123).
    pub clickhouse_url: String,
    pub clickhouse_user: String,
    pub clickhouse_password: String,
}

impl ClassifierConfig {
    pub fn from_env() -> Self {
        let brokers_str =
            env::var("REDPANDA_BROKERS").unwrap_or_else(|_| "redpanda:9092".to_string());
        Self {
            brokers: brokers_str.split(',').map(str::to_string).collect(),
            raw_topic: env::var("RAW_TOPIC").unwrap_or_else(|_| "flow.raw".to_string()),
            events_topic: env::var("EVENTS_TOPIC").unwrap_or_else(|_| "flow.events".to_string()),
            block_threshold_usd: parse_env("BLOCK_THRESHOLD_USD", 500_000.0),
            block_norm_score: parse_env("BLOCK_NORM_SCORE", 5.0),
            sweep_min_contracts: parse_env("SWEEP_MIN_CONTRACTS", 50u32),
            sweep_min_confidence: parse_env("SWEEP_MIN_CONFIDENCE", 0.35),
            sweep_norm_score: parse_env("SWEEP_NORM_SCORE", 1.5),
            clickhouse_url: env::var("CLICKHOUSE_URL")
                .unwrap_or_else(|_| "http://clickhouse:8123".to_string()),
            clickhouse_user: env::var("CLICKHOUSE_USER")
                .unwrap_or_else(|_| "default".to_string()),
            clickhouse_password: env::var("CLICKHOUSE_PASSWORD").unwrap_or_default(),
        }
    }
}

fn parse_env<T: std::str::FromStr>(key: &str, default: T) -> T {
    env::var(key).ok().and_then(|s| s.parse().ok()).unwrap_or(default)
}
