//! Best-effort parser for NSE/Kite F&O trading symbols.
//!
//! Kite symbols look like `BANKNIFTY24JUN48000CE`, `NIFTY2461324000CE`,
//! `RELIANCE24JUN2800PE`, `NIFTY24JUNFUT`. We only recover what is *unambiguous*
//! from the symbol alone — the underlying name and the option right (CE/PE).
//! Strike and expiry are deliberately NOT inferred here: the weekly encoding
//! (`YY M DD STRIKE`) cannot be split from the symbol without the instrument
//! master, and B-AI-3 forbids fabricating numbers. Precise strike/expiry come
//! from the instrument registry at enrichment time.

/// Index underlyings (used to set `is_index`). Mirrors the Python
/// `INDEX_SYMBOLS` set in the ingestion layer.
pub const INDEX_SYMBOLS: [&str; 4] = ["NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"];

/// Parsed pieces of a trading symbol.
pub struct ParsedSymbol {
    pub underlying: String,
    pub is_index: bool,
    /// "CE" | "PE" | None (futures / cash).
    pub option_type: Option<String>,
}

/// Parse the leading alphabetic underlying and the CE/PE suffix.
pub fn parse(tradingsymbol: &str) -> ParsedSymbol {
    let s = tradingsymbol.trim().to_uppercase();

    let option_type = if s.ends_with("CE") {
        Some("CE".to_string())
    } else if s.ends_with("PE") {
        Some("PE".to_string())
    } else {
        None
    };

    // Underlying = leading run of ASCII letters (stops at the first digit).
    let underlying: String = s.chars().take_while(|c| c.is_ascii_alphabetic()).collect();
    let is_index = INDEX_SYMBOLS.contains(&underlying.as_str());

    ParsedSymbol {
        underlying,
        is_index,
        option_type,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn index_weekly_call() {
        let p = parse("NIFTY2461324000CE");
        assert_eq!(p.underlying, "NIFTY");
        assert!(p.is_index);
        assert_eq!(p.option_type.as_deref(), Some("CE"));
    }

    #[test]
    fn index_monthly_put() {
        let p = parse("BANKNIFTY24JUN48000PE");
        assert_eq!(p.underlying, "BANKNIFTY");
        assert!(p.is_index);
        assert_eq!(p.option_type.as_deref(), Some("PE"));
    }

    #[test]
    fn stock_option_is_not_index() {
        let p = parse("RELIANCE24JUN2800CE");
        assert_eq!(p.underlying, "RELIANCE");
        assert!(!p.is_index);
        assert_eq!(p.option_type.as_deref(), Some("CE"));
    }

    #[test]
    fn future_has_no_option_type() {
        let p = parse("NIFTY24JUNFUT");
        assert_eq!(p.underlying, "NIFTY");
        assert!(p.is_index);
        assert_eq!(p.option_type, None);
    }
}
