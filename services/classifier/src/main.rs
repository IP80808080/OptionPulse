mod classifier;
mod config;
mod event;
mod normalizer;
mod sink;

use anyhow::{Context, Result};
use config::ClassifierConfig;
use event::RawEvent;
use futures::StreamExt;
use normalizer::TickerNormalizer;
use rskafka::client::consumer::{StartOffset, StreamConsumerBuilder};
use rskafka::client::partition::{Compression, UnknownTopicHandling};
use rskafka::client::ClientBuilder;
use rskafka::record::Record;
use sink::ClickHouseSink;
use std::sync::Arc;
use tracing::{error, info, warn};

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
        "classifier starting"
    );

    if let Err(e) = run(&cfg).await {
        error!("classifier error: {:#}", e);
        std::process::exit(1);
    }
    Ok(())
}

async fn run(cfg: &Arc<ClassifierConfig>) -> Result<()> {
    let ch_sink = ClickHouseSink::new(&cfg.clickhouse_url, &cfg.clickhouse_user, &cfg.clickhouse_password);

    let client = ClientBuilder::new(cfg.brokers.clone())
        .build()
        .await
        .context("connect to Redpanda — is `docker compose up -d redpanda` running?")?;
    let client = Arc::new(client);

    let consumer_partition = Arc::new(
        client
            .partition_client(
                cfg.raw_topic.clone(),
                0,
                UnknownTopicHandling::Retry,
            )
            .await
            .context("get partition client for raw_topic")?,
    );

    let producer_partition = Arc::new(
        client
            .partition_client(
                cfg.events_topic.clone(),
                0,
                UnknownTopicHandling::Retry,
            )
            .await
            .context("get partition client for events_topic")?,
    );

    info!("connected — consuming {}", cfg.raw_topic);

    let mut stream =
        StreamConsumerBuilder::new(Arc::clone(&consumer_partition), StartOffset::Latest)
            .with_max_wait_ms(500)
            .build();

    let mut normalizer = TickerNormalizer::new();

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

        let raw: RawEvent = match serde_json::from_slice(&payload) {
            Ok(e) => e,
            Err(e) => {
                warn!("deserialize RawEvent failed: {}", e);
                continue;
            }
        };

        let underlying = raw.underlying.clone();
        let norm_score = normalizer.update_and_score(&underlying, raw.premium_usd);
        let flow_event = classifier::build_flow_event(raw, cfg, norm_score);

        info!(
            id = %flow_event.id,
            ticker = %underlying,
            classification = %flow_event.classification,
            side = %flow_event.side,
            confidence = flow_event.side_confidence,
            premium_usd = flow_event.premium_usd,
            norm_score,
            "classified"
        );

        let out_bytes = match serde_json::to_vec(&flow_event) {
            Ok(b) => b,
            Err(e) => {
                error!("serialize FlowEvent failed: {}", e);
                continue;
            }
        };

        let record = Record {
            key: Some(underlying.into_bytes()),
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

        if let Err(e) = ch_sink.insert(&flow_event).await {
            error!("clickhouse insert failed: {}", e);
        }
    }

    Ok(())
}
