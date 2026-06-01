use anyhow::Result;
use reqwest::Client;
use serde::Serialize;

use crate::event::FlowEvent;

pub struct ClickHouseSink {
    client: Client,
    base_url: String,
    user: String,
    password: String,
}

/// Row shape for ClickHouse JSONEachRow insert into flow.events.
/// Maps Rust types to what the schema expects: bool → u8, enums as string names.
#[derive(Serialize)]
struct FlowRow<'a> {
    id: &'a str,
    ts: &'a str,
    underlying: &'a str,
    expiry: &'a str,
    zero_dte: u8,
    strike: f64,
    right: &'a str,
    contracts: u32,
    premium_usd: f64,
    classification: &'a str,
    side: &'a str,
    side_confidence: f32,
    open_close: &'a str,
    iv_percentile: f32,
    narrative: &'a str,
}

impl ClickHouseSink {
    pub fn new(url: &str, user: &str, password: &str) -> Self {
        Self {
            client: Client::new(),
            base_url: url.to_string(),
            user: user.to_string(),
            password: password.to_string(),
        }
    }

    pub async fn insert(&self, ev: &FlowEvent) -> Result<()> {
        let row = FlowRow {
            id: &ev.id,
            ts: &ev.ts,
            underlying: &ev.underlying,
            expiry: &ev.expiry,
            zero_dte: ev.zero_dte as u8,
            strike: ev.strike,
            right: &ev.right,
            contracts: ev.contracts,
            premium_usd: ev.premium_usd,
            classification: &ev.classification,
            side: &ev.side,
            side_confidence: ev.side_confidence,
            open_close: &ev.open_close,
            iv_percentile: ev.iv_percentile,
            narrative: &ev.narrative,
        };

        let body = serde_json::to_vec(&row)?;
        let resp = self
            .client
            .post(&self.base_url)
            .query(&[("query", "INSERT INTO flow.events FORMAT JSONEachRow")])
            .basic_auth(&self.user, Some(&self.password))
            .body(body)
            .send()
            .await?;

        if !resp.status().is_success() {
            let status = resp.status();
            let text = resp.text().await.unwrap_or_default();
            anyhow::bail!("ClickHouse insert failed ({}): {}", status, text);
        }

        Ok(())
    }
}
