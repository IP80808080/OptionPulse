//! [`ContextProvider`] — fills a [`SignalContext`] from the same stores the
//! Python pipeline writes: ClickHouse (5-day OI average, from `flow.bhavcopy_daily`)
//! and Valkey (live VIX / PCR / FII net, written by `nse_hub`).
//!
//! Every read is best-effort and falls back to the neutral default on any error,
//! so the classifier never stalls on a slow or down dependency (B-AI-2 in spirit:
//! the hot path is never blocked by an auxiliary service).

use chrono::{Datelike, Utc, Weekday};

use crate::config::{ClassifierConfig, Thresholds};
use crate::models::{SignalContext, SignalSnapshot};

pub struct ContextProvider {
    http: reqwest::Client,
    clickhouse_url: String,
    ch_user: String,
    ch_password: String,
    valkey: Option<redis::aio::MultiplexedConnection>,
}

impl ContextProvider {
    /// Connect the auxiliary clients. A failed Valkey connection is logged and
    /// degraded to `None` (live context simply stays neutral).
    pub async fn connect(cfg: &ClassifierConfig) -> Self {
        let valkey = match redis::Client::open(cfg.valkey_url.clone()) {
            Ok(client) => match client.get_multiplexed_async_connection().await {
                Ok(conn) => Some(conn),
                Err(e) => {
                    tracing::warn!("valkey connect failed ({e}); live context disabled");
                    None
                }
            },
            Err(e) => {
                tracing::warn!("valkey url invalid ({e}); live context disabled");
                None
            }
        };

        Self {
            http: reqwest::Client::new(),
            clickhouse_url: cfg.clickhouse_url.clone(),
            ch_user: cfg.clickhouse_user.clone(),
            ch_password: cfg.clickhouse_password.clone(),
            valkey,
        }
    }

    /// Build the context for one snapshot. Pulls the symbol's 5-day OI average
    /// from ClickHouse and the live index metrics from Valkey. The `[pcr]`
    /// "very extreme" band is taken from `thresholds` (BUG-25 fix) so tuning the
    /// config — not a recompile — changes what counts as an extreme PCR.
    pub async fn load(&mut self, snap: &SignalSnapshot, thresholds: &Thresholds) -> SignalContext {
        let mut ctx = SignalContext::neutral();
        ctx.days_to_expiry = days_to_next_thursday();

        ctx.oi_5d_avg = self.oi_5d_avg(&snap.symbol).await.unwrap_or(0.0);

        if let Some(conn) = self.valkey.as_mut() {
            if let Some(v) = get_f64(conn, "live:vix").await {
                ctx.india_vix = v;
            }
            if let Some(v) = get_f64(conn, "live:vix_delta_15m").await {
                ctx.vix_delta_15m = v;
            }
            if let Some(v) = get_f64(conn, &format!("live:pcr:{}", snap.underlying)).await {
                ctx.current_pcr = v;
            }
            if let Some(v) = get_f64(conn, "live:fii_net:today").await {
                ctx.fii_net_today = v;
            }
        }

        ctx.pcr_extreme = ctx.current_pcr < thresholds.pcr_very_extreme_low
            || ctx.current_pcr > thresholds.pcr_very_extreme_high;
        ctx
    }

    /// `SELECT avg(open_interest) FROM flow.bhavcopy_daily WHERE symbol = ? AND date >= today()-5`.
    async fn oi_5d_avg(&self, symbol: &str) -> Option<f64> {
        let escaped = symbol.replace('\'', "");
        let query = format!(
            "SELECT avg(open_interest) FROM flow.bhavcopy_daily \
             WHERE symbol = '{escaped}' AND date >= today() - 5 FORMAT TabSeparated"
        );
        let resp = self
            .http
            .post(&self.clickhouse_url)
            .query(&[("query", query.as_str())])
            .basic_auth(&self.ch_user, Some(&self.ch_password))
            .send()
            .await
            .ok()?;
        if !resp.status().is_success() {
            return None;
        }
        let body = resp.text().await.ok()?;
        body.trim().parse::<f64>().ok()
    }
}

/// GET a Valkey key and parse it as f64; None on miss/error/parse-failure.
async fn get_f64(conn: &mut redis::aio::MultiplexedConnection, key: &str) -> Option<f64> {
    let raw: Option<String> = redis::cmd("GET")
        .arg(key)
        .query_async(conn)
        .await
        .ok()
        .flatten();
    raw?.trim().parse::<f64>().ok()
}

/// Days until the upcoming Thursday (index weekly expiry). 0 on Thursday itself.
fn days_to_next_thursday() -> i16 {
    let today = Utc::now().weekday().num_days_from_monday() as i16;
    let thursday = Weekday::Thu.num_days_from_monday() as i16;
    (thursday - today + 7) % 7
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn thursday_distance_in_range() {
        let d = days_to_next_thursday();
        assert!((0..=6).contains(&d));
    }
}
