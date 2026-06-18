//! op-classifier-india — Redpanda consumer of `flow.raw`, producer of `flow.events`.
//!
//! For each tick: fold it into per-instrument rolling state to get OI/price
//! deltas, load market context (ClickHouse + Valkey), run all 25 signal checks,
//! and publish every fired [`FlowEvent`] to `flow.events` keyed by symbol.

mod classifier;
mod config;
mod context;
mod models;
mod signals;
mod state;
mod symbol;

use std::sync::Arc;

use anyhow::{Context, Result};
use config::{ClassifierConfig, Thresholds};
use context::ContextProvider;
use futures::StreamExt;
use models::RawTick;
use rskafka::client::consumer::{StartOffset, StreamConsumerBuilder};
use rskafka::client::partition::{Compression, UnknownTopicHandling};
use rskafka::client::ClientBuilder;
use rskafka::record::Record;
use tracing::{error, info, warn};

use classifier::IndianFOClassifier;
use state::InstrumentState;

/// Location of the externalised thresholds table.
const THRESHOLDS_PATH: &str = "config/thresholds.toml";

#[tokio::main]
async fn main() -> Result<()> {
    let filter = tracing_subscriber::EnvFilter::try_from_env("LOG_LEVEL")
        .unwrap_or_else(|_| tracing_subscriber::EnvFilter::new("info"));
    tracing_subscriber::fmt().with_env_filter(filter).init();

    let cfg = Arc::new(ClassifierConfig::from_env());
    info!(
        brokers = ?cfg.brokers,
        raw_topic = %cfg.raw_topic,
        events_topic = %cfg.events_topic,
        clickhouse_url = %cfg.clickhouse_url,
        "op-classifier-india starting"
    );

    if let Err(e) = run(&cfg).await {
        error!("classifier error: {:#}", e);
        std::process::exit(1);
    }
    Ok(())
}

async fn run(cfg: &Arc<ClassifierConfig>) -> Result<()> {
    let thresholds = Thresholds::load(THRESHOLDS_PATH);
    let clf = IndianFOClassifier::new(thresholds.clone());
    let mut state = InstrumentState::new();
    let mut ctx_provider = ContextProvider::connect(cfg).await;

    let client = ClientBuilder::new(cfg.brokers.clone())
        .build()
        .await
        .context("connect to Redpanda — is `docker compose up -d redpanda` running?")?;
    let client = Arc::new(client);

    let consumer_partition = Arc::new(
        client
            .partition_client(cfg.raw_topic.clone(), 0, UnknownTopicHandling::Retry)
            .await
            .context("get partition client for raw_topic")?,
    );

    let producer_partition = Arc::new(
        client
            .partition_client(cfg.events_topic.clone(), 0, UnknownTopicHandling::Retry)
            .await
            .context("get partition client for events_topic")?,
    );

    info!("connected — consuming {}", cfg.raw_topic);

    let mut stream =
        StreamConsumerBuilder::new(Arc::clone(&consumer_partition), StartOffset::Latest)
            .with_max_wait_ms(500)
            .build();

    while let Some(msg) = stream.next().await {
        let (record_and_offset, _high_watermark) = match msg {
            Ok(r) => r,
            Err(e) => {
                error!("consumer recv error: {}", e);
                continue;
            }
        };

        let payload = match record_and_offset.record.value {
            Some(v) => v,
            None => continue,
        };

        let tick: RawTick = match serde_json::from_slice(&payload) {
            Ok(e) => e,
            Err(e) => {
                warn!("deserialize RawTick failed: {}", e);
                continue;
            }
        };

        let snap = state.snapshot(&tick);
        let ctx = ctx_provider.load(&snap, &thresholds).await;
        let events = clf.classify(&snap, &ctx);

        for ev in &events {
            info!(
                signal = %ev.signal_type,
                symbol = %ev.symbol,
                confidence = ev.confidence,
                tier_min = ev.tier_min,
                "signal"
            );
            let out_bytes = match serde_json::to_vec(ev) {
                Ok(b) => b,
                Err(e) => {
                    error!("serialize FlowEvent failed: {}", e);
                    continue;
                }
            };
            let record = Record {
                key: Some(ev.symbol.clone().into_bytes()),
                value: Some(out_bytes),
                headers: Default::default(),
                timestamp: chrono::Utc::now(),
            };
            if let Err(e) = producer_partition
                .produce(vec![record], Compression::NoCompression)
                .await
            {
                error!("publish FlowEvent failed: {}", e);
            }
        }
    }

    Ok(())
}
