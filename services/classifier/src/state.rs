//! Per-instrument rolling state.
//!
//! `flow.raw` carries only the current OI and last price per tick, but most
//! positioning signals (OI_SPIKE, SHORT_COVER, PUT_WRITING, ...) are defined on
//! the *change* since the previous tick. This holds the last seen (OI, price)
//! per instrument token and turns each incoming [`RawTick`] into a
//! [`SignalSnapshot`] carrying `oi_change` and `price_change_pct`.

use std::collections::HashMap;

use crate::models::{RawTick, SignalSnapshot};
use crate::symbol;

#[derive(Clone, Copy)]
struct Last {
    open_interest: i64,
    last_price: f64,
}

/// Rolling map token -> last observation. Single-threaded, owned by the consume loop.
pub struct InstrumentState {
    last: HashMap<u64, Last>,
}

impl InstrumentState {
    pub fn new() -> Self {
        Self {
            last: HashMap::new(),
        }
    }

    /// Fold `tick` into the rolling state and return the derived snapshot.
    /// The first tick for a token reports zero change (no prior baseline).
    pub fn snapshot(&mut self, tick: &RawTick) -> SignalSnapshot {
        let prev = self.last.get(&tick.instrument_token).copied();

        let oi_change = match prev {
            Some(p) => tick.open_interest - p.open_interest,
            None => 0,
        };
        let price_change_pct = match prev {
            Some(p) if p.last_price > 0.0 => {
                (tick.last_price - p.last_price) / p.last_price * 100.0
            }
            _ => 0.0,
        };

        self.last.insert(
            tick.instrument_token,
            Last {
                open_interest: tick.open_interest,
                last_price: tick.last_price,
            },
        );

        let parsed = symbol::parse(&tick.tradingsymbol);
        SignalSnapshot {
            token: tick.instrument_token,
            symbol: tick.tradingsymbol.clone(),
            underlying: parsed.underlying,
            is_index: parsed.is_index,
            strike: None, // never fabricated from the symbol (B-AI-3)
            option_type: parsed.option_type,
            last_price: tick.last_price,
            open_interest: tick.open_interest,
            oi_change,
            price_change_pct,
            timestamp_ms: tick.timestamp_ms,
        }
    }
}

impl Default for InstrumentState {
    fn default() -> Self {
        Self::new()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn tick(token: u64, symbol: &str, oi: i64, price: f64) -> RawTick {
        RawTick {
            source: "kite".into(),
            instrument_token: token,
            tradingsymbol: symbol.into(),
            exchange: "NFO".into(),
            last_price: price,
            open_interest: oi,
            volume: 0,
            timestamp_ms: 0,
        }
    }

    #[test]
    fn first_tick_has_zero_change() {
        let mut st = InstrumentState::new();
        let snap = st.snapshot(&tick(1, "NIFTY2461324000CE", 1000, 100.0));
        assert_eq!(snap.oi_change, 0);
        assert_eq!(snap.price_change_pct, 0.0);
    }

    #[test]
    fn second_tick_reports_delta() {
        let mut st = InstrumentState::new();
        st.snapshot(&tick(1, "NIFTY2461324000CE", 1000, 100.0));
        let snap = st.snapshot(&tick(1, "NIFTY2461324000CE", 1500, 110.0));
        assert_eq!(snap.oi_change, 500);
        assert!((snap.price_change_pct - 10.0).abs() < 1e-9);
    }

    #[test]
    fn tokens_are_independent() {
        let mut st = InstrumentState::new();
        st.snapshot(&tick(1, "NIFTY2461324000CE", 1000, 100.0));
        let other = st.snapshot(&tick(2, "BANKNIFTY24JUN48000PE", 2000, 50.0));
        assert_eq!(other.oi_change, 0);
        assert_eq!(other.underlying, "BANKNIFTY");
    }
}
