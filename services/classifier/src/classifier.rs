//! [`IndianFOClassifier`] — runs every one of the 25 signal checks against a
//! single [`SignalSnapshot`] + [`SignalContext`] and returns all that fired.

use crate::config::Thresholds;
use crate::models::{FlowEvent, SignalContext, SignalSnapshot};
use crate::signals;

/// All 25 checks as a fixed dispatch table. Order is the canonical signal
/// numbering (see CLAUDE.md). A tick can fire multiple signals at once.
type Check = fn(&SignalSnapshot, &SignalContext, &Thresholds) -> Option<FlowEvent>;

const CHECKS: [Check; 25] = [
    signals::oi_spike,              // 1
    signals::oi_velocity,           // 2
    signals::oi_drain,              // 3
    signals::pcr_extreme,           // 4
    signals::pcr_trend,             // 5
    signals::sweep,                 // 6
    signals::block_deal,            // 7
    signals::bulk_deal,             // 8
    signals::gex_flip,              // 9
    signals::gex_extreme,           // 10
    signals::max_pain_divergence,   // 11
    signals::india_vix_spike,       // 12
    signals::india_vix_threshold,   // 13
    signals::iv_percentile_extreme, // 14
    signals::put_writing,           // 15
    signals::call_writing,          // 16
    signals::short_cover,           // 17
    signals::long_unwind,           // 18
    signals::fii_capitulation,      // 19
    signals::fii_accumulation,      // 20
    signals::insider_buy,           // 21
    signals::delivery_spike,        // 22
    signals::sector_rotation,       // 23
    signals::expiry_setup,          // 24
    signals::youtube_sentiment,     // 25
];

pub struct IndianFOClassifier {
    thresholds: Thresholds,
}

impl IndianFOClassifier {
    pub fn new(thresholds: Thresholds) -> Self {
        Self { thresholds }
    }

    /// Run all 25 checks; return the [`FlowEvent`]s that fired (possibly empty).
    pub fn classify(&self, snap: &SignalSnapshot, ctx: &SignalContext) -> Vec<FlowEvent> {
        CHECKS
            .iter()
            .filter_map(|check| check(snap, ctx, &self.thresholds))
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A snapshot + context tuned so that *every one of the 25 signals* fires,
    /// proving each emits a well-formed FlowEvent (non-empty type + narrative).
    fn all_firing() -> (SignalSnapshot, SignalContext) {
        let snap = SignalSnapshot {
            token: 1,
            symbol: "NIFTY2461324000PE".into(),
            underlying: "NIFTY".into(),
            is_index: true,
            strike: Some(24000.0),
            option_type: Some("PE".into()),
            last_price: 120.0,
            open_interest: 5_000_000,
            oi_change: -600, // negative so SHORT_COVER/LONG_UNWIND can fire per-test
            price_change_pct: 0.5,
            timestamp_ms: 1_700_000_000_000,
        };
        let mut c = SignalContext::neutral();
        c.oi_5d_avg = 1000.0;
        c.oi_velocity_lots_per_min = 200_000.0;
        c.oi_drain_pct_per_hour = 80.0;
        c.current_pcr = 0.30;
        c.pcr_30min_ago = 1.0;
        c.sweep_strikes_crossed = 5;
        c.sweep_fills = 9;
        c.block_daily_avg = 1_000_000.0;
        c.block_notional = 9_000_000.0;
        c.bulk_shares_pct = 2.0;
        c.gex_prev = -500.0;
        c.gex_total = 800.0;
        c.gex_52w_percentile = 99.0;
        c.spot = 24_500.0;
        c.max_pain = 24_000.0;
        c.vix_delta_15m = 15.0;
        c.vix_prev = 14.0;
        c.india_vix = 22.0;
        c.iv_rank = 90.0;
        c.fii_net_today = -4000.0;
        c.nifty_change_pct = -1.0;
        c.insider_buy = true;
        c.delivery_pct = 90.0;
        c.delivery_30d_avg = 40.0;
        c.sector_rotation = true;
        c.youtube_mentions = 6;
        c.days_to_expiry = 1;
        (snap, c)
    }

    /// Run a pass, assert every emitted event is well-formed, and fold the fired
    /// signal types into `acc`.
    fn collect_into(
        clf: &IndianFOClassifier,
        snap: &SignalSnapshot,
        ctx: &SignalContext,
        acc: &mut std::collections::BTreeSet<String>,
    ) {
        for e in clf.classify(snap, ctx) {
            assert!(!e.signal_type.is_empty());
            assert!(!e.narrative.is_empty(), "empty narrative for {}", e.signal_type);
            assert!(e.confidence > 0.0 && e.confidence <= 100.0, "{}", e.signal_type);
            assert!(e.tier_min == 0 || e.tier_min == 1);
            acc.insert(e.signal_type);
        }
    }

    #[test]
    fn every_signal_can_fire_and_is_well_formed() {
        let clf = IndianFOClassifier::new(Thresholds::default());
        let mut fired = std::collections::BTreeSet::new();

        // Pass A: PE, OI down + price up → SHORT_COVER + the 20 context signals.
        let (snap, ctx) = all_firing();
        collect_into(&clf, &snap, &ctx, &mut fired);

        // Pass B: PE, OI up + price up → OI_SPIKE + PUT_WRITING.
        let (mut snap_b, ctx_b) = all_firing();
        snap_b.oi_change = 6000;
        collect_into(&clf, &snap_b, &ctx_b, &mut fired);

        // Pass C: CE, OI up + price up → CALL_WRITING.
        let (mut snap_c, ctx_c) = all_firing();
        snap_c.option_type = Some("CE".into());
        snap_c.oi_change = 6000;
        collect_into(&clf, &snap_c, &ctx_c, &mut fired);

        // Pass D: PE, OI down + price down → LONG_UNWIND.
        let (mut snap_d, ctx_d) = all_firing();
        snap_d.price_change_pct = -0.5;
        collect_into(&clf, &snap_d, &ctx_d, &mut fired);

        // Pass E: FII net buy on a down day → FII_ACCUMULATION (mutually exclusive
        // with FII_CAPITULATION, which the negative-FII passes above cover).
        let (snap_e, mut ctx_e) = all_firing();
        ctx_e.fii_net_today = 2500.0;
        collect_into(&clf, &snap_e, &ctx_e, &mut fired);

        let expected = [
            "OI_SPIKE",
            "OI_VELOCITY",
            "OI_DRAIN",
            "PCR_EXTREME",
            "PCR_TREND",
            "SWEEP",
            "BLOCK_DEAL",
            "BULK_DEAL",
            "GEX_FLIP",
            "GEX_EXTREME",
            "MAX_PAIN_DIVERGENCE",
            "INDIA_VIX_SPIKE",
            "INDIA_VIX_THRESHOLD",
            "IV_PERCENTILE_EXTREME",
            "PUT_WRITING",
            "CALL_WRITING",
            "SHORT_COVER",
            "LONG_UNWIND",
            "FII_CAPITULATION",
            "FII_ACCUMULATION",
            "INSIDER_BUY",
            "DELIVERY_SPIKE",
            "SECTOR_ROTATION",
            "EXPIRY_SETUP",
            "YOUTUBE_SENTIMENT",
        ];
        for sig in expected {
            assert!(fired.contains(sig), "signal never fired: {sig}");
        }
        assert_eq!(fired.len(), 25, "fired set: {fired:?}");
    }
}
