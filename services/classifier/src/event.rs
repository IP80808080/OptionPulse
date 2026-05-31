use serde::{Deserialize, Serialize};

/// Matches the JSON shape written by services/ingestion/transform.py.
#[derive(Debug, Deserialize)]
#[allow(dead_code)] // fields deserialized from JSON; subset used by classifier today
pub struct RawEvent {
    pub id: String,
    pub ts: String,
    pub underlying: String,
    pub expiry: String, // "YYYY-MM-DD"
    pub strike: f64,
    pub right: String, // "call" | "put"
    pub contracts: u32,
    pub premium_usd: f64,
    pub bid: f64,
    pub ask: f64,
    pub exchange: String,
    pub condition: String,
    pub is_simulated: bool,
}

/// Canonical classified event. Matches flow.events ClickHouse schema and proto/flow.proto.
/// Fields iv_percentile and narrative are empty/zero here; enrichment (S2.1/S2.2) fills them.
#[derive(Debug, Serialize)]
pub struct FlowEvent {
    pub id: String,
    pub ts: String,
    pub underlying: String,
    pub expiry: String,
    pub zero_dte: bool,
    pub strike: f64,
    pub right: String,
    pub contracts: u32,
    pub premium_usd: f64,
    pub classification: String, // "sweep" | "block" | "single"
    pub side: String,           // "bid" | "ask" | "mid"
    pub side_confidence: f32,
    pub open_close: String, // "unknown" until enrichment
    pub iv_percentile: f32, // 0.0 until enrichment (S2.1)
    pub narrative: String,  // "" until enrichment (S2.2)
    pub is_simulated: bool,
}
