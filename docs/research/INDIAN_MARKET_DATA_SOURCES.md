# Indian Market Data Sources — OptionPulse Reference

> Complete reference for all Indian market data sources used in the OptionPulse India pivot.
> Version: 0.2.0 | Iteration: ITER-002 | Phase: P0 (Foundation & Indian Data Setup)
> Supersedes: FREE_MARKET_DATA_SOURCES.md (US-centric)

---

## Strategy Summary

OptionPulse pivots from US (OPRA-licensed) to Indian markets (NSE/BSE, SEBI-regulated). The key
strategic insight: **Indian exchange data is largely free or zero-marginal-cost**, eliminating the
$1,500/month OPRA license and the 3-6 month vendor approval wait.

### Why India Changes Everything

| Dimension | US (old) | India (new) |
|---|---|---|
| Primary exchange | NASDAQ/NYSE/CBOE | NSE (primary), BSE (secondary) |
| Options data license | OPRA — $1,500/month | None needed — NSE Bhavcopy is public |
| Real-time data | Paid vendor required | Free with any broker account (Zerodha, etc.) |
| Compliance regime | OPRA redistribution rules | SEBI IA Regs 2013 + RA Regs 2014 |
| Dark pool equivalent | Dark pool / TRF prints | NSE Bulk Deals + Block Deals (public) |
| 0DTE equivalent | Daily expiry | Weekly expiry (Bank Nifty / Nifty — Thursday) |
| Key instruments | SPY/QQQ options | Nifty 50, Bank Nifty, Nifty Fin Service, Nifty Midcap, stock F&O |

### Data Layer Architecture

```
Layer 1 (Live) — Broker WebSocket API (Kite Connect primary)
Layer 2 (EOD)  — NSE Bhavcopy + Option Chain scrape (free, public)
Layer 3 (Enrichment) — Macro (RBI/SEBI/MOSPI) + Sentiment + Fundamentals
```

Free tier is powered entirely by Layer 2 + Layer 3. Paid tier adds Layer 1 real-time streaming.

### Competitive Context

| Incumbent | Price | Our advantage |
|---|---|---|
| Sensibull | ₹499/month | We deliver richer signals via bulk/block + FII/DII + macro |
| Opstra | Free / ₹999 | We add AI narrative + insider digest + email delivery |
| Quantsapp | ₹999/month | Our free tier beats their paid on breadth |
| Chartink | Freemium | We focus on F&O flow, not just technicals |

---

## 1. Broker APIs — Primary Live Data Source

These are the primary source for real-time Level 1 quotes, option chain snapshots, and historical
intraday candles. All are free with a funded broker account. No exchange redistribution license
required for personal or subscriber use under respective ToS.

### 1.1 Zerodha Kite Connect (PRIMARY)

**What it provides:** Real-time WebSocket streaming quotes (Level 1), REST historical API (up to
60-day intraday 1-min candles), option chain, order placement, portfolio data.

**Access:** `pip install kiteconnect`. Requires a Zerodha trading account (zero ongoing cost for
data; brokerage charged only on trades). API key generated from Kite Developer Console. Login via
OAuth daily (session token expires at 06:00 IST next day).

**Relevance to OptionPulse:** Primary live data source for real-time alerts (paid tier). WebSocket
handles multi-instrument streaming for Nifty, Bank Nifty, and top stock F&O in a single connection.

**Rate limits / restrictions:** 3 connections per user, 200 instruments per WebSocket connection,
60 calls/minute on historical API. Commercial use allowed per Zerodha ToS for subscriber products.

**Docs:** https://kite.trade/docs/connect/v3/

---

### 1.2 Upstox API

**What it provides:** Real-time WebSocket market data feed, historical OHLCV candles (1-min to
monthly), option chain, order APIs. Well-documented v2 API.

**Access:** `pip install upstox-python-sdk`. Free with Upstox account. OAuth 2.0 auth flow.

**Relevance to OptionPulse:** Primary fallback if Kite Connect is unavailable. Also useful for
redundancy in production to avoid single-broker dependency.

**Rate limits / restrictions:** 1000 requests/hour REST; WebSocket supports 200 instruments.

**Docs:** https://upstox.com/developer/api-documentation/

---

### 1.3 Dhan Developer API

**What it provides:** Real-time WebSocket market feed, historical candles (1-min to daily),
live option chain, eDIS for delivery, portfolio APIs.

**Access:** `pip install dhanhq`. Free with Dhan account. Token-based auth, no daily re-login.

**Relevance to OptionPulse:** Good secondary option — token does not expire daily (unlike Kite),
which simplifies unattended production deployment.

**Rate limits / restrictions:** WebSocket 100 instruments per connection; REST 20 req/sec.

**Docs:** https://dhan.co/developer/

---

### 1.4 Fyers API

**What it provides:** Real-time quotes, historical candles (1-min to monthly), option chain,
WebSocket stream, order APIs.

**Access:** `pip install fyers-apiv3`. Free with Fyers account. OAuth session (similar to Kite).

**Relevance to OptionPulse:** Another viable backup broker API. Has clean Python SDK.

**Rate limits / restrictions:** 10 requests/second; WebSocket 200 instruments.

**Docs:** https://fyers.in/api/

---

### 1.5 Angel One SmartAPI

**What it provides:** Real-time market data, historical OHLCV, option chain, SmartStream WebSocket,
order placement, portfolio data.

**Access:** `pip install smartapi-python`. Free with Angel One account. TOTP-based auth.

**Relevance to OptionPulse:** Large retail broker; SmartAPI is mature and well-documented. Good
for option chain polling and historical data enrichment.

**Rate limits / restrictions:** REST 1 request/second per endpoint; WebSocket supported.

**Docs:** https://angelbroking.com/smartapi

---

### 1.6 Shoonya (Finvasia)

**What it provides:** Real-time data and full trading API. Zero brokerage on equity delivery,
low on F&O. Free data feed with account.

**Access:** Python SDK via GitHub (finvasia/shoonya). Account-based auth.

**Relevance to OptionPulse:** Cost-effective for sustained production use; zero brokerage means
no ongoing cost pressure if executing hedges or test trades.

**Docs:** https://shoonya.com/developer/

---

### 1.7 Alice Blue API (ANT IQ)

**What it provides:** Free real-time market feeds, WebSocket streams, historical data, order
management. Python SDK available.

**Access:** ANT IQ API. Account-based auth. Python client on GitHub.

**Relevance to OptionPulse:** Tertiary fallback; free real-time for Python integrations.

**Docs:** https://ant.aliceblueonline.com/

---

### 1.8 TradeSmart API

**What it provides:** Free data APIs including real-time quotes, historical candles, option chain.

**Access:** TradeSmart account required. REST + WebSocket.

**Relevance to OptionPulse:** Additional broker redundancy option for failover architecture.

**Docs:** https://tradesmartonline.in/

---

## 2. NSE Official Data — Free Exchange Sources

NSE publishes a comprehensive set of free data files daily. These form the backbone of the free
tier product. No license needed; all files are public domain per NSE's data policy.

### 2.1 NSE Bhavcopy (Daily EOD)

**What it provides:** End-of-day price, volume, delivery percentage, open interest for all
NSE-listed equities and F&O contracts. Published daily after market close (~18:00 IST).

**Access:** Direct CSV download from https://nseindia.com/all-reports. Files named by date.
Automatable via `requests` + `pandas`. Example:
```
https://archives.nseindia.com/content/historical/EQUITIES/2025/JUN/cm04JUN2025bhav.csv.zip
```

**Relevance to OptionPulse:** Core EOD signal engine. OI changes, delivery % spikes, unusual
volume — all computed from Bhavcopy. Powers the free tier daily digest.

**Rate limits / restrictions:** No stated limit; use polite delays (1-2 seconds between calls).
NSE occasionally blocks cloud IP ranges — use a residential proxy or self-hosted server.

---

### 2.2 NSE Bhavcopy Archives

**What it provides:** Historical daily Bhavcopy files since inception (~1994 for equities,
2000 for F&O). Downloadable as ZIP archives organized by year/month.

**Access:** https://nseindia.com (archives section). Historical F&O Bhavcopy:
```
https://archives.nseindia.com/content/historical/DERIVATIVES/
```

**Relevance to OptionPulse:** Backtesting the signal classifier. Building baseline OI behavior
models for each underlying and expiry series.

**Rate limits / restrictions:** Same as live Bhavcopy. One-time bulk download during setup;
then daily incremental.

---

### 2.3 NSE Historical Indices

**What it provides:** Daily index values, PE ratio, PB ratio, dividend yield for Nifty 50,
Nifty Bank, Nifty IT, Nifty Fin Service, and 70+ other indices.

**Access:** https://nseindia.com/reports-indices. CSV downloads per index per date range.

**Relevance to OptionPulse:** Nifty PE and market breadth context for AI narrative enrichment.
India VIX is tracked separately (see 2.7).

---

### 2.4 NSE Corporate Announcements (XLS)

**What it provides:** All board meetings, dividends, bonus issues, buybacks, record dates,
AGMs, rights issues for NSE-listed companies. Updated in near-real-time during market hours.

**Access:** https://nseindia.com/companies-listing/corporate-filings-announcements. XLS/CSV
downloads available. Also scrapable via NSE's internal JSON API (reverse-engineered from browser).

**Relevance to OptionPulse:** Corporate events are catalysts for unusual options activity. Used
to annotate flow signals with "ex-dividend tomorrow" or "results expected" context.

---

### 2.5 NSE Bulk / Block Deals

**What it provides:** Large trades on NSE — bulk deals (>0.5% of equity) and block deals
(negotiated large-lot trades). Includes buyer/seller name, price, quantity, and date.

**Access:** https://nseindia.com/market-data/bulk-block-deals. CSV downloadable daily.
Also available via NSE's internal JSON endpoint (browser DevTools to find exact URL).

**Relevance to OptionPulse:** The Indian equivalent of dark pool prints. Block deals by
institutional names (FII/DII/hedge funds) are significant signals. The free tier includes
daily bulk/block deal alerts in the email digest.

---

### 2.6 NSE Short Selling Data

**What it provides:** Security-wise short selling summary — quantity sold short, available for
borrowing, utilization rate.

**Access:** https://nseindia.com/market-data/short-selling. Daily CSV.

**Relevance to OptionPulse:** Short interest changes combined with options OI build/unwind
can indicate directional conviction. Used in the enrichment layer.

---

### 2.7 NSE VIX & Volatility Data

**What it provides:** India VIX (fear index based on Nifty options), historical volatility,
implied volatility data.

**Access:** https://nseindia.com/market-data/indiavix. Historical CSV downloadable.
Live VIX quote available via NSE's public JSON API.

**Relevance to OptionPulse:** India VIX > threshold triggers "elevated volatility" alerts in
the free tier. VIX term structure analysis is a paid feature.

---

### 2.8 NSE Option Chain (Live)

**What it provides:** Real-time option chain for Nifty, Bank Nifty, Nifty Fin Service, and
individual stocks. Shows strike, call/put OI, OI change, volume, LTP, IV for all expiries.

**Access:** https://nseindia.com/option-chain. The page loads data from a JSON API:
```
https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY
https://www.nseindia.com/api/option-chain-equities?symbol=RELIANCE
```
Requires session cookies (User-Agent spoofing + session init from homepage first).
Python library `nsepython` wraps this cleanly.

**Relevance to OptionPulse:** Primary source for put/call ratio, max pain calculation,
OI concentration at strikes, and unusual OI build signals. Polled every 5 minutes during
free tier; every 1 minute during paid tier (supplemented by broker WebSocket).

**Rate limits / restrictions:** NSE rate-limits aggressively. Use a 3-5 second delay between
calls. Rotating headers recommended. Do not use from cloud IPs without a proxy layer.

---

### 2.9 NSE SMS Alert Scraping

**What it provides:** Free SMS alerts for price triggers on NSE-listed stocks.

**Access:** https://nseindia.com. Registration-based service.

**Relevance to OptionPulse:** Gray area — useful for monitoring specific stocks as a
supplemental channel, but not a primary data source for automated ingestion.

**Note:** Use with caution; ToS may not explicitly permit scraping trigger confirmations.

---

## 3. BSE Official Data — Free Exchange Sources

BSE publishes parallel datasets to NSE. Useful for cross-referencing and for BSE-listed companies
not on NSE F&O (primarily SME and newer listings).

### 3.1 BSE Bhavcopy

**What it provides:** Daily EOD data for BSE-listed stocks including price, volume, and market cap.

**Access:** https://bseindia.com. Daily CSV download, similar to NSE Bhavcopy.

**Relevance to OptionPulse:** Cross-reference for stocks listed on both exchanges. BSE delivery
data provides an independent signal validation point.

---

### 3.2 BSE Block / Bulk Deals

**What it provides:** Detailed block and bulk deal history on BSE, with buyer/seller identities,
quantities, and prices.

**Access:** https://bseindia.com. Daily CSV or searchable web interface.

**Relevance to OptionPulse:** Supplements NSE bulk/block data. Some institutional trades are
preferentially done on BSE. Combined NSE+BSE block deal view is more complete.

---

### 3.3 BSE Corporate Announcements

**What it provides:** Filings and announcements from BSE-listed companies — results, board
meetings, AGMs, dividends, regulatory filings.

**Access:** https://bseindia.com/corporates/announcements.aspx. Scrapable; also has an
unofficial JSON endpoint (discoverable via browser DevTools).

**Relevance to OptionPulse:** Many mid-cap and small-cap companies file exclusively on BSE.
Corporate events calendar enrichment pulls from both NSE and BSE.

---

### 3.4 BSE Insider Trading Data

**What it provides:** Disclosures of insider trades by promoters, directors, key managerial
personnel, and persons acting in concert. SEBI mandates T+2 disclosure.

**Access:** https://bseindia.com/insider-reports. Searchable by company/date/period.

**Relevance to OptionPulse:** Insider trading digest is a free tier feature. Large promoter
buying/selling often precedes significant price moves. Combined with options OI changes,
this is a high-signal combination.

---

### 3.5 BSE Star Mutual Fund Data

**What it provides:** NAV, AUM, portfolio holdings (monthly disclosure) of Indian mutual funds.

**Access:** https://bseindia.com/markets/MF. Monthly portfolio disclosures in CSV.

**Relevance to OptionPulse:** Institutional ownership changes (MF buying/selling) provide
context for unusual options activity. Used in enrichment layer (quarterly cadence).

---

## 4. Regulatory & Government Sources

### 4.1 SEBI FPI Statistics

**What it provides:** Monthly FPI (Foreign Portfolio Investor) net inflow/outflow by asset class
(equity, debt, hybrid), registration counts, country-wise breakdown.

**Access:** https://sebi.gov.in/statistics. Monthly PDF/Excel publication.

**Relevance to OptionPulse:** FII/DII flow is a major macro signal for Indian markets. Monthly
FPI data feeds the "foreign money flow" context in AI narratives. Daily FII/DII data comes from
NSE and BSE market activity reports.

---

### 4.2 SEBI Orders & Adjudications

**What it provides:** Enforcement orders, market manipulation cases, insider trading penalties,
consent orders, adjudication orders. Publicly available.

**Access:** https://sebi.gov.in/enforcement/orders. Searchable by company/date/type.

**Relevance to OptionPulse:** Regulatory action context. If SEBI issues an order on a company,
that is material context for any options flow in that stock.

---

### 4.3 SEBI Settlement Orders (Consent)

**What it provides:** Companies paying penalties to settle SEBI cases without admitting guilt.
Ongoing publication of consent orders.

**Access:** https://sebi.gov.in. Published as PDF consent orders.

**Relevance to OptionPulse:** Supplementary regulatory context for company-specific alerts.

---

### 4.4 CDSL / NSDL Monthly FII Data

**What it provides:** Foreign portfolio investor investment limits, custodian-wise flows,
demat account statistics.

**Access:** https://cdslindia.com, https://nsdl.co.in. Monthly PDF/CSV publications.

**Relevance to OptionPulse:** Granular FII flow data at custodian level. Supplements SEBI FPI
statistics with more detailed breakdowns.

---

### 4.5 RBI DBIE (Database on Indian Economy)

**What it provides:** Comprehensive macroeconomic database — GDP, IIP (Industrial Production
Index), CPI, WPI, bank credit, forex reserves, monetary aggregates, external sector data.

**Access:** https://dbie.rbi.org.in. Web interface with data download (CSV/Excel). Also has a
REST API (registration may be required for API key).

**Relevance to OptionPulse:** Macro context layer. CPI print, IIP surprise, forex reserve
changes — all contextualize market moves for AI narratives.

---

### 4.6 RBI Monetary Policy Tools

**What it provides:** Repo rate, CRR, SLR, MSF rate, LAF (Liquidity Adjustment Facility) data,
monetary policy committee (MPC) decisions and minutes.

**Access:** https://rbi.org.in. Published on policy dates (6 per year) and updated as needed.

**Relevance to OptionPulse:** MPC decision dates are key events. Rate changes have immediate
impact on Bank Nifty (banking sector index). Event calendar integration critical.

---

### 4.7 RBI OMO / Bond Auction Calendar

**What it provides:** Government borrowing calendar, open market operations (OMO) schedule,
bond auction results, yield data.

**Access:** https://rbi.org.in. Weekly auction notifications.

**Relevance to OptionPulse:** Bond yield movements affect equity valuations. G-Sec auction
calendar provides advance visibility on liquidity events.

---

### 4.8 MOSPI (Ministry of Statistics and Programme Implementation)

**What it provides:** IIP (Index of Industrial Production), inflation series (CPI/WPI), national
accounts (GDP/GVA), employment surveys, household consumption.

**Access:** https://mospi.gov.in or https://data.gov.in. Monthly/quarterly releases.

**Relevance to OptionPulse:** Key macro data releases are market-moving events. IIP and CPI
prints drive sector-specific options activity (banking, FMCG, auto, metals).

---

### 4.9 India GDP & State-wise Data

**What it provides:** Annual and quarterly GDP, GVA by sector, state-wise economic data.

**Access:** https://mospi.gov.in or https://data.gov.in. Quarterly advance estimates.

**Relevance to OptionPulse:** GDP growth trajectory informs macro context narratives.

---

### 4.10 MCA Master Data (v1 / v3)

**What it provides:** Company master details — CIN, registered name, directors, registered
office, date of incorporation, authorized/paid-up capital, charges.

**Access:** https://mca.gov.in. Also accessible via data.gov.in bulk download. Python wrapper:
`mca-connector` on GitHub.

**Relevance to OptionPulse:** Company identity validation, director network mapping,
corporate structure for enrichment. Useful for identifying related-party unusual activity.

---

### 4.11 MCA XBRL Filings (Public)

**What it provides:** Balance sheet, P&L, cash flow in machine-readable XBRL format for
companies filing with MCA.

**Access:** https://data.gov.in and MCA portal. Bulk download available.

**Relevance to OptionPulse:** Structured fundamentals data for enrichment. Supplements
Screener.in data with raw MCA filings.

---

### 4.12 MCA21 Charge Documents

**What it provides:** Full charge creation documents — bank loans, debenture charges, pledges
on company assets.

**Access:** Public if charge ID is known. Searchable via MCA portal.

**Relevance to OptionPulse:** High-leverage signals: a company pledging shares or creating new
charges before results is material context for options flow.

---

### 4.13 Open Government Data (data.gov.in)

**What it provides:** MCA returns, economic surveys, budget speech, trade statistics, ministry
datasets across sectors.

**Access:** https://data.gov.in. REST API with API key (free registration).

**Relevance to OptionPulse:** Broad government data aggregator. Useful for sector-specific
macro signals (power consumption, trade data, agricultural output).

---

### 4.14 National Payments Corporation (NPCI)

**What it provides:** UPI transaction volumes, digital payment trends, IMPS/NEFT/RTGS data.

**Access:** https://npci.org.in. Monthly publications.

**Relevance to OptionPulse:** UPI volume is a real-time consumption proxy. Strong UPI month
is a positive signal for FMCG, fintech, and consumption-linked stocks with active options.

---

### 4.15 Ministry of Power (POSOCO)

**What it provides:** Daily electricity generation, consumption, and peak demand data across
India. Granular to state and time-of-day.

**Access:** https://posoco.in. Daily reports in PDF/CSV.

**Relevance to OptionPulse:** Power consumption is a leading indicator of industrial activity.
Useful for metals, cement, and manufacturing sector option flow context.

---

### 4.16 FAOSTAT / Agmarknet

**What it provides:** Agricultural commodity prices and mandi (market yard) arrivals — onion,
tomato, wheat, rice, pulses by district/state.

**Access:** https://agmarknet.gov.in. Daily price data.

**Relevance to OptionPulse:** Agri commodity prices directly impact CPI prints, which move
FMCG and rural consumption stocks. Seasonal patterns visible.

---

### 4.17 TenderWizard / Government eMARKETPLACE (GeM)

**What it provides:** Government tenders awarded to listed companies — order values, categories,
government departments.

**Access:** https://gem.gov.in. Searchable public portal.

**Relevance to OptionPulse:** Large order wins are catalysts. A listed defense/infra company
winning a GeM order before options expiry is a high-signal event.

---

### 4.18 Trading Economics India (Free Tier)

**What it provides:** India macro indicators, forecasts, and charts — GDP, inflation, interest
rates, unemployment, trade balance, forex.

**Access:** https://tradingeconomics.com/india. Free tier web access; API requires paid plan.

**Relevance to OptionPulse:** Quick macro data aggregation and consensus forecasts for context.
Use for display/narrative; do not rely on API (rate-limited on free tier).

---

### 4.19 Investing.com India Economic Calendar

**What it provides:** Live economic event calendar with actual vs. forecast vs. previous for
all major Indian data releases (CPI, IIP, GDP, trade, RBI decisions).

**Access:** https://in.investing.com/economic-calendar. Free web scraping.

**Relevance to OptionPulse:** Event calendar is essential for flagging "high-impact event
tomorrow" in alerts. Pre-event options activity is a key signal category.

---

## 5. Fundamentals & Aggregator Sources

### 5.1 Screener.in

**What it provides:** 10-year financials, ratios (PE, ROE, ROCE, debt), peer comparison,
quarterly results, shareholding pattern, concall snippets for 5,000+ Indian companies.

**Access:** https://screener.in. Free account. Data scrapable (be respectful of ToS; use
official export where available). No official API.

**Relevance to OptionPulse:** Fundamental context for stock-specific options signals. "Stock
with unusual call buying has ROE 25% and debt-free" adds narrative quality.

---

### 5.2 Trendlyne

**What it provides:** Analyst estimates, forecaster consensus, insider trades aggregator,
bulk deals aggregator, DVM (Durability-Valuation-Momentum) screener, earnings calendar.

**Access:** https://trendlyne.com. Free tier with limitations; Pro paid. Web scrapable on
free tier. Insider trading page: https://trendlyne.com/insider-trading.

**Relevance to OptionPulse:** Insider activity aggregator (InsiderActivityScreener) is
directly usable for the free tier insider trading digest. Earnings calendar for event context.

---

### 5.3 Tijori Finance

**What it provides:** Deep qualitative research, annual report dissection, segment analysis,
management discussion summaries, industry breakdown.

**Access:** https://tijorifinance.com. Free tier available; Pro paid.

**Relevance to OptionPulse:** Qualitative enrichment layer. Useful for sector context in AI
narratives — e.g., "Auto sector seeing unusual call buying; segment EBITDA margins improving."

---

### 5.4 Tickertape by Smallcase

**What it provides:** Stock scorecards, mutual fund screens, ETF analysis, smart screener,
portfolio tools.

**Access:** https://tickertape.in. Free with account.

**Relevance to OptionPulse:** Scorecard data (quality, valuation, sentiment scores) can
enrich stock-level options signals with a quick fundamental snapshot.

---

### 5.5 MarketScreener India

**What it provides:** Financial statements, consensus estimates, analyst coverage list,
dividend history, EPS forecasts.

**Access:** https://in.marketscreener.com. Free with registration.

**Relevance to OptionPulse:** Analyst consensus for EPS surprises context. If a stock beats
estimates, the options flow analysis gains that context.

---

### 5.6 Simply Wall St (Free Limited)

**What it provides:** Visual stock analysis for Indian large-caps — snowflake scores, valuation,
financial health, dividend, future growth.

**Access:** https://simplywall.st. Free limited (5 stocks/month).

**Relevance to OptionPulse:** Supplementary qualitative visual context. Limited free tier
means use sparingly or cache results.

---

### 5.7 Gurufocus India

**What it provides:** Value investing metrics, DCF valuation, insider trading data,
Warren Buffett / guru portfolio tracking.

**Access:** https://gurufocus.com. Free limited; Premium paid.

**Relevance to OptionPulse:** DCF and fair value estimates for enrichment narrative. "Trading
at 40% discount to intrinsic value" as context for bullish options flow.

---

## 6. News & Media Sources

Real-time news context for options flow is important for the "why did this happen" narrative.
All sources below are free tier web access.

| Source | URL | What it provides | Relevance |
|---|---|---|---|
| Moneycontrol | moneycontrol.com | Live quotes, news, corporate actions, board meetings, expert views | Primary Indian financial news source; RSS available |
| Economic Times Markets | economictimes.indiatimes.com/markets | Market news, analyst calls, stock recommendations | High-volume news; major corporate announcements |
| Livemint | livemint.com | Market and business news, data-driven articles | Quality journalism; useful for macro narratives |
| BQ Prime (BloombergQuint) | bqprime.com | High-quality business journalism, market wrap, interviews | Best quality financial journalism in India |
| CNBC-TV18 | cnbctv18.com | Live TV transcripts, market-moving interviews | Breaking market news; influencer analyst calls |
| Zee Business | zeebiz.com | Market news, market-moving retail tips | Retail sentiment indicator |
| Financial Express | financialexpress.com | Corporate news, economy, markets | Broad business coverage |
| Business Standard | business-standard.com | Market news, policy, editorials | Authoritative policy and market coverage |
| ET Now | timesnownews.com/business-news | Live business news channel transcripts | Breaking corporate news |
| Reuters India | reuters.com/world/india/ | Wire service articles, exclusive company news | International wire; M&A exclusives |
| Bloomberg India (public) | bloomberg.com/asia | Delayed articles and market data | Delayed but authoritative global context |
| Google Finance India | google.com/finance | Simple stock quotes, news, fundamentals | Quick lookup; aggregates news from multiple sources |

**News ingestion strategy:** RSS feeds from ET, Moneycontrol, Business Standard. Keyword
extraction for company names, then cross-reference with active options alerts.

---

## 7. Open-Source Libraries

These Python libraries wrap the NSE/BSE APIs and simplify data ingestion. All are free and
actively maintained (verify GitHub activity before production use).

### 7.1 yfinance with .NS / .BO Symbols

**What it provides:** Free historical OHLCV prices, dividends, splits, fundamentals for any
NSE-listed stock (suffix `.NS`) or BSE-listed stock (suffix `.BO`). Also provides index data.

**Access:** `pip install yfinance`. No account needed. Example:
```python
import yfinance as yf
nifty = yf.download("^NSEI", start="2020-01-01")  # Nifty 50
reliance = yf.download("RELIANCE.NS", period="1y", interval="1d")
```

**Relevance to OptionPulse:** Fastest path to historical data for backtesting. 1-min intraday
available for last 7 days. Daily data goes back years. Fundamentals (PE, EPS) accessible.

**Rate limits / restrictions:** Unofficial API (Yahoo Finance). No SLA. Can break without
notice. Use for backtesting; do not rely on for production live data.

---

### 7.2 NSEpy

**What it provides:** Python library for NSE historical equity and derivatives data. Option chain
history, index data, futures data.

**Access:** `pip install nsepy`. GitHub: https://github.com/swapniljariwala/nsepy.

**Relevance to OptionPulse:** Historical options data (OI, volume by strike/expiry) for
backtesting the F&O classifier.

**Note:** Library may have maintenance gaps; verify current functionality before production use.

---

### 7.3 NsePython

**What it provides:** Python library wrapping NSE's public APIs — live option chain, corporate
announcements, futures data, index data.

**Access:** `pip install nsepython`. GitHub: https://github.com/aeron7/nsepython.

**Relevance to OptionPulse:** Preferred library for NSE option chain polling (handles cookie
management automatically). Used in the data abstraction layer (ADR-0010).

---

### 7.4 NseTools

**What it provides:** Python library for NSE data — stock quotes, market status, top gainers/
losers, advances/declines.

**Access:** `pip install nsetools`. GitHub.

**Relevance to OptionPulse:** Quick market breadth data. Supplements Bhavcopy for real-time
breadth signals.

---

### 7.5 MCA21 API via Python (mca-connector)

**What it provides:** Python wrapper for MCA company filings — master data, director details,
charge documents.

**Access:** GitHub: `mca-connector`. No account needed for public data queries.

**Relevance to OptionPulse:** Corporate structure enrichment. Director/promoter identity
validation for insider trading context.

---

## 8. Social & Sentiment Sources

### 8.1 Reddit r/IndianStreetBets

**What it provides:** Retail investor chatter, stock ideas, memes, loss porn, and occasional
genuine market insights from Indian retail traders.

**Access:** https://reddit.com/r/IndianStreetBets. Reddit API (free, requires app registration).
`pip install praw` for Python access.

**Relevance to OptionPulse:** Retail sentiment layer. Stocks trending on ISB often see retail
options activity. Anti-signal for contrarian alerts (heavy retail bullishness = caution).

**Rate limits:** Reddit API: 60 requests/minute on free tier.

---

### 8.2 Reddit r/DalalStreetTalks

**What it provides:** More analytical Indian market subreddit — sector analysis, macro
discussions, portfolio reviews.

**Access:** Same as above. `pip install praw`.

**Relevance to OptionPulse:** Higher-quality sentiment signal than ISB. Good for identifying
emerging themes (e.g., "everyone talking about PSU banks" = sector flow alert).

---

### 8.3 ValuePickr Forum

**What it provides:** Seasoned Indian investors discussing individual stocks with deep
fundamental analysis. Long-term orientation but high signal quality.

**Access:** https://valuepickr.com/forum. Free web; no official API.

**Relevance to OptionPulse:** Quality filter for stock-specific options signals. A stock with
active ValuePickr discussion + unusual OI build is high-conviction.

---

### 8.4 Traderji Forum

**What it provides:** Indian trading community focused on technical analysis, F&O trading
strategies, and market discussions.

**Access:** https://traderji.com. Free web; no official API.

**Relevance to OptionPulse:** F&O-specific retail sentiment. Useful for understanding retail
options strategies that might be influencing OI patterns.

---

### 8.5 StockTwits (India Symbols)

**What it provides:** Ticker-specific sentiment and short-form trading ideas for Indian stocks
(using NSE ticker symbols).

**Access:** https://stocktwits.com. Free API available (rate limited).

**Relevance to OptionPulse:** Ticker-level sentiment scoring. Lower signal quality than
ValuePickr but more real-time.

---

### 8.6 Twitter / X (Indian FinTwit)

**What it provides:** SEBI-registered research analysts, fund managers, and traders share
real-time market views. High-impact when big names post.

**Access:** https://x.com. Free API tier: 1,500 tweets/month read access. Filtered by
accounts tagged as Indian FinTwit (maintain a curated list).

**Relevance to OptionPulse:** Real-time sentiment from informed participants. Used for
"what are analysts saying about X" enrichment. SEBI-registered RA tweets carry more weight
but require careful handling (do not present their views as our analysis — cite as "public tweet").

**Rate limits / restrictions:** X API v2 free tier is very limited (1,500 reads/month).
Production use requires Basic tier ($100/month) or scraping (gray area per ToS).

---

### 8.7 YouTube Transcripts (Zee Business, ET Now)

**What it provides:** Transcribed scripts from Indian financial TV shows — analyst
recommendations, management interviews, sector analyses.

**Access:** `pip install youtube-transcript-api`. Works on any YouTube video with captions.
Target channels: Zee Business, ET Now, CNBC-TV18, BQ Prime.

**Relevance to OptionPulse:** Management commentary context. If a CEO appears on ET Now and
mentions guidance, that is material context for options flow in that stock.

---

### 8.8 Google Alerts / Talkwalker Alerts

**What it provides:** Keyword-based web monitoring — company name, CEO name, sector terms.
Delivers alerts via email or RSS when new content matches keywords.

**Access:** https://google.com/alerts. Free, no API needed. Configure RSS output and poll.

**Relevance to OptionPulse:** Low-tech but reliable early warning system for corporate events
(mergers, regulatory actions, management changes) before they appear in structured data feeds.

---

## 9. Alternative & Unconventional Data Sources

These sources provide "alternative" signals that incumbents (Sensibull, Opstra) do not offer.
This is the differentiation layer.

### 9.1 MarineTraffic (Free)

**What it provides:** Real-time ship movements at Indian ports — Mundra, JNPT, Chennai, Vizag.
Vessel types, cargo categories, port calls.

**Access:** https://marinetraffic.com. Free web tier; limited API on free plan.

**Relevance to OptionPulse:** Import/export volume proxy. Unusual port activity at Mundra
(Adani port) or JNPT can correlate with auto, commodity, or logistics stock flow signals.

---

### 9.2 FlightRadar24 / FlightAware (Free)

**What it provides:** Airline traffic data — route frequency, load factor proxies, fleet
utilization for IndiGo, SpiceJet, Air India.

**Access:** https://flightradar24.com. Free web; API paid.

**Relevance to OptionPulse:** Aviation sector proxy. IndiGo (INDIGO) and SpiceJet have
active options markets. Load factor improvements are positive catalysts.

---

### 9.3 Indian Meteorological Department (IMD)

**What it provides:** Monsoon progress tracker, district-level rainfall data, seasonal forecasts.

**Access:** https://mausam.imd.gov.in. Free web and API (MOSDAC portal).

**Relevance to OptionPulse:** Monsoon is the most important macro variable for India. Below-
normal rainfall → bad for agri, rural consumption, FMCG. Good monsoon → positive for Nifty.
Bank Nifty options activity often spikes around IMD monsoon forecast releases.

---

### 9.4 Central Water Commission (CWC)

**What it provides:** Live reservoir levels across India's major 150 reservoirs. Updated weekly.

**Access:** https://cwc.gov.in. Free PDF/web download.

**Relevance to OptionPulse:** Reservoir levels proxy for hydropower generation and agricultural
water availability. Below-average levels in key basins are a risk signal for power and agri stocks.

---

### 9.5 DelistedStock / Chittorgarh Community

**What it provides:** Community tracking of delisting offers, buyback tender offers, open offers,
and M&A arbitrage opportunities in Indian markets.

**Access:** https://chittorgarh.com and related forums. Free web.

**Relevance to OptionPulse:** Corporate action signals. A buyback or open offer announcement
drives very specific options strategies (put selling, synthetic positions). Tracking these events
adds a differentiated signal category.

---

## 10. Third-Party API Providers (Free Tiers)

These global APIs provide Indian data on free tiers with rate limits. Useful for redundancy
and backtesting but not reliable enough for production primary use.

| Provider | Free Tier | Indian Coverage | Notes |
|---|---|---|---|
| Yahoo Finance (yfinance) | Unlimited (unofficial) | Full NSE/BSE via .NS/.BO | No SLA; can break; best for backtesting |
| Alpha Vantage | 5 calls/min, 500/day | NSE via symbol.INDIA, BSE | Decent EOD coverage; fundamental data limited |
| Twelve Data | 800 requests/day | NSE and BSE | Good intraday; WebSocket on paid |
| MarketStack | 1,000 requests/month | BSE and NSE EOD | Too limited for production use |
| Financial Modeling Prep | 250 calls/day | Some Indian companies | Quarterly financials; inconsistent India coverage |
| EOD Historical Data (EODHD) | 20 calls/day | NSE, BSE EOD | Too limited; upgrade path reasonable |
| Finnhub | 60 calls/min | Indian large-caps | Global data; India coverage partial |
| Polygon.io | Limited | NSE indices, limited equities | Very limited India coverage on free tier |

**Recommendation:** Use yfinance for backtesting, NSE Bhavcopy for production EOD. Do not
build production pipelines on free tiers of paid API providers.

---

## 11. Paid / Commercial Sources (Future Reference)

These are institutional-grade sources for consideration when revenue justifies the expense.
Do not prioritize before reaching sustainable revenue.

| Source | Category | What it provides | Approximate cost |
|---|---|---|---|
| Bloomberg Terminal | Terminal/API | Complete Indian coverage: real-time NSE/BSE, bond, FX, analytics | $24,000/year/seat |
| Refinitiv Eikon/Workspace | Terminal/API | Indian market depth, StreetEvents transcripts, earnings calls | $22,000+/year |
| CMIE Prowess IQ | Database | Gold standard: 50,000+ Indian companies, 30-year financials | ₹50,000-₹2L/year |
| Capitaline | Database | Detailed financials, quarterly, ratios, corporate history | ₹30,000-₹1L/year |
| Ace Equity | Database | Screener, MCA docs, director maps, 10-year financials | ₹25,000-₹80,000/year |
| Prime Database | Database | Primary market tracker: IPOs, rights issues, M&A | ₹50,000+/year |
| Venture Intelligence | Database | Private company financials, VC/PE deal flow | Custom pricing |
| Tijori Finance Pro | Research | Institutional quality sector analysis | ₹10,000-₹25,000/year |
| Trendlyne Pro | Research | Forecaster upgrades/downgrades, advanced DVM screeners | ₹5,000-₹15,000/year |
| StockEdge Premium | Research/Tool | Advanced scans, delivery and volume analytics | ₹2,500-₹10,000/year |
| TickerPlant (ION) | Data Feed | Authorized real-time NSE/BSE/MCX tick-by-tick | Custom; ₹1L+/year |
| Global Datafeeds (GDF) | Data Vendor | Authorized exchange feed for Amibroker, NinjaTrader, Python | ₹30,000-₹1L/year |
| TrueData | Data Vendor | Real-time and historical tick data, WebSocket API | ₹5,000-₹20,000/month |
| Accord Fintech | Data Feed | Real-time corporate filings API | Custom pricing |
| Reuters News / PTI Feed | Newswire | Real-time Indian business and political news | Custom; high cost |
| Cogencis (Reuters) | Newswire | Exclusive Indian macro, policy, corporate news | Custom pricing |
| Crisil Research / ICRA Analytics | Research | Sector reports, company grading, default studies | ₹25,000+/report |
| Morningstar India | Platform | Mutual fund analytics, portfolio X-ray | ₹10,000-₹50,000/year |
| Value Research Premium | Web | Detailed mutual fund portfolio overlap, star ratings | ₹3,000-₹7,000/year |
| S&P Capital IQ | Platform | Global platform with deep Indian public and private financials | $10,000+/year |
| FactSet | Platform | Indian company data, supply chain relationships, ownership | $10,000+/year |

---

## 12. Data Source Priority Matrix

Which sources are used in which product tier:

| Source | Free Tier | Paid Tier | Backtesting | Enrichment |
|---|---|---|---|---|
| **NSE Bhavcopy (Daily)** | Yes (core) | Yes | Yes | Yes |
| **NSE Bhavcopy Archives** | — | — | Yes | — |
| **NSE Option Chain (scrape)** | Yes (5-min poll) | Yes (1-min) | — | Yes |
| **NSE Bulk / Block Deals** | Yes (daily) | Yes (daily) | Yes | Yes |
| **NSE VIX** | Yes | Yes | Yes | Yes |
| **NSE Historical Indices** | — | — | Yes | Yes |
| **NSE Corporate Announcements** | Yes | Yes | — | Yes |
| **NSE Short Selling** | Yes | Yes | Yes | Yes |
| **BSE Bhavcopy** | Reference | Reference | Yes | — |
| **BSE Block / Bulk Deals** | Yes (daily) | Yes (daily) | Yes | Yes |
| **BSE Insider Trading** | Yes (digest) | Yes (digest) | — | Yes |
| **BSE Corporate Announcements** | Yes | Yes | — | Yes |
| **Zerodha Kite Connect (WS)** | — | Yes (real-time) | — | — |
| **Upstox API** | — | Fallback | — | — |
| **Dhan API** | — | Fallback | — | — |
| **Fyers API** | — | Fallback | — | — |
| **Angel One SmartAPI** | — | Fallback | — | — |
| **yfinance (.NS/.BO)** | — | — | Yes | — |
| **NSEpy / NsePython** | — | — | Yes | Yes |
| **SEBI FPI Statistics** | Yes (monthly) | Yes (monthly) | — | Yes |
| **RBI DBIE** | Yes (macro) | Yes (macro) | — | Yes |
| **RBI Monetary Policy** | Yes (events) | Yes (events) | — | Yes |
| **MOSPI (CPI, IIP)** | Yes (events) | Yes (events) | — | Yes |
| **Screener.in** | Yes (cache) | Yes | — | Yes |
| **Trendlyne (insider)** | Yes (digest) | Yes | — | Yes |
| **Moneycontrol / ET RSS** | Yes | Yes | — | Yes |
| **Reddit ISB / DST** | Yes (weekly) | Yes | — | Yes |
| **Google Alerts** | Yes | Yes | — | Yes |
| **YouTube Transcripts** | — | Yes | — | Yes |
| **IMD Monsoon** | Yes (seasonal) | Yes | — | Yes |
| **Alpha Vantage / Twelve Data** | Backup | Backup | Yes | — |

**Legend:**
- `Yes (core)` — non-negotiable, must work
- `Yes` — used in this tier
- `Fallback` — used if primary fails
- `Reference` — consulted but not in primary pipeline
- `Backup` — used if primary sources fail
- `—` — not used in this context

---

## 13. SEBI Compliance Considerations for Data Redistribution

This section governs what we can and cannot do with the data we collect.

### 13.1 What is Permitted

**NSE Bhavcopy / BSE Bhavcopy:** Published as public domain. Free redistribution permitted.
No license required. This is the legal foundation of our free tier.

**Derived signals from Bhavcopy:** Computing OI change, put/call ratio, unusual volume flags
from Bhavcopy is permitted. We are producing derived data, not redistributing raw exchange data.

**Broker API data (Kite Connect):** Per Zerodha ToS, data from Kite Connect may be used for
building subscriber-facing products. Verify the specific clause in the current ToS before
production launch. Do not redistribute raw tick data to users — process and deliver signals only.

**Public government data (SEBI, RBI, MOSPI, MCA):** All public domain. Freely usable.

**News scraping:** Fair use for internal processing. Do not republish full article text.
Extract key facts and cite the source in AI narratives.

### 13.2 What Requires Caution

**NSE Option Chain scrape:** NSE's ToS prohibits automated scraping without license. We use it
for internal signal generation, not redistribution. Low legal risk for internal use; higher risk
if we republish raw option chain data verbatim to users. Deliver signals (OI concentration at
strike X), not raw chain data.

**Real-time exchange data redistribution:** If we deliver real-time prices to subscribers via
our API, we may need an NSE/BSE redistribution license (separate from OPRA but analogous).
The free tier avoids this by using EOD Bhavcopy. The paid tier delivers real-time alerts (not
raw feeds), which is a signal product, not a data feed — lower compliance exposure.

**Insider trading data:** Permissible to aggregate and report BSE/SEBI public disclosures.
Do not characterize insider trades as recommendations. Use "Promoter bought X shares per BSE
disclosure dated Y" — factual only.

### 13.3 SEBI Regulatory Classification

**OptionPulse is a data/research product, not an investment adviser or research analyst.**

- **SEBI (Investment Advisers) Regulations 2013:** We do not provide personalized investment
  advice. We provide data signals and factual narratives. We must not use language that constitutes
  advice (B-AI-1 / ADR-0002 — descriptive-only AI rule applies here identically to the US version).

- **SEBI (Research Analysts) Regulations 2014:** We do not produce "research reports" as defined
  under these regulations (target prices, buy/sell recommendations). Our AI narratives are
  descriptive data summaries, not research reports.

- **Required disclaimer (all outputs):** "This is a data intelligence product. Nothing here
  constitutes investment advice or a research report. Past options activity does not predict
  future price movements. Consult a SEBI-registered adviser before making investment decisions."

- **Registration not required** as of 2024 for data aggregation products that do not provide
  personalized advice or recommendations. Verify with legal counsel before scaled commercial launch.

### 13.4 Append-Only Compliance Tables

The append-only requirement (ADR-0003, B-CMP-2) carries forward unchanged. All audit events,
subscriber status changes, and signal delivery records must be append-only. Never UPDATE or DELETE
from `status_attestations` or `audit_log`.

---

## 14. Key Gaps and Workarounds

### Gap 1: No Historical Intraday Options Data (Free)

**Problem:** No free source for historical 1-min intraday options data (required for backtesting
intraday signal strategies).

**Workaround:**
1. Start collecting from day one using broker API — build our own historical database.
2. Use daily Bhavcopy for EOD OI-based backtesting (sufficient for free tier signals).
3. NSEpy has some historical options data but coverage is inconsistent.
4. TrueData (paid) is the cleanest paid option when budget allows.

---

### Gap 2: NSE Scraping Reliability

**Problem:** NSE website frequently blocks cloud IPs, changes internal API endpoints, and rate-
limits aggressively.

**Workaround:**
1. Use `nsepython` library — maintained community handles header rotation.
2. Self-host the ingestion service on a residential ISP connection (Gitea CI runner at home).
3. Cache option chain snapshots aggressively (5-minute TTL for free tier is acceptable).
4. Fall back to broker API (Kite/Upstox) option chain endpoint when NSE direct fails.

---

### Gap 3: No Free Real-Time FII/DII Daily Data

**Problem:** SEBI FPI statistics are monthly. Daily FII/DII data is published by NSE and BSE
in their market activity reports, but parsing is manual.

**Workaround:**
1. Parse NSE/BSE daily market activity PDF/CSV reports — available after market close.
2. Moneycontrol publishes FII/DII data intraday from its own sources; scrape their API.
3. Daily FII/DII data in the free tier digest is T+1 (previous day), not real-time. Acceptable
   for EOD email digest.

---

### Gap 4: Twitter/X API Limitations

**Problem:** X API free tier gives only 1,500 reads/month — insufficient for real-time FinTwit
monitoring.

**Workaround:**
1. Maintain a curated list of 20-30 high-signal Indian FinTwit accounts.
2. Manual curation on weekly basis for free tier (not automated).
3. Consider X Basic API ($100/month) if FinTwit signals prove valuable in paid tier.
4. Google Alerts as a partial substitute for keyword monitoring.

---

### Gap 5: Broker API Session Management

**Problem:** Kite Connect session tokens expire daily at 06:00 IST. Unattended production
deployment requires daily re-authentication.

**Workaround:**
1. Automate Kite login via Playwright/Selenium with TOTP (stored in secrets manager, B-SEC-1
   compliant — never hardcoded).
2. Prefer Dhan API as primary for unattended deployment — Dhan tokens do not expire daily.
3. Implement circuit breaker: if Kite session fails, fall back to Upstox or Dhan automatically.

---

### Gap 6: No Free Tick-by-Tick Historical Data

**Problem:** For high-frequency signal research, tick data is needed. No free source exists.

**Workaround:**
1. Build tick archive from day one using Kite WebSocket — store in TimescaleDB / ClickHouse.
2. Use 1-minute candles from broker API as proxy for tick analysis (sufficient for our signal types).
3. Defer tick-level strategies to after first revenue milestone.

---

## 15. Implementation Priority

Based on the plan structure (P0 → P1 → P2 → P3 → FREE → PAID):

### P0 (Current): NSE Data Abstraction Layer

1. `nsepython` integration for option chain polling
2. NSE Bhavcopy daily downloader (equity + F&O)
3. NSE Bulk/Block deals daily downloader
4. India VIX daily tracker
5. Kite Connect adapter (ADR-0010) with Dhan fallback

### P1: Ingestion & Classifier

6. BSE Bhavcopy + bulk/block deals parallel ingestion
7. BSE Insider Trading daily parser
8. NSE Corporate Announcements parser
9. RBI / MOSPI event calendar integration

### P2: Enrichment & AI

10. Screener.in cached fundamentals fetcher
11. Trendlyne insider aggregator
12. Moneycontrol / ET RSS news parser
13. Reddit r/ISB sentiment scorer
14. IMD monsoon tracker (seasonal)
15. SEBI FPI monthly parser

### FREE Tier Launch

16. All P0-P2 sources operational
17. Daily email digest via Listmonk
18. Free tier signals: top 5 unusual OI, daily bulk/block digest, India VIX alert, PCR, FII/DII flow, insider digest

### PAID Tier Launch

19. Kite Connect real-time WebSocket pipeline
20. Sub-5-minute option chain polling
21. Real-time bulk/block deal alerts
22. Custom filters and thresholds
23. Historical signal access

---

---

## 16. Jugaad Stack — Free Data Through Creative Legal Means

This section documents legal, creative approaches to maximize data coverage at zero cost. The
Jugaad Stack is how a solo founder competes with well-funded incumbents — five broker accounts,
open source wrappers, public channel reading, and free API tier stacking combine to deliver
institutional-grade coverage at zero ongoing cost.

### 16.1 Multi-Broker API Multiplier

Open five Indian broker accounts, each free, and run all five APIs simultaneously. The result:
5× redundancy, effectively multiplied rate limits, and zero single point of failure. Each
broker's API is free with a funded account — no brokerage charged unless you trade.

| Broker | API Key Type | Rate Limit | Best For | Failover Order |
|---|---|---|---|---|
| Kite Connect (Zerodha) | Daily OAuth | 60 hist/min; 3 WS connections; 200 instruments/conn | Primary live data; deepest ecosystem | 1st |
| Upstox API v2 | OAuth 2.0 | 1,000 req/hr REST; 200 instruments/WS | Failover; independent option chain | 2nd |
| Dhan API | Persistent token | 20 req/sec REST; 100 instruments/WS | Unattended production (no daily re-login) | 3rd |
| Fyers API v3 | Daily OAuth | 10 req/sec REST; 200 instruments/WS | Tertiary backup; clean Python SDK | 4th |
| Angel One SmartAPI | TOTP auth | 1 req/sec REST; WebSocket supported | Historical bulk download; fifth fallback | 5th |

**Combined strategy:** Run Kite WebSocket as the primary live stream. If Kite session fails
(daily 06:00 IST expiry), the circuit breaker auto-promotes Dhan (persistent token, no daily
re-login required). Upstox covers the option chain endpoint independently. Angel One handles
bulk historical downloads where the 1 req/sec limit is acceptable.

**Effective combined rate:** All five APIs running simultaneously in non-overlapping roles gives
15+ effective REST calls/second and 3 independent WebSocket streams — more than sufficient for
Nifty 50 + Bank Nifty + top 50 stock F&O monitoring.

---

### 16.2 Free API Tier Stacking

Free tiers are per account, not per person. Registering multiple email addresses (each a valid
account) to obtain additional free API keys is generally permitted by provider ToS. Confirm the
specific ToS for each provider before production use.

| Provider | Free Tier (1 key) | Keys Practical | Combined Daily Limit | Notes |
|---|---|---|---|---|
| Alpha Vantage | 5 calls/min, 500/day | 3 | 15 calls/min, 1,500/day | EOD prices, fundamentals |
| Twelve Data | 800 requests/day | 3 | 2,400/day | Good intraday candles; WebSocket on paid |
| Finnhub | 60 calls/min | 3 | 180 calls/min | Global; partial India coverage |
| Financial Modeling Prep | 250 calls/day | 2 | 500/day | Quarterly financials; inconsistent India |
| Polygon.io | Limited | 2 | Limited | Very limited India; not worth stacking |

**Legal note:** Free tiers are priced and scoped per account. Registering multiple accounts
with distinct email addresses is standard practice (developers do this routinely for testing
and production environments). It is not circumventing a paywall — each account independently
qualifies for and receives the free tier. Do not reuse or share API keys across accounts.

**Practical limit:** Stacking beyond 3-4 keys per provider produces diminishing returns —
NSE Bhavcopy and broker APIs cover the gap better. Use stacking specifically for redundancy
on providers where a single outage would leave a gap.

---

### 16.3 YouTube Transcript Intelligence

The `youtube-transcript-api` Python library (MIT license) fetches transcripts directly from
YouTube's own transcript delivery mechanism — not scraping HTML, not bypassing any paywall.
YouTube makes transcripts available for captioned videos via its own API. This is completely
legal and widely used.

**Target channels (Indian financial TV):**
- ET Now (Economic Times live channel)
- Zee Business (largest retail investor TV)
- CNBC-TV18 (institutional-grade market coverage)
- BQ Prime / Bloomberg Quint
- NDTV Profit

**Implementation pattern:**
```python
from youtube_transcript_api import YouTubeTranscriptApi
import re

# Poll each channel's latest video every 15 minutes
# YouTube Data API v3 (free, 10,000 units/day) → get latest video IDs per channel
# Then fetch transcript per video ID

def extract_ticker_mentions(transcript_text: str) -> list[dict]:
    # NSE-style tickers: all-caps 2-10 chars, or company names from a known list
    # Regex pass first, then company-name NER pass
    nse_ticker_pattern = r'\b([A-Z]{2,10})\b'
    quantity_pattern = r'(?:target|price|level|support|resistance)\s+(?:of\s+)?(\d+(?:,\d+)*)'
    ...
```

**Expected yield:** 20-40 distinct ticker mentions per day across all channels. ET Now and
Zee Business produce 3-6 videos per market day; CNBC-TV18 another 4-8. Each video is
5-30 minutes of transcript text.

**Signal type:** YOUTUBE_SENTIMENT (signal #25). Triggers when a stock appears in 3+
analyst calls on the same day with consistent directional language, or when a CEO/CFO
mentions specific guidance figures.

**Rate limits:** YouTube Data API v3 has 10,000 units/day free. A channels.list +
videos.list + 20 transcript fetches costs approximately 100-150 units. Comfortably within
free tier for 5 channels × 5 videos/day.

---

### 16.4 Telegram Public Channel Intelligence

The `Telethon` library reads public Telegram channels using your personal Telegram account's
API credentials — not scraping, not bypassing auth. Reading public channels is equivalent
to reading a public website; Telegram explicitly allows it via their MTProto API.

**Setup (one-time, 2 minutes):**
1. Go to https://my.telegram.org (free, requires your phone number)
2. Create a new application → receive `api_id` and `api_hash`
3. Use these credentials with Telethon — store in secrets manager (B-SEC-1 compliant)
4. No approval process; credentials are instant

**Channels to monitor (examples):**
- @NSEIndia (official NSE announcements)
- @BSEIndia (official BSE announcements)
- Indian financial news channels (search Telegram for verified financial channels)
- Market commentary channels with large followings

**Pattern detection — operator pump detection:**
An "operator" (market manipulator) coordinating a pump will typically send coordinated buy
messages to multiple channels in a short window (< 30 minutes), often mentioning a specific
stock with specific price targets and "limited time" language. This pattern is detectable:

```python
# Coordinated mention detector
# Same stock mentioned in 3+ unrelated channels within 20 minutes
# + "buy now" / "target" / "sure shot" language
# = OPERATOR_PUMP_DETECTED alert (informational — do NOT trade on this)
```

**Legal position:** Reading public channels is unambiguously legal. The signal value is in
detection and avoidance — OptionPulse flags operator patterns so users know to be cautious
about unusual OI in that stock, not to participate.

**Telethon rate limits:** Telegram MTProto is generous for read-only operations. Polling
100 channels every 5 minutes is well within limits.

---

### 16.5 Alternative Data Sources (All Free)

These free public data sources provide proxy signals that no incumbent (Sensibull, Opstra,
Chartink) currently incorporates. Combined with F&O signals, they add macro context that
differentiates OptionPulse.

| Source | URL | Update Frequency | Proxy For | Relevant Stocks |
|---|---|---|---|---|
| POSOCO (power grid) | posoco.in | Daily | Industrial/manufacturing activity | Metals, cement, auto, industrials |
| IMD monsoon tracker | mausam.imd.gov.in | Daily during June-Sept | Agricultural output, rural demand | FMCG, MFI, agri input stocks |
| MarineTraffic (free) | marinetraffic.com | Live (limited free) | Import/export volumes at Indian ports | Adani Ports, JSW Steel, commodity stocks |
| FlightRadar24 (free) | flightradar24.com | Live (limited free) | Aviation sector utilization | IndiGo (INDIGO), SpiceJet |
| NPCI UPI data | npci.org.in | Monthly | Digital payment volumes, consumption | Paytm, HDFC Bank, SBI, fintech |
| GeM portal | gem.gov.in | Real-time | Government tender awards | L&T, BEML, BEL, Bharat Electronics, IRCTC |
| CWC reservoir levels | cwc.gov.in | Weekly | Hydropower output; irrigation | NHPC, Tata Power (hydro segment) |

**Implementation notes:**
- POSOCO: Scrape daily PDF; extract total generation number. 5% week-on-week increase in
  electricity demand → positive signal for industrials options flow.
- GeM: Poll tender award announcements. Filter for NSE F&O-eligible companies. GeM order win
  for a listed company before options expiry = catalyst for call buying context.
- NPCI: Monthly UPI volume release is a scheduled event. Surprise beat → positive for fintech
  and consumption names. Add to event calendar (alongside IIP, CPI, GDP).

---

## 17. NSE Hidden API Endpoints — Complete Reference

> These endpoints power NSE's own website. They are publicly accessible (no authentication
> required beyond a valid session cookie) and are widely used by the Indian OSS community:
> nsepython (GitHub, 1,200+ stars), nsetools (3,000+ stars), nsepy (2,800+ stars). These
> libraries are used commercially by thousands of developers.
>
> **PRB-002 (ToS compliance review) is open.** Until PRB-002 is resolved, use these endpoints
> only for internal signal generation — do not redistribute raw endpoint responses to subscribers.
> Deliver derived signals only (OI concentration, PCR value, VIX level — not raw JSON blobs).

---

### Session Setup (Required Before Any API Call)

NSE's API endpoints require a valid session cookie obtained from the main website. Without it,
API calls return a 403 or redirect. This is a standard web session, not an OAuth token.

**Step-by-step session initialization:**

```python
import requests
import time

NSE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Referer": "https://www.nseindia.com/",
}

def init_nse_session() -> requests.Session:
    """
    Initialize NSE session by loading the homepage first.
    This sets the required cookies (nsit, nseappid, bm_sv, etc.).
    Session is valid for ~30 minutes. Call this on startup and every 25 minutes.
    """
    session = requests.Session()
    session.headers.update(NSE_HEADERS)
    # Step 1: Load homepage to acquire session cookies
    session.get("https://www.nseindia.com", timeout=10)
    time.sleep(2)  # Polite delay
    # Step 2: Load option chain page to acquire additional cookies
    session.get("https://www.nseindia.com/option-chain", timeout=10)
    time.sleep(1)
    return session

def fetch_nse_endpoint(session: requests.Session, url: str) -> dict:
    """
    Fetch an NSE API endpoint with proper headers.
    Raises on non-200 response. Caller handles session refresh.
    """
    response = session.get(url, timeout=10)
    response.raise_for_status()
    return response.json()
```

**Session lifetime:** Approximately 25-30 minutes. After that, NSE invalidates the cookie
and returns 401/403. Refresh by calling `init_nse_session()` again. Implement a background
thread that refreshes the session every 25 minutes during market hours.

**Cloud IP blocking:** NSE's CDN (Akamai) actively blocks AWS, GCP, and Azure IP ranges.
Run the NSE scraper on a self-hosted server at a residential or datacenter ISP — the Gitea
CI runner at home works well. A VPS on Hetzner (Frankfurt) or DigitalOcean (Bangalore) is
less likely to be blocked than AWS Mumbai.

---

### Endpoints Table

All URLs use the base `https://www.nseindia.com/api/` prefix. Session cookie required for all.

| Endpoint | Full URL | Update Frequency | Data Provided | OptionPulse Signal |
|---|---|---|---|---|
| **Option chain — Index (NIFTY)** | `/api/option-chain-indices?symbol=NIFTY` | Every ~3 min during market hours | All strikes, all expiries: CE/PE OI, OI change, volume, LTP, IV, bid/ask | OI_SPIKE, OI_DRAIN, PCR_EXTREME, MAX_PAIN_DIVERGENCE, IV_PERCENTILE_EXTREME, PUT_WRITING, CALL_WRITING, SWEEP |
| **Option chain — Index (BANKNIFTY)** | `/api/option-chain-indices?symbol=BANKNIFTY` | Every ~3 min | Same as above for Bank Nifty strikes | All index F&O signals for Bank Nifty |
| **Option chain — Index (FINNIFTY)** | `/api/option-chain-indices?symbol=FINNIFTY` | Every ~3 min | Same for Nifty Fin Service (Fin Nifty) | All index F&O signals for Fin Nifty |
| **Option chain — Index (MIDCPNIFTY)** | `/api/option-chain-indices?symbol=MIDCPNIFTY` | Every ~3 min | Same for Nifty Midcap Select | All index F&O signals for Midcap Nifty |
| **Option chain — Equity** | `/api/option-chain-equities?symbol=RELIANCE` | Every ~3 min | Single stock option chain (replace RELIANCE with any F&O stock symbol) | OI_SPIKE, PUT_WRITING, CALL_WRITING, SWEEP for individual stocks |
| **FII/DII trade data** | `/api/fiidiiTradeReact` | Multiple times per day during market hours | Net buy/sell by FIIs, DIIs, and proprietary traders in equity cash and F&O | FII_CAPITULATION, FII_ACCUMULATION, SECTOR_ROTATION |
| **PCR all combined** | `/api/liveanalysis-pcr-allcombined` | Every ~5 min | Live PCR for NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY, and individual stocks | PCR_EXTREME, PCR_TREND |
| **All indices** | `/api/allIndices` | Every ~1 min | Live index values for all NSE indices including India VIX | INDIA_VIX_SPIKE, INDIA_VIX_THRESHOLD |
| **Market status** | `/api/marketStatus` | Real-time | Market open/close/pre-open/post-close/holiday status | Used by scheduler to start/stop polling |
| **Live OI spurts** | `/api/live-analysis-oi-spurts-underlyings` | Every ~5 min | NSE's own detection of unusual OI addition across all F&O | OI_SPIKE, OI_VELOCITY — cross-validate with our own calculation |
| **Live volume spurts** | `/api/live-analysis-variations` | Every ~5 min | NSE's own detection of unusual volume spikes | SWEEP, DELIVERY_SPIKE — cross-validate with broker feed |
| **Equity indices (Nifty 50 constituents)** | `/api/equity-stockIndices?index=NIFTY%2050` | Every ~1 min | Live quotes for all 50 Nifty constituents with OI, change, volume | Breadth calculation; SECTOR_ROTATION context |
| **Nifty Next 50** | `/api/equity-stockIndices?index=NIFTY%20NEXT%2050` | Every ~1 min | Live quotes for Nifty Next 50 constituents | Breadth and sector rotation context |
| **Sector indices** | `/api/equity-stockIndices?index=NIFTY%20BANK` | Every ~1 min | Replace index name with any sector index (NIFTY IT, NIFTY PHARMA, etc.) | SECTOR_ROTATION signal context |
| **Bulk deals (today)** | `/api/block-deal` | Post-market / intraday | Today's bulk and block deal table | BLOCK_DEAL, BULK_DEAL signals |
| **Gainers/Losers** | `/api/live-analysis-variations` | Every ~5 min | Top gainers, losers, volume leaders across market | Context enrichment for unusual F&O activity |

**Symbol format note:** For equity option chains, use the NSE trading symbol exactly as listed
(e.g., `RELIANCE`, `TCS`, `HDFCBANK`, `INFY`). Indices use their full name: `NIFTY`, `BANKNIFTY`,
`FINNIFTY`, `MIDCPNIFTY`. Do not use `.NS` suffix (that is Yahoo Finance convention).

---

### Rate Limiting and IP Safety

**Safe polling cadence:**

| Endpoint Category | Recommended Interval | Rationale |
|---|---|---|
| Option chain (index) | 3 minutes | NSE updates every ~3 min; more frequent polls are wasted |
| Option chain (equity) | 5 minutes | Lower priority; 50 stocks × 5 min = 10 calls/min total |
| FII/DII data | 15 minutes | Published intraday but changes slowly |
| PCR combined | 5 minutes | Matches NSE's own update cadence |
| All indices (VIX) | 1 minute | VIX spike detection requires 1-min resolution |
| Market status | 5 minutes | Stable; only changes at open/close events |
| OI spurts | 5 minutes | NSE's own update cadence |
| Volume spurts | 5 minutes | NSE's own update cadence |

**IP safety rules:**
1. Never run NSE scrapers from AWS, GCP, or Azure IP ranges — Akamai CDN blocks them
2. Self-hosted residential or non-cloud ISP IPs are safe
3. Hetzner and OVH datacenter IPs are generally not blocked (as of 2026)
4. If NSE returns 403, rotate User-Agent and reinitialize the session before retrying
5. Never exceed 1 request per 60 seconds per endpoint from a single IP in production
6. Implement exponential backoff: first retry at 30s, second at 60s, third at 120s, then
   fall back to broker API (Kite/Upstox option chain) for the remainder of the session

**Session rotation schedule:**
```python
# Rotate session every 25 minutes (before the ~30-min expiry)
# During market hours: 09:00 - 15:30 IST
# Pre-market: 09:00 refresh before pre-open data
# Post-market: one final fetch at 15:35 for closing OI snapshot
```

**Fallback chain:**
```
NSE Hidden API → (on 403/timeout) → broker REST option chain (Kite/Upstox)
                                  → (on broker failure) → nsepython library
                                                        → (on library failure) → use last cached snapshot + alert
```

---

### Legal Risk Assessment

**Current status:** PRB-002 (NSE ToS compliance review) is open. The following is a
working assessment pending final legal review.

**OSS precedent:**
- `nsepython` (GitHub, ~1,200 stars): wraps these exact endpoints; used by individual
  developers and small firms commercially. Active development as of 2026.
- `nsetools` (GitHub, ~3,000 stars): uses NSE internal APIs for market data. Widely deployed.
- `nsepy` (GitHub, ~2,800 stars): wraps historical NSE data APIs. Widely used for academic
  research and retail algo trading.
- None of these projects have faced NSE legal action as of 2026.

**Mitigations in place:**
1. Polite rate limiting (1 req/3 min per endpoint) — we do not hammer NSE
2. No redistribution of raw API responses — we deliver derived signals only
3. Session-based access only (same as a browser user) — no credential bypass
4. Internal use for signal generation — not a data resale business

**Risk factors:**
- NSE has been known to send cease-and-desist to high-traffic scrapers (commercial data
  vendors, not OSS projects or small signal products)
- At scale (>1,000 subscribers pulling data simultaneously), NSE may object
- Mitigation at scale: switch to authorized data vendor (TrueData, Global Datafeeds) once
  revenue justifies it (~₹50,000-₹1L/year)

**Recommended posture:** Use NSE hidden APIs for Founder Tier and development. Before
public Paid Tier launch, either (a) obtain PRB-002 resolution confirming low legal risk,
or (b) budget for an authorized data vendor as fallback. Do not launch Paid Tier relying
solely on NSE scraping for production data delivery.

---

*Last updated: 2026-06-05 | Maintained by: OptionPulse core team*
*Cross-references: ADR-0008, ADR-0009, ADR-0010, ADR-0011, ADR-0012 | FLOW.md Phase: P0*
*Sections 16-17 added: Jugaad Stack + NSE Hidden API reference (ITER-002, canonical facts upgrade)*
