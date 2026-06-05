# JUGAAD — The Clever Data Stack

> **"Jugaad"** (जुगाड़) — the Indian concept of creative resourcefulness: doing more with less
> through clever, frugal workarounds. The spirit of using what is available, legally and cleverly,
> to achieve what others spend lakhs trying to buy.

> **Status:** 🟢 Active · **Owned by:** `docs/JUGAAD.md` · **Governs:** all unconventional data
> source decisions for OptionPulse · **Related:** PRB-002, PRB-003, BOUNDARIES.md (B-DATA-1)

---

## Philosophy

Every rupee saved on data infrastructure is a rupee of margin. Commercial F&O intelligence
platforms spend ₹5–10 lakh/month on data vendors — Bloomberg terminals, TrueData feeds,
Sensibull option chain APIs, Reuters news, Brandwatch social sentiment — to replicate what is
available for free through legal, publicly accessible, or open-source channels.

OptionPulse achieves parity through six strategies:

1. **Multi-broker API multiplier:** Open free accounts at five brokers; use all five APIs
   simultaneously for combined rate limits, redundancy, and zero single point of failure.
2. **NSE hidden JSON APIs:** NSE's own web app loads its data from undocumented JSON endpoints.
   These are publicly accessible, widely used by open-source projects, and require only a session
   cookie.
3. **Free API tier stacking:** Free API tiers are per-account, not per-person. Multiple accounts
   (multiple email addresses) = multiplied rate limits, legally.
4. **YouTube transcript intelligence:** YouTube serves its own transcripts publicly. The
   `youtube-transcript-api` Python library (MIT) extracts real-time TV channel intelligence from
   ET Now, Zee Business, and CNBC-TV18 at zero cost.
5. **Telegram public channel monitoring:** Reading public Telegram channels with Telethon is
   completely legal. No auth bypass, no private groups — only observing publicly broadcast
   messages.
6. **Alternative and unconventional data:** Government portals (POSOCO, IMD, NPCI, gem.gov.in,
   MCA21) and free-tier tracking services provide economic signals unavailable to most platforms.

The combined result: a data stack that exceeds what commercial platforms charge ₹80,000+/month
for, at a recurring cost of approximately ₹0/month beyond one Zerodha trading account.

---

## Section 1: Multi-Broker API Multiplier

### Strategy

Open trading accounts at all major Indian discount brokers. Each account comes with free API
access. Use all five simultaneously:

- **Combined rate limits:** 5× what any single broker allows.
- **Redundancy:** If Kite WebSocket disconnects (NSE maintenance, rate limiting), Upstox takes
  over within seconds. No missed ticks, no feed gaps.
- **Instrument coverage:** Each broker's API covers different instruments at different depths.
  Combining them eliminates coverage gaps.
- **Failover hierarchy:** Kite → Upstox → Dhan → Fyers → Angel One.

The total account opening cost is ₹0 for all five (discount brokers have no account fees).
The only cost: the brokerage per trade on your personal trading account, which you would pay
anyway as a trader.

---

### Broker 1: Zerodha Kite Connect (Primary)

**Account opening:**
- URL: https://zerodha.com/open-account
- Time: 1–2 days (Aadhaar-based instant KYC available)
- Cost: ₹0 account opening, ₹0 API access fee for account holders

**API access:**
- SDK: `pip install kiteconnect`
- PyPI: `kiteconnect` (official Zerodha SDK)
- API key generation: https://developers.kite.trade → Create new app → `api_key` + `api_secret`
- Documentation: https://kite.trade/docs/connect/v3/

**Rate limits:**
- REST API: 3 requests/second per `api_key`
- WebSocket: Up to 3,000 instruments per WebSocket connection
- Historical data: 60 requests/minute
- Order API: 200 orders/day (irrelevant — we do not trade)

**Best use case:**
- Primary real-time feed via WebSocket (`KiteTicker`)
- Option chain snapshots via `instruments()` + `ltp()`
- Historical daily OHLCV for backtesting
- The only broker with 3,000-instrument WebSocket subscriptions in one connection

**Failover order:** PRIMARY — always try Kite first.

**Session management:**
- Access token expires daily at 6:00 AM IST
- Automate daily re-login via Selenium or Playwright headless browser (Kite does not provide
  token refresh without re-login)
- Store `access_token` in secret manager; refresh via cron at 5:55 AM IST

**ToS note:** PRB-003 is open. Review https://kite.trade/terms before Paid Tier launch to
confirm derived-signal redistribution is permitted.

---

### Broker 2: Upstox API v2 (Failover #1)

**Account opening:**
- URL: https://upstox.com/open-demat-account/
- Time: same-day with Aadhaar e-KYC
- Cost: ₹0 account opening, ₹0 API access

**API access:**
- SDK: `pip install upstox-python-sdk`
- Documentation: https://upstox.com/developer/api-documentation/
- API key: Create app at https://api.upstox.com → `api_key` + `api_secret`

**Rate limits:**
- REST API: 25 requests/second
- WebSocket: 200 instruments per `MarketDataStreamer` connection
- Historical data: 1,000 requests/day (daily OHLCV)

**Best use case:**
- Upstox WebSocket v3 (`MarketDataStreamer`) as Kite failover for up to 200 instruments
- Historical data fallback when Kite historical API is rate-limited
- Market quote snapshots: `market_quote.get_full_market_quote()`

**Failover order:** SECONDARY — activate when Kite connection drops.

**Session management:**
- Access token valid for 24 hours from login
- Upstox supports OAuth2 with refresh token — enables fully automated session renewal without
  headless browser
- Store `refresh_token` in secret manager; exchange for new `access_token` programmatically

---

### Broker 3: Dhan API (Failover #2)

**Account opening:**
- URL: https://dhan.co/open-demat-account/
- Time: same-day with Aadhaar e-KYC
- Cost: ₹0 account opening, ₹0 API access

**API access:**
- SDK: `pip install dhanhq`
- Documentation: https://dhanhq.co/docs/
- Access token: Generated at https://api.dhan.co → persistent (does not expire daily)

**Rate limits:**
- REST API: 40 requests/second
- WebSocket: 100 symbols per connection, multiple connections allowed
- Historical data: unlimited (daily OHLCV, up to 365 days per request)

**Best use case:**
- **Persistent access token** is Dhan's killer feature — no daily re-login, no headless browser
  automation. Set once, use indefinitely. Ideal for unattended server deployments.
- Option chain data via `get_option_chain()` endpoint
- Historical OHLCV for 1-minute and daily bars

**Failover order:** TERTIARY — activate when both Kite and Upstox are unavailable.

**Session management:**
- Generate `access_token` once from Dhan portal
- Token does not expire; refresh only if revoked
- Minimal session management overhead — lowest maintenance broker in the stack

---

### Broker 4: Fyers API (Failover #3)

**Account opening:**
- URL: https://fyers.in/open-demat-account/
- Time: 1–2 days with Aadhaar e-KYC
- Cost: ₹0 account opening, ₹0 API access for all account holders

**API access:**
- SDK: `pip install fyers-apiv3`
- Documentation: https://myapi.fyers.in/docsv3
- API key: Create app at https://myapi.fyers.in → `client_id` + `secret_key`

**Rate limits:**
- REST API: 100 requests/minute for market data endpoints
- WebSocket: 200 instruments per `FyersDataSocket` connection
- Data socket and order socket are separate connections

**Best use case:**
- Depth-of-market (20-level order book) via `quotes()` — unavailable on basic Kite plan
- Options greeks via `quotes()` for individual strikes (delta, gamma, theta, vega)
- Pre-market and post-market data (Fyers provides extended session data)

**Failover order:** QUATERNARY — activate for specific use cases (order book depth) or as Kite/Upstox/Dhan failover.

**Session management:**
- Access token expires daily
- Automate re-login via Fyers's TOTP-based auth flow (can be scripted without headless browser
  using `pyotp` for TOTP generation)

---

### Broker 5: Angel One SmartAPI (Failover #4)

**Account opening:**
- URL: https://www.angelone.in/open-demat-account
- Time: same-day with Aadhaar e-KYC
- Cost: ₹0 account opening, ₹0 SmartAPI access

**API access:**
- SDK: `pip install smartapi-python`
- Documentation: https://smartapi.angelbroking.com/docs
- API key: Register app at https://smartapi.angelbroking.com → `api_key`

**Rate limits:**
- REST API: 180 requests/minute (3 per second)
- WebSocket: 25 tokens per `SmartWebSocketV2` connection (low — compensate with multiple connections)
- Historical data: 60 days per request, 200 requests/day

**Best use case:**
- Futures and options historical data when other brokers are rate-limited
- Angel One has broad instrument coverage including MCX (commodities) — useful for gold/crude signals
- `getCandleData()` for 1-minute OHLCV historical bars (good depth)

**Failover order:** QUINARY — last resort, lowest rate limits but functional for historical fills.

**Session management:**
- Access token expires daily at 9:45 PM IST (unique expiry vs other brokers)
- Supports TOTP-based auth; scriptable with `pyotp`

---

### Broker 6: Shoonya (Finvasia) API (Bonus — recommended addition)

**Account opening:**
- URL: https://shoonya.com
- Cost: ₹0 account opening, ₹0 API access, **zero brokerage on F&O** (unique)

**API access:**
- SDK: `pip install shoonya-api` (community) or use REST directly
- WebSocket: unlimited instruments (no published cap — tested at 500+)
- Historical data: 400 candles per request across intraday intervals

**Best use case:**
- Zero-brokerage account = ideal for testing strategies with real fills
- High WebSocket instrument cap = supplement Kite for broader index coverage
- Community-maintained Python wrapper with active support

---

### Broker 7: Alice Blue ANT API (Bonus)

**Account opening:**
- URL: https://aliceblueonline.com
- Cost: ₹0, API access free

**API access:**
- SDK: `pip install alice-blue`
- WebSocket: Unlimited instruments
- Historical data: Good intraday coverage

**Best use case:**
- Backup WebSocket for specific commodity F&O instruments
- Additional redundancy layer for MCX integration

---

### Combined Stack Summary

| Broker | Role | WebSocket Cap | Key Advantage |
|--------|------|---------------|---------------|
| Kite Connect | Primary | 3,000 | Highest instrument cap, largest community |
| Upstox v2 | Failover #1 | 200 | OAuth2 refresh — automated session |
| Dhan | Failover #2 | 100× N | Persistent token — zero maintenance |
| Fyers | Failover #3 | 200 | 20-level order book, options greeks |
| Angel One | Failover #4 | 25× N | MCX coverage, broad historical depth |
| Shoonya | Bonus | 500+ | Zero brokerage, high cap |
| Alice Blue | Bonus | Unlimited | MCX redundancy |

**Effective combined rate:** 15+ REST calls/second, 5,000+ simultaneous WebSocket instruments
across all connections. Zero single point of failure. Zero recurring cost.

---

## Section 2: NSE Hidden JSON APIs

### What They Are

NSE's website (nseindia.com) is a JavaScript single-page application. When you open any page
on nseindia.com, your browser makes XHR (XMLHttpRequest) calls to JSON endpoints to load live
data. These endpoints are not officially documented as a public API, but they are:

- Publicly accessible (no API key required)
- Widely used by open-source projects (nsepython, nsetools, nsepy — combined 10,000+ GitHub stars)
- Referenced in SEBI research and academic papers
- Available to any browser session — your curl call is equivalent to a browser tab

**Legal status:** YELLOW (PRB-002 open). NSE's ToS must be reviewed before commercial use.
The open-source community has used these endpoints commercially for years without incident.
Document ToS review in ADR before P0.1 ships.

---

### Session Setup (Required Before Any API Call)

NSE requires a valid session cookie obtained from a prior GET to the homepage. Without this
cookie, API calls return HTTP 403.

```python
import requests
import time

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Referer": "https://www.nseindia.com/option-chain",
    "X-Requested-With": "XMLHttpRequest",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
}

class NSESession:
    BASE = "https://www.nseindia.com"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self._refresh_cookies()

    def _refresh_cookies(self):
        """GET homepage to obtain session cookies. Retry on failure."""
        for attempt in range(3):
            try:
                self.session.get(self.BASE, timeout=10)
                time.sleep(1)
                return
            except Exception:
                time.sleep(5 * (attempt + 1))
        raise RuntimeError("Failed to establish NSE session after 3 attempts")

    def get(self, endpoint: str) -> dict:
        url = f"{self.BASE}/api/{endpoint}"
        response = self.session.get(url, timeout=10)
        if response.status_code == 401 or response.status_code == 403:
            self._refresh_cookies()
            response = self.session.get(url, timeout=10)
        response.raise_for_status()
        return response.json()
```

---

### Complete Endpoint Reference

#### Option Chain — Indices

```
GET https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY
GET https://www.nseindia.com/api/option-chain-indices?symbol=BANKNIFTY
GET https://www.nseindia.com/api/option-chain-indices?symbol=FINNIFTY
GET https://www.nseindia.com/api/option-chain-indices?symbol=MIDCPNIFTY
```

Returns: Full option chain for all strikes and expiries. Each record contains:
`strikePrice`, `expiryDate`, `CE.openInterest`, `CE.changeinOpenInterest`, `CE.lastPrice`,
`CE.impliedVolatility`, `CE.volume`, `PE.*` (same fields for puts), `underlyingValue` (spot).

Update frequency: Every 3 minutes during market hours.
Polite rate: Maximum 1 request per 3 minutes per symbol (matches NSE's own refresh rate).

#### Option Chain — Equities

```
GET https://www.nseindia.com/api/option-chain-equities?symbol=RELIANCE
GET https://www.nseindia.com/api/option-chain-equities?symbol=TCS
GET https://www.nseindia.com/api/option-chain-equities?symbol=HDFCBANK
```

Same structure as indices. Use `symbol` = NSE trading symbol (all caps, no spaces).

#### FII/DII Daily Data

```
GET https://www.nseindia.com/api/fiidiiTradeReact
```

Returns: Today's FII and DII net buy/sell in cash and F&O markets in crore INR.
Fields: `category`, `buyValue`, `sellValue`, `netValue` for each of: FII, DII.
Update frequency: Once per day, updated around 5:30 PM IST.

#### Put/Call Ratio — All Indices

```
GET https://www.nseindia.com/api/liveanalysis-pcr-allcombined
```

Returns: PCR values for Nifty, BankNifty, FinNifty, MidcapNifty.
Fields: `symbol`, `pcr` (current Put/Call OI ratio), `underlyingValue`.
Update frequency: Every 3 minutes.

#### All Indices (includes India VIX)

```
GET https://www.nseindia.com/api/allIndices
```

Returns: Array of all NSE indices including NIFTY 50, NIFTY BANK, INDIA VIX, NIFTY IT,
NIFTY AUTO, NIFTY PHARMA, and ~50 more sector/thematic indices.
Fields per index: `indexSymbol`, `last`, `variation`, `percentChange`, `open`, `high`, `low`,
`previousClose`, `yearHigh`, `yearLow`.

**India VIX extraction:**
```python
data = nse.get("allIndices")
vix = next(i for i in data["data"] if i["indexSymbol"] == "INDIA VIX")
print(f"VIX: {vix['last']} ({vix['percentChange']:+.2f}%)")
```

#### Market Status

```
GET https://www.nseindia.com/api/marketStatus
```

Returns: Current market segment statuses (Normal Market, Odd Lot, Pre-Open, etc.).
Fields: `marketState` (list), each with `market`, `marketStatus` (Open/Closed),
`tradeDate`, `index`, `last`, `variation`, `percentChange`.

Useful for: Determining if market is open before making data requests. Prevents stale data
consumption when market is closed.

#### Equity Stock Indices

```
GET https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%2050
GET https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%20BANK
GET https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%20IT
GET https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%20AUTO
GET https://www.nseindia.com/api/equity-stockIndices?index=NIFTY%20PHARMA
```

Returns: Live constituent-level data for each index. Fields per constituent:
`symbol`, `lastPrice`, `change`, `pChange`, `totalTradedVolume`, `totalTradedValue`.

Useful for: Identifying which Nifty 50 stocks are driving index moves; sector rotation detection.

#### OI Spurts (Live OI Surge Detection)

```
GET https://www.nseindia.com/api/live-analysis-oi-spurts-underlyings
```

Returns: Underlyings with the highest OI change % in the current session.
Fields: `symbol`, `latestOI`, `prevOI`, `netOI` (change), `netChange` (% change), `underlying`.

**This is a free pre-computed OI spike signal from NSE itself.** Augment with per-strike detail
from option chain endpoint for full OI_SPIKE classification.

#### Volume Spurts (Live Volume Surge Detection)

```
GET https://www.nseindia.com/api/live-analysis-volume-spurts`
```

Returns: Underlyings with volume significantly above average for the session.
Fields: `symbol`, `tradedVolume`, `avgVolume`, `volumeRatio` (multiples of average), `isF&O`.

Used for: DELIVERY_SPIKE signal detection (cash market abnormal volumes → institutional activity).

#### Corporate Actions

```
GET https://www.nseindia.com/api/corporates-corporateActions?index=equities&from_date=01-01-2026&to_date=31-12-2026
```

Returns: Dividends, stock splits, bonus issues, rights for listed equities.
Used for: Expiry setup signals — large dividend ex-dates cause option repricing.

#### Bulk and Block Deals

```
GET https://www.nseindia.com/api/block-deal
GET https://www.nseindia.com/api/bulk-deal-archives?from=01-01-2026&to=31-12-2026
```

Returns: Today's block deals (8:45–9:00 AM window) and historical bulk deal archive.
These are the inputs for BLOCK_DEAL and BULK_DEAL signal classification.

---

### Rate Limiting Best Practices

- **Minimum interval:** 3 seconds between requests to the same endpoint (matches NSE's UI refresh)
- **Rotate endpoints:** Do not hit the same endpoint back-to-back; interleave different endpoints
- **Exponential backoff:** On 429 or 403, wait 30s, 60s, 120s before retry
- **Session refresh threshold:** If you get two consecutive 403s, re-GET the homepage to refresh cookies
- **Market hours only:** Schedule data pulls between 9:00 AM and 3:30 PM IST only (reduce IP stress)
- **Respectful crawl:** One active session per deployment; do not run parallel sessions

---

### Open-Source Precedent

The following well-maintained open-source libraries use these exact endpoints commercially:

| Library | GitHub Stars | Status | Usage |
|---------|-------------|--------|-------|
| nsepython | 1,200+ | Active | Option chain, FII/DII, PCR |
| nsetools | 2,500+ | Active | Equity data, indices |
| nsepy | 2,000+ | Archived | Historical data (pre-2023) |
| NsePython | 800+ | Active | Full option chain, GEX calc |

All are MIT or Apache licensed and used in production environments. OptionPulse uses the same
publicly accessible endpoints that these libraries (and millions of users via the NSE website
itself) use every day.

---

## Section 3: Free API Tier Stacking

### Strategy

Free API tiers are defined per account. One email address = one account = one API key. Multiple
email addresses (your own, legitimate accounts) = multiple API keys = multiplied rate limits.

This is legal. Free tier terms restrict usage per account (rate, features), not per person.
Creating multiple accounts with your own email addresses is no different from having multiple
bank accounts — standard practice.

Recommended approach: Use professional email aliases (yourname+key1@gmail.com,
yourname+key2@gmail.com, etc.) for easy management.

---

### Alpha Vantage

- Free tier: 5 API calls/minute, 500 calls/day per key
- Sign up: https://www.alphavantage.co/support/#api-key (instant, no credit card)
- With 3 keys: 15 calls/minute, 1,500 calls/day
- With 5 keys: 25 calls/minute, 2,500 calls/day (sufficient for EOD Indian data)

**Best use for OptionPulse:**
- `TIME_SERIES_DAILY_ADJUSTED` for .BSE stocks (BSE data not always on NSE API)
- `GLOBAL_QUOTE` for real-time (15-min delayed) stock prices as fallback
- Historical OHLCV for signal backtesting when broker API is unavailable

**Implementation pattern:**
```python
import itertools
AV_KEYS = ["KEY1", "KEY2", "KEY3"]  # loaded from secret manager
_av_key_cycle = itertools.cycle(AV_KEYS)

def av_request(function: str, symbol: str, **params) -> dict:
    key = next(_av_key_cycle)
    return requests.get(
        "https://www.alphavantage.co/query",
        params={"function": function, "symbol": symbol, "apikey": key, **params},
        timeout=10,
    ).json()
```

---

### Twelve Data

- Free tier: 8 API calls/minute, 800 calls/day per key
- Sign up: https://twelvedata.com/register (instant)
- With 3 keys: 24 calls/minute, 2,400 calls/day

**Best use for OptionPulse:**
- `time_series` endpoint for Indian stocks with `.NSE` or `.BSE` suffix
- `quote` for real-time price snapshots
- Strong Indian market coverage — NSE and BSE both supported natively

---

### Finnhub

- Free tier: 60 API calls/minute per key
- Sign up: https://finnhub.io/register (instant)
- With 3 keys: 180 calls/minute

**Best use for OptionPulse:**
- `company-news` for listed Indian companies (English-language news aggregation)
- `earnings-calendar` for India results season tracking
- `insider-transactions` for SEBI insider filing cross-reference
- The highest free rate limit of the three — use for high-frequency news polling

---

### EOD Historical Data

- Free tier: 20 API calls/day per key (limited but useful)
- Sign up: https://eodhd.com (free tier available)
- Best for: Historical fundamental data, macro indicators

**Best use for OptionPulse:**
- `fundamentals` endpoint for P/E, EPS, revenue for signal context
- Use sparingly (20 calls/day); cache aggressively (fundamentals change quarterly)

---

### Combined Stacked Rate Table

| Provider | Per Key | × 3 Keys | × 5 Keys | Best Use |
|----------|---------|----------|----------|----------|
| Alpha Vantage | 5/min | 15/min | 25/min | EOD fallback, BSE stocks |
| Twelve Data | 8/min | 24/min | 40/min | Indian stocks, NSE/BSE native |
| Finnhub | 60/min | 180/min | 300/min | News aggregation, earnings |
| EOD Historical | 20/day | 60/day | 100/day | Fundamental context (cache heavy) |

---

## Section 4: YouTube Transcript Intelligence

### Why This Works

YouTube automatically generates transcripts for videos on channels that have auto-captions
enabled. ET Now, Zee Business, and CNBC-TV18 all have YouTube channels with auto-generated
English captions. The `youtube-transcript-api` Python library (MIT license) fetches these
transcripts directly from YouTube's own transcript delivery endpoint — no scraping, no browser
automation, no terms violation.

**Legal status:** GREEN. YouTube provides transcripts as a first-party feature. The
`youtube-transcript-api` library uses the same endpoint your browser uses when you click
"Show transcript" on any YouTube video.

**Intelligence value:** TV analysts on these channels routinely name specific stocks, give price
targets, comment on results, and signal institutional positioning. This information is available
to anyone watching TV, but aggregating it programmatically — extracting tickers, targets, and
sentiment — gives a 15–30 minute edge over retail traders who read text summaries.

---

### Setup

```bash
pip install youtube-transcript-api
pip install youtube-search-python  # for listing latest videos by channel
```

---

### Channels to Monitor

| Channel | YouTube Handle | Focus | Transcript Quality |
|---------|---------------|-------|-------------------|
| ET Now Markets | @ETNowLive | Markets, stocks, F&O | Good auto-captions |
| Zee Business | @ZeeBusiness | Hindi + English, retail-focused | Good (Hindi mixed) |
| CNBC-TV18 | @CNBCTV18Live | Institutional, analyst calls | Excellent |
| Bloomberg Quint | @BloombergQuint | Premium analysis, FII flows | Excellent |
| NDTV Profit | @NDTVProfitTV | Business news, results | Good |

---

### Implementation

```python
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_search import YoutubeSearch
import re

# Known NSE trading symbols — pre-built lookup set
NSE_SYMBOLS = {"RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", ...}  # load from instruments file

ANALYST_PATTERNS = [
    r'\b(?P<symbol>[A-Z]{2,10})\b.*?(?:target|price target|PT)\s*(?:of\s*)?(?:Rs\.?\s*)?(?P<target>[\d,]+)',
    r'(?:buy|accumulate|add)\s+\b(?P<symbol>[A-Z]{2,10})\b',
    r'\b(?P<symbol>[A-Z]{2,10})\b.*?(?:results better than expected|beats estimates|miss)',
    r'\b(?P<symbol>[A-Z]{2,10})\b.*?(?:upgraded|downgraded|initiated)',
]

def extract_signals_from_transcript(video_id: str) -> list[dict]:
    """
    Fetch transcript for a YouTube video and extract trading signals.
    Returns list of dicts: {symbol, signal_type, context, timestamp_seconds, video_id}
    """
    try:
        transcript = YouTubeTranscriptApi.get_transcript(video_id, languages=["en", "en-IN"])
    except Exception:
        return []

    full_text = " ".join(seg["text"].upper() for seg in transcript)
    signals = []

    for pattern in ANALYST_PATTERNS:
        for match in re.finditer(pattern, full_text):
            symbol = match.group("symbol") if "symbol" in match.groupdict() else None
            if symbol and symbol in NSE_SYMBOLS:
                signals.append({
                    "symbol": symbol,
                    "signal_type": "YOUTUBE_SENTIMENT",
                    "context": full_text[max(0, match.start()-100):match.end()+100],
                    "video_id": video_id,
                    "source": "youtube",
                })

    return signals

def poll_channel_for_signals(channel_id: str, max_videos: int = 3) -> list[dict]:
    """Check latest N videos from a channel for new signals."""
    results = YoutubeSearch(f"site:youtube.com/channel/{channel_id}", max_results=max_videos)
    signals = []
    for video in results.to_dict():
        signals.extend(extract_signals_from_transcript(video["id"]))
    return signals
```

**Poll frequency:** Every 15 minutes during market hours (9:00 AM – 3:30 PM IST).
TV channels typically publish clips within 5–15 minutes of broadcast.

**Expected intelligence:**
- "RIL target upgraded to 3200 — Motilal Oswal analyst" → YOUTUBE_SENTIMENT signal for RELIANCE
- "HDFC Bank Q4 results better than expected, beats estimates" → YOUTUBE_SENTIMENT for HDFCBANK
- "Buy Infosys, target 1900 — we think IT sector bottoming" → YOUTUBE_SENTIMENT for INFY

---

## Section 5: Telegram Public Channel Intelligence

### Legal Basis

Reading messages from public Telegram channels is completely legal. A "public channel" on
Telegram is one where:
- Anyone can join without approval
- The channel URL is publicly shareable (t.me/channelname)
- Messages are indexed by Telegram's own search

Reading these channels programmatically with Telethon is equivalent to reading a public website.
There is no auth bypass, no private group infiltration, and no terms violation. You are a
subscriber reading what the channel owner chose to broadcast publicly.

**Legal status:** GREEN.

---

### Setup

**Step 1:** Register a Telegram application (free, 2 minutes):
- Visit: https://my.telegram.org
- Log in with your Telegram phone number
- Create new application → get `api_id` (integer) and `api_hash` (string)
- Store both in secret manager

**Step 2:** Install Telethon:
```bash
pip install telethon
```

**Step 3:** First-time auth (interactive, one-time):
```python
from telethon.sync import TelegramClient

client = TelegramClient("optionpulse_session", api_id=API_ID, api_hash=API_HASH)
client.start()  # prompts for phone + OTP once; stores session file
```

After first auth, the session file (`optionpulse_session.session`) allows reconnection without
OTP. Store session file securely.

---

### Channels to Monitor

Focus exclusively on public channels with financial content relevant to Indian markets:

| Channel Purpose | What to Extract |
|----------------|-----------------|
| NSE/BSE official announcements | Corporate actions, circuit breakers, index changes |
| Indian financial news aggregators | Breaking company news, regulatory actions |
| Public analyst broadcast channels | Stock picks, targets (for sentiment — NOT to follow) |
| Economic/macro update channels | RBI policy commentary, inflation data releases |

**Do not monitor:** Private groups, invitation-only channels, channels requiring admin approval.

---

### Implementation

```python
from telethon import TelegramClient, events
import asyncio

PUBLIC_CHANNELS = [
    "NSEIndia",           # Official NSE announcements
    "BSEIndia",           # Official BSE announcements
    # Add other verified public financial channels
]

NSE_SYMBOLS_SET = set()  # pre-loaded from instruments file

async def monitor_public_channels():
    client = TelegramClient("optionpulse_session", api_id=API_ID, api_hash=API_HASH)
    await client.start()

    @client.on(events.NewMessage(chats=PUBLIC_CHANNELS))
    async def message_handler(event):
        text = event.message.text.upper()
        # Extract mentioned symbols
        mentioned = [sym for sym in NSE_SYMBOLS_SET if sym in text]
        if mentioned:
            for symbol in mentioned:
                await publish_signal({
                    "signal_type": "TELEGRAM_MENTION",
                    "symbol": symbol,
                    "source_channel": event.chat.username,
                    "raw_text": text[:500],
                    "timestamp": event.date.isoformat(),
                })

    await client.run_until_disconnected()

asyncio.run(monitor_public_channels())
```

**Pattern detection — operator activity:**
Monitor for coordinated buy recommendations: the same stock symbol appearing in multiple
channels within a short window (e.g., 5 minutes) is a statistical anomaly worth flagging.
This is not to follow — it is to get out of the way or observe unusual options activity
that may precede a coordinated move.

---

## Section 6: Reddit API + Twitter/X Monitoring

### Reddit (PRAW)

**Setup:**
```bash
pip install praw
```

Register application at https://www.reddit.com/prefs/apps — "script" type, free.
Credentials: `client_id`, `client_secret`, `user_agent`.

**Rate limits:** 100 OAuth requests/minute. No daily cap on authenticated clients.

**Subreddits to monitor:**

| Subreddit | Members | Signal Type |
|-----------|---------|-------------|
| r/IndianStreetBets | 2.2M+ | Retail FOMO and sentiment extremes |
| r/DalalStreetTalks | 800K+ | Retail + semi-informed investor sentiment |
| r/IndiaInvestments | 400K+ | Long-term, value investor perspective |
| r/SecurityAnalysis | 200K+ | Sophisticated fundamental analysis |
| r/options | 2M+ | Global options strategy (use for methodology) |

**Implementation — real-time stream:**
```python
import praw

reddit = praw.Reddit(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    user_agent="OptionPulse/1.0 by u/your_username",
)

def stream_subreddit(subreddit_name: str, symbol_set: set):
    subreddit = reddit.subreddit(subreddit_name)
    for submission in subreddit.stream.submissions(skip_existing=True):
        title_upper = submission.title.upper()
        mentioned = [sym for sym in symbol_set if sym in title_upper]
        if mentioned:
            yield {
                "symbol": mentioned[0],
                "signal_type": "REDDIT_MENTION",
                "subreddit": subreddit_name,
                "title": submission.title,
                "score": submission.score,
                "num_comments": submission.num_comments,
                "url": submission.url,
                "created_utc": submission.created_utc,
            }
```

**Sentiment scoring:** High-upvote posts mentioning a symbol before market open correlate with
retail FOMO buying at open. Use as a contrarian signal at extremes (high Reddit enthusiasm +
high PCR = potential reversal).

---

### Twitter/X

**Free API tier:** 1,500 tweets/month read access (Basic tier starts at $100/month for more).
The free tier is severely limited — use strategically.

**Best strategy with 1,500 tweets/month:**
- Track 10–15 specific, high-signal accounts (verified SEBI Research Analysts, CFA-credential
  fund managers who post publicly)
- Allocate 50 tweets/day budget: 15 tracked accounts × 3 tweets/day average = 45 tweets
- Focus on pre-market (7:00–9:00 AM IST) for the highest-signal window

**Setup:**
```bash
pip install tweepy
```

Register at https://developer.twitter.com/en/portal/dashboard — Essential (free) access.

```python
import tweepy

client = tweepy.Client(bearer_token=TWITTER_BEARER_TOKEN)

def fetch_account_tweets(user_id: str, max_results: int = 5) -> list[dict]:
    tweets = client.get_users_tweets(
        id=user_id,
        max_results=max_results,
        tweet_fields=["created_at", "text", "public_metrics"],
        expansions=["author_id"],
    )
    return [
        {
            "text": t.text,
            "author_id": t.author_id,
            "created_at": t.created_at.isoformat(),
            "likes": t.public_metrics["like_count"],
            "retweets": t.public_metrics["retweet_count"],
        }
        for t in (tweets.data or [])
    ]
```

**Key hashtags (use for daily digest, not real-time — budget constraint):**
`#Nifty50`, `#BankNifty`, `#NSE`, `#IndianMarkets`, `#FnO`, `#SEBI`, `#NiftyOptions`

---

## Section 7: Alternative and Unconventional Data

### POSOCO — Power Generation Data

**What it measures:** Daily electricity generation (in Million Units) across India's regional
grids (Northern, Southern, Eastern, Western, North-Eastern).

**Access:**
- URL: https://posoco.in/reports/daily-reports/
- Format: PDF (parseable with `pdfplumber` or `camelot-py`)
- Frequency: Published by 9:00 AM IST for previous day
- Automation: `pip install pdfplumber requests`

**Signal derivation:**
- Power generation YoY growth > 8% for 5 consecutive days → Positive for:
  - Metals and Mining (HINDALCO, JSPL, SAIL — power-intensive smelting)
  - Cement (UltraTech, ACC — kiln operations)
  - Capital Goods (L&T, Bharat Forge — manufacturing activity)
- Power deficit (demand > supply by > 5%) during summer → Positive for:
  - Power generation stocks (NTPC, TATA Power, Adani Green)
  - Power transmission stocks (Power Grid Corp)

```python
# Signal: POSOCO generation up 8%+ YoY for 5 days → SECTOR_ROTATION signal
# Target symbols: HINDALCO, SAIL, NMDC, ULTRATECH, NTPC
```

---

### IMD Monsoon Data

**What it measures:** District-level cumulative rainfall and deviation from Long Period Average
(LPA) across India's 36 meteorological subdivisions.

**Access:**
- Rainfall data: https://mausam.imd.gov.in/responsive/rainfallinformation.php
- Reservoir levels (weekly): https://cwc.gov.in/water-storage-in-major-reservoirs
- Format: HTML table (parseable with `BeautifulSoup`)
- Frequency: Daily for rainfall; weekly for reservoirs

**Signal derivation:**
```
Monsoon Scenarios → Affected Sectors:

GOOD MONSOON (cumulative rainfall > 104% of LPA):
  → Rural demand strong → FMCG positive (HUL, Britannia, ITC)
  → Two-wheeler positive (Hero MotoCorp, TVS Motor — rural buying)
  → Tractor positive (Mahindra & Mahindra, ESCORTS)
  → Agro-chemical positive (PI Industries, Rallis India)
  → Fertiliser demand high (Coromandel, Chambal Fertilisers)

DEFICIT MONSOON (cumulative rainfall < 90% of LPA by July):
  → Rural consumption weak → FMCG negative (with 6–8 week lag)
  → Microfinance institutions stressed (Creditaccess, Bandhan Bank)
  → Power positive (thermal, as hydro generation falls)
  → FMCG volumes → use as SECTOR_ROTATION signal
```

---

### MarineTraffic — Ship Movement Data

**Access:**
- URL: https://www.marinetraffic.com/en/ais/home (free tier — limited to map view)
- Free API: https://www.marinetraffic.com/en/p/api-services (limited calls)
- Alternative: VesselFinder.com free tier

**Indian ports to track:**
| Port | Primary Cargo | Related Stocks |
|------|-------------|----------------|
| Mundra (Gujarat) | Container, coal, crude oil | Adani Ports (ADANIPORTS) |
| JNPT/Nhava Sheva (Mumbai) | Container (largest container port) | CONCOR, Gateway Distriparks |
| Kandla (Gujarat) | Fertiliser, edibles, POL | Gujarat Pipavav, KPITTECH |
| Visakhapatnam (AP) | Iron ore, coal, crude | SAIL, NMDC |
| Chennai | Automobiles, containers | TVS Motor, Ashok Leyland |
| Kolkata/Haldia | Coal, tea, jute | Coal India, ITC |

**Signal derivation:**
- High vessel density at Mundra + commodity vessel types → Adani Ports throughput proxy
- Increase in bulk carriers at Vizag → iron ore import surge → SAIL positive
- Drop in container vessels at JNPT → export weakness → IT/textile sector signal

---

### FlightRadar24 — Aviation Activity

**Access:**
- URL: https://www.flightradar24.com (free, map-based)
- API: Limited free tier at https://fr24api.flightradar24.com
- Alternative: OpenSky Network (free, academic API: https://opensky-network.org/api)

**What to track:**
- IndiGo (6E) and Air India (AI) route frequencies → load factor proxy
- Corporate aviation (private jets) → M&A activity proxy (surge in private jet activity
  at specific cities can precede acquisition announcements)

**Signal derivation:**
- IndiGo daily departure count > 1,500 (strong season) → IndiGo parent InterGlobe Aviation
  (INDIGO) positive
- Week-on-week route count YoY growth → aviation sector health signal

---

### NPCI UPI Transaction Data

**What it measures:** Monthly total UPI transaction volume (count and value in crore INR) across
all member banks.

**Access:**
- URL: https://www.npci.org.in/what-we-do/upi/product-statistics
- Format: HTML table (monthly update, published around the 7th of following month)
- Parse with `pandas.read_html()` or `BeautifulSoup`

**Signal derivation:**
```
UPI Volume Growth (MoM > 8%):
  → Positive for: Paytm (ONE97), HDFC Bank, ICICI Bank, Axis Bank
  → Signal type: DELIVERY_SPIKE proxy for fintech enablers

UPI Value Growth (MoM > 10%):
  → Indicates higher-value transactions (shift from cash to digital)
  → Positive for payment processors and card networks
```

---

### gem.gov.in — Government E-Marketplace Tenders

**What it measures:** Government tenders awarded to listed companies. The Government
E-Marketplace publishes all awarded contracts publicly with company names and values.

**Access:**
- URL: https://mkp.gem.gov.in/bidding_unit/order_items/v1 (search API)
- Advanced search: https://bidplus.gem.gov.in/advance-search
- Filter: "Order Placed" status + company name search

**Signal derivation:**
- Large tender award (> ₹500 crore) to listed company → positive earnings impact
- Defence tenders (DRDO, Ministry of Defence) → BEL, HAL, Bharat Forge, Data Patterns
- Railway tenders → BEML, Titagarh Wagons, Texmaco Rail
- Infrastructure tenders → L&T, NCC, KNR Constructions, PNC Infratech
- IT tenders → NIIT Technologies, Wipro Government, HCL Government

```python
# Query: gem.gov.in for orders to listed companies, past 7 days
# Cross-reference: BSE scrip codes for company name matching
# Alert trigger: Single order > ₹100 crore = BULK_DEAL-equivalent catalyst
```

---

### MCA21 — Ministry of Corporate Affairs

**What it measures:** Company filings including charge creation (new borrowings), charge
satisfaction (debt repayment), and director disclosures.

**Access:**
- URL: https://www.mca.gov.in/content/mca/global/en/mca/master-data.html
- MCA API: https://www.mca.gov.in (limited public access)
- Alternative: Use `mca.gov.in/mcafoportal/viewCompanyMasterData.do` for company-level data

**Signal derivation:**
```
Charge Creation (company takes new loan):
  → Context-dependent: expansion loan = positive; distress loan = negative
  → Cross-reference with stock price: price falling + new charge = stress signal

Charge Satisfaction (company repays loan):
  → Almost always positive: balance sheet improving
  → Signal: DELIVERY_SPIKE proxy (institutional buying into debt reduction news)

Director buying own company shares (MCA filing):
  → Correlates with INSIDER_BUY signal from BSE disclosures
  → Double confirmation (both MCA charge + BSE insider disclosure = high confidence)
```

---

### BSE Insider Trading Disclosures

**What it measures:** Promoter and director purchases/sales of company shares, as required by
SEBI regulations.

**Access:**
- URL: https://www.bseindia.com/corporates/Insider_Trading.html
- Download: CSV available for date ranges
- Frequency: Disclosures filed within 2 trading days of transaction

**Signal derivation:**
```
INSIDER_BUY trigger conditions:
  - Promoter/Director category
  - Purchase (not ESOP exercise — exclude mode "ESOP")
  - Value > ₹10 lakh (above noise floor)
  - Not preceded by large sell in past 30 days

INSIDER_BUY is one of the highest-conviction signals in the system:
  - Insiders cannot legally trade on material non-public information
  - But they know their business better than anyone
  - Promoter buying = strong signal that they believe stock is undervalued
```

---

## Section 8: The ₹0 Cost Stack Summary

### Cost Comparison Table

| Capability | Commercial Option | Commercial Cost | Jugaad Alternative | Jugaad Cost |
|-----------|------------------|-----------------|-------------------|-------------|
| Real-time F&O data (NSE) | TrueData Pro | ₹2,000/month | Kite Connect (free account) | ₹0 |
| Real-time F&O data (backup) | Global Data Feeds | ₹3,000/month | Upstox + Dhan + Fyers | ₹0 |
| Option chain API | Sensibull API | ₹999/month | NSE hidden JSON API | ₹0 |
| Historical OHLCV | Quandl/Nasdaq | ₹5,000/month | Broker APIs + Alpha Vantage | ₹0 |
| News intelligence | Reuters Terminal | ₹10,000/month | YouTube transcripts (MIT lib) | ₹0 |
| Social sentiment | Brandwatch | ₹20,000/month | Reddit PRAW + Twitter free | ₹0 |
| Telegram intelligence | -- | N/A | Telethon (public channels) | ₹0 |
| Alternative data (power/monsoon) | Bloomberg Alt Data | ₹50,000/month | POSOCO + IMD (public domain) | ₹0 |
| Insider trading data | Refinitiv | ₹15,000/month | BSE disclosures (public) | ₹0 |
| Port traffic data | Panjiva / ImportGenius | ₹20,000/month | MarineTraffic free | ₹0 |
| Government tender data | -- | N/A | gem.gov.in (public) | ₹0 |
| VIX and macro indices | Bloomberg | ₹50,000/month | NSE `allIndices` API | ₹0 |
| **Total** | | **₹1,75,000+/month** | | **₹0/month** |

The Zerodha account requires maintaining a minimum balance of ~₹10,000 and paying F&O brokerage
on your own trades (which you would pay anyway as a trader). The API itself is free.

---

### Infrastructure Stack (for completeness)

| Component | Commercial SaaS | Monthly Cost | Self-Hosted | Monthly Cost |
|-----------|----------------|-------------|-------------|-------------|
| Message broker | Confluent Cloud | ₹8,000 | Redpanda (Docker) | ₹0 |
| Time-series DB | InfluxDB Cloud | ₹5,000 | ClickHouse (Docker) | ₹0 |
| Cache | Redis Cloud | ₹3,000 | Valkey (Docker) | ₹0 |
| Email delivery | SendGrid | ₹4,000 | Listmonk (Docker) | ₹0 |
| Object storage | AWS S3 | ₹2,000 | MinIO (Docker) | ₹0 |
| Auth/SSO | Auth0 | ₹5,000 | Authentik (Docker) | ₹0 |
| CI/CD | GitHub Actions | ₹3,000 | Gitea Actions | ₹0 |
| LLM/AI | OpenAI API | ₹10,000 | Ollama + Llama3 (local) | ₹0 |
| Git hosting | GitHub Team | ₹2,000 | Gitea | ₹0 |
| **Total** | | **₹42,000/month** | | **₹0/month** |

**Grand total savings vs. fully commercial stack:** ₹2,17,000+/month = ₹26,00,000+/year.

At ₹999/month per subscriber, that savings covers 2,600 subscribers — **pure profit floor.**

---

## Legal Risk Assessment

All data sources are rated on legal confidence. This is not legal advice; it reflects the
author's assessment of standard practice in the Indian open-source financial community.

| Source | Rating | Basis | Mitigation |
|--------|--------|-------|------------|
| NSE Bhavcopy | GREEN | Explicitly public domain, NSE distributes freely | None needed |
| BSE Bhavcopy | GREEN | Same as NSE Bhavcopy | None needed |
| BSE Bulk/Block deals | GREEN | Statutory disclosure, public access | None needed |
| BSE Insider disclosures | GREEN | SEBI-mandated disclosure, public | None needed |
| Kite Connect (derived signals) | YELLOW | ToS review pending (PRB-003) | Review before Paid launch; deliver derived signals only, not raw ticks |
| Upstox / Dhan / Fyers / Angel One APIs | YELLOW | Each has redistribution clauses | Same as Kite; deliver derived signals only |
| NSE hidden JSON APIs | YELLOW | No explicit public API ToS; widely used in OSS community | PRB-002 open; review NSE ToS; fall back to Kite if prohibited |
| Multi-key API stacking (Alpha Vantage etc.) | YELLOW | Free tier is per-account; multiple accounts = multiple keys; review each ToS | Document in ADR; ensure each key uses a distinct account |
| YouTube transcripts | GREEN | youtube-transcript-api uses YouTube's own delivery endpoint; MIT license | None needed |
| Telegram public channels | GREEN | Public channels = public broadcast; Telethon reads public data only | Ensure only public (not private/invite-only) channels are monitored |
| Reddit API (PRAW) | GREEN | Reddit Developer Terms allow research and data access | Keep within rate limits; respect robots.txt |
| Twitter/X free tier | GREEN | Twitter Developer Agreement permits non-commercial/limited commercial read access | Stay within 1,500 tweet/month limit |
| POSOCO data | GREEN | Indian government public data, freely distributable | None needed |
| IMD monsoon data | GREEN | Government of India public data | None needed |
| MarineTraffic free | GREEN | Public AIS data (IMO standard), free tier API | Respect free tier rate limits |
| FlightRadar24 free | YELLOW | Personal use ToS; commercial use requires license | Use OpenSky Network (Apache 2.0) instead for commercial deployment |
| NPCI UPI stats | GREEN | Published by NPCI for public consumption | None needed |
| gem.gov.in tenders | GREEN | Government of India public portal, explicitly open | None needed |
| MCA21 data | GREEN | Ministry of Corporate Affairs public disclosure | None needed |

### Open Problems

| PRB | Description | Blocks |
|-----|-------------|--------|
| PRB-002 | NSE JSON API ToS review | P0.1 ship gate |
| PRB-003 | Kite Connect redistribution ToS | Paid Tier launch gate |

Both PRBs must be resolved (ADR filed) before their respective gates. If either ToS prohibits
the intended use, the mitigation path is documented above.

---

## Appendix: Quick-Start Checklist

To go from zero to full jugaad stack operational:

- [ ] Open Zerodha account → generate Kite Connect API key
- [ ] Open Upstox account → generate API v2 key
- [ ] Open Dhan account → generate persistent access token
- [ ] Open Fyers account → generate API v3 key
- [ ] Open Angel One account → generate SmartAPI key
- [ ] Open Shoonya (Finvasia) account → get API credentials
- [ ] Register Telegram app at my.telegram.org → get `api_id` and `api_hash`
- [ ] Register Reddit app at reddit.com/prefs/apps → get PRAW credentials
- [ ] Register Twitter Developer account → get bearer token
- [ ] Sign up for 3× Alpha Vantage keys (3 email aliases)
- [ ] Sign up for 3× Twelve Data keys (3 email aliases)
- [ ] Sign up for 3× Finnhub keys (3 email aliases)
- [ ] Store all credentials in secret manager (never hardcoded)
- [ ] Test NSE session cookie fetch → confirm `allIndices` returns India VIX
- [ ] Confirm PRB-002 resolved (NSE ToS reviewed, ADR filed)
- [ ] Confirm PRB-003 resolved before Paid Tier launch

Total time to complete: 2–3 days (account KYC is the bottleneck). Zero recurring cost.

---

## Section 9: MCX Commodity F&O Intelligence

### Why Commodity Signals Matter for Equity Traders

MCX (Multi Commodity Exchange) is India's largest commodity derivatives exchange. Crude oil,
natural gas, gold, and silver carry extremely active F&O markets. Most equity traders ignore
commodity signals entirely — this is a structural edge. Commodity OI builds and unwinds routinely
precede sector moves in equities by hours, and sometimes by a full trading session.

### Access via Broker APIs

Both **Kite Connect** and **Shoonya (Finvasia)** support the MCX segment directly. No separate
account or data subscription is needed — enable the MCX segment on your existing broker account.

```python
# Kite: subscribe to MCX instruments using the MCX exchange segment
kws.subscribe([MCX_INSTRUMENT_TOKEN_CRUDEOIL, MCX_INSTRUMENT_TOKEN_GOLD])
kws.set_mode(kws.MODE_FULL, [MCX_INSTRUMENT_TOKEN_CRUDEOIL])
```

Shoonya provides MCX ticks at zero brokerage (unique among brokers), making it the preferred
primary for commodity monitoring:

```python
from api_helper import ShoonyaApiPy
api = ShoonyaApiPy()
api.start_websocket(subscribe_callback=on_tick)
api.subscribe('MCX|CRUDEOIL25JUNFUT')
```

### Key Contracts

| Contract | Lot Size | Exchange | Typical OI (lots) | Notes |
|----------|----------|----------|-------------------|-------|
| CRUDEOIL | 100 BBL | MCX | 80,000–150,000 | Most liquid commodity future in India |
| GOLD | 1 KG | MCX | 20,000–40,000 | Strong correlation to gold finance stocks |
| SILVER | 30 KG | MCX | 10,000–25,000 | Higher volatility than gold; tracks XAGUSD |
| NATURALGAS | 1250 MMBTU | MCX | 30,000–70,000 | Highly volatile; Henry Hub proxy |
| GOLDM (Mini) | 100 g | MCX | 5,000–15,000 | Smaller lot for retail participation |
| CRUDEOILM (Mini) | 10 BBL | MCX | 10,000–30,000 | Use for sentiment, not size |

### MCX Bhavcopy (Free Daily EOD)

MCX publishes its daily Bhavcopy at no cost:

- **URL:** https://www.mcxindia.com/market-data/bhavcopy
- **Format:** CSV, columns include symbol, open, high, low, close, volume, OI, settlement price
- **Timing:** Available by 8:00 PM IST on trading days
- **Retention:** MCX keeps ~5 years of historical Bhavcopy available

```python
import requests, pandas as pd
from datetime import date

def fetch_mcx_bhavcopy(dt: date) -> pd.DataFrame:
    url = (
        f"https://www.mcxindia.com/backoffice/reports/commonbhav"
        f"?ddlType=2&txtDate={dt.strftime('%d/%m/%Y')}"
    )
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.mcxindia.com/"}
    r = requests.get(url, headers=headers, timeout=15)
    r.raise_for_status()
    from io import StringIO
    return pd.read_csv(StringIO(r.text))
```

### Commodity-Equity Correlations

These correlations are well-established and stable enough to trade off:

| Commodity | Equity Proxies | Correlation Direction | Lag |
|-----------|---------------|----------------------|-----|
| Crude Oil (up) | ONGC, BPCL, RELIANCE (refining margin) | ONGC/Reliance UP; BPCL complex | 0–1 session |
| Crude Oil (up) | IndiGo, SpiceJet, Interglobe | DOWN (fuel cost) | 0–1 session |
| Crude Oil (up) | Paints: Asian Paints, Berger | DOWN (raw material) | 0–2 sessions |
| Gold (up) | Muthoot Finance, Manappuram, IIFL Gold | UP (collateral value) | Same session |
| Gold (up) | Titan (Tanishq), Kalyan Jewellers | UP | Same session |
| Natural Gas (up) | GAIL India, Gujarat Gas, IGL, MGL | Complex: producers up, distributors mixed | 0–1 session |
| Silver (up) | Hindalco (industrial metals proxy) | Weak positive | 0–1 session |

### MCX Session Hours and After-Market Signals

MCX trades in **two sessions**:

- **Morning session:** 9:00 AM – 5:00 PM IST (tracks international day session)
- **Evening session:** 5:00 PM – 11:55 PM IST (tracks US/European sessions)

The evening session is where the edge lives. A **CRUDEOIL OI_SPIKE** at 10:30 PM IST (tracking
US API/EIA inventory data release) will affect **ONGC, BPCL, and RELIANCE** at 9:15 AM the next
morning — hours before most equity analysts publish their commentary.

```python
# Signal: COMMODITY_CORRELATION
# Trigger: MCX CRUDEOIL OI spike after 5 PM IST
# Action: flag ONGC/BPCL/RELIANCE for next-session attention

MCX_EQUITY_MAP = {
    "CRUDEOIL": {
        "positive": ["ONGC", "RELIANCE"],
        "negative": ["INDIGO", "BPCL"],  # BPCL is refiner — complex relationship
        "threshold_oi_pct": 5.0,          # 5% OI change triggers flag
    },
    "GOLD": {
        "positive": ["MUTHOOTFIN", "MANAPPURAM", "TITAN"],
        "negative": [],
        "threshold_oi_pct": 3.0,
    },
    "NATURALGAS": {
        "positive": ["GAIL", "GUJGASLTD"],
        "negative": [],
        "threshold_oi_pct": 5.0,
    },
}

def check_commodity_correlation(symbol: str, oi_change_pct: float) -> list[dict]:
    mapping = MCX_EQUITY_MAP.get(symbol)
    if not mapping or abs(oi_change_pct) < mapping["threshold_oi_pct"]:
        return []
    direction = "up" if oi_change_pct > 0 else "down"
    flags = []
    for eq in mapping["positive"]:
        flags.append({"equity": eq, "direction": direction, "source": symbol, "signal": "COMMODITY_CORRELATION"})
    for eq in mapping["negative"]:
        flags.append({"equity": eq, "direction": "down" if direction == "up" else "up",
                      "source": symbol, "signal": "COMMODITY_CORRELATION"})
    return flags
```

### Cost Summary

| Item | Cost |
|------|------|
| MCX segment activation | ₹0 (included in broker account) |
| MCX Bhavcopy | ₹0 (public download) |
| Shoonya MCX WebSocket | ₹0 (zero brokerage account) |
| Kite MCX WebSocket | ₹0 (included in Kite Connect plan) |

---

## Section 10: BSE Hidden JSON APIs

### Overview

Just as NSE serves its web app data through undocumented JSON endpoints, BSE operates an
equivalent set of public-facing JSON APIs at `api.bseindia.com`. BSE data is not redundant to
NSE — it is complementary. BSE lists more SME companies, block deal patterns differ, and BSE
sometimes publishes insider trading disclosures 30–60 minutes earlier than NSE.

### Session Setup

The approach mirrors the NSE session pattern: fetch the homepage first to acquire a session
cookie, then call the JSON endpoints with the cookie present.

```python
import requests, time

BSE_BASE = "https://api.bseindia.com/BseIndiaAPI/api"
BSE_HOME = "https://www.bseindia.com"

def bse_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": BSE_HOME + "/",
        "Origin": BSE_HOME,
    })
    s.get(BSE_HOME, timeout=10)      # acquire session cookie
    time.sleep(1)
    return s
```

### Key BSE Endpoints

| Endpoint | Path | Description |
|----------|------|-------------|
| Bulk Deals | `/BulkDeal/w` | Bulk deal disclosures (same-day, live during market hours) |
| Block Deals | `/BlockDeal/w` | Block deal window trades (8:45–9:00 AM) |
| Insider Trading | `/insider_trading/w` | Director/promoter buy-sell disclosures |
| Corporate Announcements | `/AnnSubCategoryGetData/w` | Board meetings, results, AGM notices |
| BSE Indices | `/getindicesdata/w` | SENSEX, BANKEX, all sector indices |
| Company Details | `/CompanyDetails/w` | Registered name, ISIN, scrip code mapping |

```python
def bse_bulk_deals(session: requests.Session) -> list[dict]:
    url = f"{BSE_BASE}/BulkDeal/w"
    r = session.get(url, timeout=10)
    r.raise_for_status()
    return r.json().get("Table", [])

def bse_block_deals(session: requests.Session) -> list[dict]:
    url = f"{BSE_BASE}/BlockDeal/w"
    r = session.get(url, timeout=10)
    r.raise_for_status()
    return r.json().get("Table", [])

def bse_insider_trading(session: requests.Session, scrip_code: str = "") -> list[dict]:
    url = f"{BSE_BASE}/insider_trading/w"
    params = {"scripcode": scrip_code} if scrip_code else {}
    r = session.get(url, params=params, timeout=10)
    r.raise_for_status()
    return r.json().get("Table", [])

def bse_corporate_announcements(session: requests.Session, category: str = "Corp. Action") -> list[dict]:
    url = f"{BSE_BASE}/AnnSubCategoryGetData/w"
    params = {"Category": category, "index": "EQ"}
    r = session.get(url, params=params, timeout=10)
    r.raise_for_status()
    return r.json().get("Table", [])
```

### Rate Limits and Polling Strategy

BSE rate limits are similar to NSE: approximately **1 request per 2 minutes per endpoint** before
risk of soft-blocking. Use the same staggered-polling pattern:

```python
BSE_ENDPOINTS = [
    ("bulk_deals",    bse_bulk_deals,    120),  # poll every 2 minutes
    ("block_deals",   bse_block_deals,   120),
    ("insider",       bse_insider_trading, 300), # poll every 5 minutes
    ("announcements", bse_corporate_announcements, 180),
]
```

### Unique Advantages over NSE Alone

1. **Faster insider disclosures.** BSE's XBRL filing system sometimes processes promoter buy/sell
   disclosures 30–60 minutes ahead of NSE's equivalent endpoint. For the INSIDER_BUY signal, poll
   BSE first.

2. **SME and SME-ITP listings.** BSE SME segment lists ~700 companies not on NSE. Many Indian
   mid-cap success stories start as BSE SME listings.

3. **Different block deal participants.** Institutional traders often split large blocks across
   NSE and BSE to minimize market impact. NSE-only monitoring misses half the picture.

4. **SENSEX vs. NIFTY divergence.** When SENSEX and Nifty diverge by more than their historical
   spread, it indicates index-specific positioning that creates its own signal.

### Python Library: bsedata

For scrip lookups, company metadata, and historical quotes, the `bsedata` library provides a
clean wrapper:

```bash
pip install bsedata
```

```python
from bsedata.bse import BSE
b = BSE(update_codes=True)          # update_codes=True syncs scrip code list

# Get live quote
quote = b.getQuote("500325")        # Reliance Industries BSE scrip code
print(quote["currentValue"], quote["52weekHigh"])

# Get corporate actions
actions = b.getQuote("532540")      # TCS
```

Note: `bsedata` is a community library; the hidden JSON endpoints above are more reliable for
real-time production use. Use `bsedata` for convenience and historical lookups.

### Combined NSE + BSE Coverage

Running both NSE and BSE pollers in parallel gives complete institutional activity coverage:

```python
# Unified bulk/block deal stream
async def unified_deal_stream(nse_session, bse_session):
    while True:
        nse_bulk = await asyncio.to_thread(nse_bulk_deals, nse_session)
        bse_bulk = await asyncio.to_thread(bse_bulk_deals, bse_session)
        all_deals = normalize_deals(nse_bulk, source="NSE") + \
                    normalize_deals(bse_bulk, source="BSE")
        deduplicated = deduplicate_by_isin_time(all_deals)
        yield deduplicated
        await asyncio.sleep(120)
```

---

## Section 11: Playwright Automated Kite Login

### The Problem

Kite Connect access tokens expire at **6:00 AM IST daily** — a hard expiry baked into Zerodha's
system. Production deployment requires fully unattended re-login every morning. Manual re-login
is a single point of human failure: miss one morning and all Tier 0 real-time feeds go dark.

Playwright headless browser automation is the cleanest solution. It handles 2FA (TOTP), the
redirect flow, and token extraction in under 15 seconds.

### Installation

```bash
pip install playwright pyotp kiteconnect
playwright install chromium
```

### Full Automation Script

```python
"""
kite_login.py — Automated Kite Connect daily token refresh
Schedule via cron at 05:55 IST. Writes new token atomically to /run/secrets/kite_token.
"""

import asyncio, os, tempfile, pyotp
from pathlib import Path
from playwright.async_api import async_playwright
from kiteconnect import KiteConnect

# ── Secrets (never hardcode) ──────────────────────────────────────────────────
SECRETS_DIR = Path("/run/secrets")

def read_secret(name: str) -> str:
    p = SECRETS_DIR / name
    if p.exists():
        return p.read_text().strip()
    raise FileNotFoundError(f"Secret not found: {p}")

KITE_API_KEY     = read_secret("kite_api_key")
KITE_API_SECRET  = read_secret("kite_api_secret")
KITE_USER_ID     = read_secret("kite_user_id")
KITE_PASSWORD    = read_secret("kite_password")
KITE_TOTP_SECRET = read_secret("kite_totp_secret")  # base32 secret from Zerodha 2FA setup

# ── Browser Automation ────────────────────────────────────────────────────────
async def get_request_token() -> str:
    login_url = f"https://kite.zerodha.com/connect/login?api_key={KITE_API_KEY}&v=3"

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        )
        page = await context.new_page()

        # Step 1: Navigate to Kite login
        await page.goto(login_url, wait_until="networkidle")

        # Step 2: Fill credentials
        await page.fill('input[type="text"]', KITE_USER_ID)
        await page.fill('input[type="password"]', KITE_PASSWORD)
        await page.click('button[type="submit"]')

        # Step 3: Wait for TOTP screen
        await page.wait_for_selector('input[type="number"]', timeout=10_000)
        totp_code = pyotp.TOTP(KITE_TOTP_SECRET).now()
        await page.fill('input[type="number"]', totp_code)
        await page.click('button[type="submit"]')

        # Step 4: Wait for redirect and extract request_token
        # Zerodha redirects to: <redirect_url>?request_token=<token>&action=login&status=success
        await page.wait_for_url("**/request_token=*", timeout=15_000)
        url = page.url
        await browser.close()

    # Parse request_token from URL query string
    from urllib.parse import urlparse, parse_qs
    params = parse_qs(urlparse(url).query)
    tokens = params.get("request_token")
    if not tokens:
        raise RuntimeError(f"No request_token in redirect URL: {url}")
    return tokens[0]


# ── Token Exchange ────────────────────────────────────────────────────────────
def exchange_token(request_token: str) -> str:
    kite = KiteConnect(api_key=KITE_API_KEY)
    session = kite.generate_session(request_token, api_secret=KITE_API_SECRET)
    return session["access_token"]


# ── Atomic Write ──────────────────────────────────────────────────────────────
def write_token_atomic(access_token: str) -> None:
    """Write to a temp file then rename — atomic on POSIX systems."""
    target = SECRETS_DIR / "kite_token"
    fd, tmp_path = tempfile.mkstemp(dir=SECRETS_DIR, prefix=".kite_token_")
    try:
        with os.fdopen(fd, "w") as f:
            f.write(access_token)
        os.rename(tmp_path, target)
    except Exception:
        os.unlink(tmp_path)
        raise


# ── Main ──────────────────────────────────────────────────────────────────────
async def main():
    try:
        print("Kite login: starting Playwright flow...")
        request_token = await get_request_token()
        print(f"Kite login: got request_token ({request_token[:8]}...)")
        access_token = exchange_token(request_token)
        write_token_atomic(access_token)
        print(f"Kite login: access_token written to {SECRETS_DIR}/kite_token")
    except Exception as exc:
        print(f"Kite login FAILED: {exc}")
        print("Kite login: promoting Dhan as primary broker (persistent token)")
        # Signal to orchestrator that Kite is unavailable
        (SECRETS_DIR / "kite_unavailable").write_text(str(exc))
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
```

### Cron Schedule

```bash
# /etc/cron.d/kite-login  — runs at 05:55 IST (00:25 UTC) every weekday
25 0 * * 1-5 app python /app/scripts/kite_login.py >> /var/log/kite_login.log 2>&1
```

In Docker Compose, use APScheduler inside the ingestion service instead of system cron:

```python
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import subprocess, asyncio

scheduler = AsyncIOScheduler(timezone="Asia/Kolkata")

@scheduler.scheduled_job("cron", hour=5, minute=55, day_of_week="mon-fri")
async def rotate_kite_token():
    result = await asyncio.to_thread(
        subprocess.run,
        ["python", "/app/scripts/kite_login.py"],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        logger.error("Kite token rotation failed: %s", result.stderr)
        # promote_dhan_primary() called automatically by presence of kite_unavailable file
    else:
        logger.info("Kite token rotated successfully")

scheduler.start()
```

### Fallback: Dhan Persistent Token

Dhan (dhanhq.co) issues persistent API tokens that do not expire on a daily cycle — they remain
valid until manually revoked. When the Kite Playwright flow fails, the broker failover chain
immediately promotes Dhan to primary:

```python
from pathlib import Path

def get_active_primary_broker() -> str:
    if (Path("/run/secrets") / "kite_unavailable").exists():
        return "dhan"
    return "kite"
```

Dhan's persistent token is the safety net that makes fully unattended production viable: even
if the TOTP changes or Zerodha modifies their login flow, Dhan continues feeding data without
interruption until Kite is restored.

---

## Section 12: The Extended 7-Broker Stack

### Why Seven Brokers

The original five-broker stack (Kite + Upstox + Dhan + Fyers + Angel One) covers the primary
equity F&O universe well. Two additions — **Shoonya (Finvasia)** and **Alice Blue** — fill the
remaining gaps: MCX commodity coverage, zero-brokerage F&O trading for the founder tier, and
effectively unlimited WebSocket instrument capacity.

### Shoonya (Finvasia)

**Why unique:** Shoonya is the only major Indian broker with genuinely **zero brokerage on F&O**
(not "flat ₹20" — literally ₹0 per trade). For a data-first platform where the founder may also
trade actively, this eliminates all transaction friction.

| Property | Detail |
|----------|--------|
| Brokerage | ₹0 on all F&O (equity and commodity) |
| WebSocket instruments | 500+ simultaneous (no stated hard cap) |
| Segments | NSE Equity, NSE F&O, BSE Equity, MCX, CDS |
| Python SDK | `pip install shoonya-api` (community-maintained, actively updated) |
| Session validity | ~30 days or until manual revocation — semi-persistent |
| KYC | Online, instant (Aadhaar + PAN) |
| Account URL | https://shoonya.com |

```bash
pip install shoonya-api
```

```python
from api_helper import ShoonyaApiPy
import pyotp, os

api = ShoonyaApiPy()

# Login (semi-persistent — run once per ~30 days)
resp = api.login(
    userid=os.environ["SHOONYA_USER"],
    password=os.environ["SHOONYA_PASSWORD"],
    twoFA=pyotp.TOTP(os.environ["SHOONYA_TOTP_SECRET"]).now(),
    vendor_code=os.environ["SHOONYA_VENDOR_CODE"],
    api_secret=os.environ["SHOONYA_API_SECRET"],
    imei="abc1234",
)

# Subscribe to MCX crude oil + NSE BankNifty options simultaneously
def on_tick(tick):
    process_tick(tick)

api.start_websocket(subscribe_callback=on_tick, order_update_callback=lambda o: None)
api.subscribe("MCX|CRUDEOIL25JUNFUT")
api.subscribe("NFO|BANKNIFTY25JUN48000CE")
```

**Best use cases:**
- Primary MCX segment feed (crude oil, gold, natural gas OI monitoring)
- Supplement Kite for additional NSE F&O instrument slots (combined: 3,500+)
- Zero-cost trading for founder tier personal account

### Alice Blue ANT API

Alice Blue is a South India-based discount broker with an unusually generous API: **no published
cap on WebSocket instruments**, and 20-level depth of market (matching Fyers' best-in-class depth).

| Property | Detail |
|----------|--------|
| Brokerage | ₹15/order F&O (standard discount tier) |
| WebSocket instruments | Unlimited (no published cap — tested at 2,000+ simultaneously) |
| Depth | 20-level DOM |
| Segments | NSE, BSE, MCX, CDS |
| Python SDK | `pip install alice-blue` |
| Session validity | Daily re-login required (similar to Kite) |
| KYC | Online, instant |
| Account URL | https://aliceblueonline.com |

```bash
pip install alice-blue
```

```python
from alice_blue import AliceBlue, LiveFeedType, Instrument

alice = AliceBlue(
    username=os.environ["ALICE_USER"],
    password=os.environ["ALICE_PASSWORD"],
    access_token=AliceBlue.login_and_get_access_token(
        username=os.environ["ALICE_USER"],
        password=os.environ["ALICE_PASSWORD"],
        twoFA=pyotp.TOTP(os.environ["ALICE_TOTP_SECRET"]).now(),
        app_id=os.environ["ALICE_APP_ID"],
        api_secret=os.environ["ALICE_API_SECRET"],
    )
)

def on_tick(tick):
    process_tick(tick)

alice.start_websocket(subscribe_callback=on_tick, socket_open_callback=lambda: None)

# Subscribe to entire BankNifty option chain (all strikes, both expiries)
instruments = alice.get_instrument_for_fno(exch="NFO", symbol="BANKNIFTY")
alice.subscribe(instruments, LiveFeedType.FULL)
```

**Best use cases:**
- Maximum instrument breadth (subscribe entire option chains without hitting caps)
- 20-level DOM for granular order flow analysis
- Seventh failover and final redundancy layer
- MCX segment as tertiary commodity feed

### Combined 7-Broker Capacity

| Broker | WebSocket Instruments | REST Calls/sec | MCX | Brokerage | Session Type |
|--------|----------------------|---------------|-----|-----------|--------------|
| Kite (Zerodha) | 3,000 | 3 | Yes | ₹20/order | Daily (auto via Playwright) |
| Upstox | 200 | 10 | No | ₹20/order | Daily |
| Dhan | 500 | 10 | No | ₹20/order | Persistent |
| Fyers | 200 | 10 | No | ₹20/order | Daily |
| Angel One | 500 | 10 | No | ₹20/order | Daily |
| Shoonya | 500+ | 10 | Yes | ₹0 | ~30 days |
| Alice Blue | Unlimited | 10 | Yes | ₹15/order | Daily |
| **TOTAL** | **5,000+** | **63+** | **3× redundant** | — | — |

### Failover Hierarchy (Updated)

```
Kite (primary — 3000 instruments, proven stability)
  └── Upstox (failover #1)
       └── Dhan (failover #2 — persistent token, never expires)
            └── Fyers (failover #3 — 20-level DOM)
                 └── Angel One (failover #4)
                      └── Shoonya (failover #5 — MCX primary)
                           └── Alice Blue (failover #6 — unlimited instruments)
```

MCX-specific failover:

```
Shoonya (MCX primary — zero brokerage)
  └── Kite MCX (failover)
       └── Alice Blue MCX (tertiary)
```

### Quick-Start for New Brokers

```bash
# Shoonya
pip install shoonya-api
# Docs: https://github.com/Shoonya-Dev/ShoonyaApi-py

# Alice Blue
pip install alice-blue
# Docs: https://github.com/aliceblue/alice-blue-python-library
```

Add to quick-start checklist:

- [ ] Open Shoonya (Finvasia) account → get vendor code and API secret
- [ ] Open Alice Blue account → get app ID and API secret
- [ ] Store all eight broker credential sets in secret manager
- [ ] Test Shoonya MCX WebSocket → confirm CRUDEOIL tick stream
- [ ] Test Alice Blue → confirm 2,000+ instrument subscription works without errors

---

*JUGAAD.md — One document, one philosophy: maximum intelligence, minimum rupees.*
