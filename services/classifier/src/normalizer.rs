use std::collections::HashMap;

/// EMA decay factor: each new observation counts for 10% of the new average.
const EMA_ALPHA: f64 = 0.1;
/// Require this many samples before using the per-ticker EMA for classification.
const MIN_SAMPLES: u32 = 5;

/// Per-ticker rolling state used to normalise premium_usd relative to
/// the ticker's own historical activity. This makes block/sweep thresholds
/// scale with liquidity rather than using one-size-fits-all absolutes:
/// a $100k trade is noise on SPY but significant on a small-cap.
pub struct TickerNormalizer {
    ema: HashMap<String, f64>,
    counts: HashMap<String, u32>,
}

impl TickerNormalizer {
    pub fn new() -> Self {
        Self {
            ema: HashMap::new(),
            counts: HashMap::new(),
        }
    }

    /// Update EMA for `ticker` with `premium_usd` and return a normalisation
    /// score: how many multiples of the running EMA the current trade is.
    /// Returns 1.0 when there is not yet enough history.
    pub fn update_and_score(&mut self, ticker: &str, premium_usd: f64) -> f32 {
        let count = self.counts.entry(ticker.to_string()).or_insert(0);
        *count += 1;

        let ema = self.ema.entry(ticker.to_string()).or_insert(premium_usd);
        let score = if *count >= MIN_SAMPLES && *ema > 0.0 {
            (premium_usd / *ema) as f32
        } else {
            1.0
        };

        *ema = EMA_ALPHA * premium_usd + (1.0 - EMA_ALPHA) * *ema;
        score
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn returns_neutral_until_warmed_up() {
        let mut n = TickerNormalizer::new();
        for _ in 0..4 {
            assert_eq!(n.update_and_score("SPY", 100_000.0), 1.0);
        }
    }

    #[test]
    fn large_spike_scores_above_one() {
        let mut n = TickerNormalizer::new();
        for _ in 0..10 {
            n.update_and_score("SPY", 50_000.0);
        }
        let score = n.update_and_score("SPY", 500_000.0);
        assert!(score > 3.0, "spike should score well above 1.0, got {score}");
    }
}
