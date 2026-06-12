"""
Tests for BSEScraper.

Covers: parse_insider_html filters to director/promoter/KMP *buy* rows only,
Indian-format quantity parsing, and header-row rejection. Pure parse — no I/O,
no BeautifulSoup (stdlib html.parser).
"""

from __future__ import annotations

from services.ingestion.bse_scraper import BSEScraper

# Header + 4 data rows: promoter-buy, director-buy, employee-buy, promoter-sell.
_FIXTURE_HTML = """
<html><body>
<table id="insiderTrading">
  <tr>
    <th>Company</th><th>Name</th><th>Category</th><th>Security</th>
    <th>Qty</th><th>Type</th><th>Price</th><th>Date</th>
  </tr>
  <tr>
    <td>RELIANCE</td><td>M Ambani</td><td>Promoter</td><td>Equity</td>
    <td>1,00,000</td><td>Buy</td><td>2,950.50</td><td>10/06/2026</td>
  </tr>
  <tr>
    <td>TCS</td><td>R Gopinathan</td><td>Director</td><td>Equity</td>
    <td>5000</td><td>Buy</td><td>3,800.00</td><td>10/06/2026</td>
  </tr>
  <tr>
    <td>INFY</td><td>Some Employee</td><td>Employee</td><td>Equity</td>
    <td>2000</td><td>Buy</td><td>1,500.00</td><td>10/06/2026</td>
  </tr>
  <tr>
    <td>HDFCBANK</td><td>X Promoter</td><td>Promoter</td><td>Equity</td>
    <td>3000</td><td>Sell</td><td>1,600.00</td><td>10/06/2026</td>
  </tr>
</table>
</body></html>
"""


def test_parse_returns_only_director_promoter_buys():
    deals = BSEScraper.parse_insider_html(_FIXTURE_HTML)
    companies = {d["company"] for d in deals}
    assert companies == {"RELIANCE", "TCS"}  # employee-buy + promoter-sell excluded


def test_parse_quantity_handles_indian_comma_format():
    deals = BSEScraper.parse_insider_html(_FIXTURE_HTML)
    reliance = next(d for d in deals if d["company"] == "RELIANCE")
    assert reliance["quantity"] == 100_000
    assert reliance["price"] == 2950.50
    assert reliance["category"] == "Promoter"


def test_parse_empty_html_returns_empty_list():
    assert BSEScraper.parse_insider_html("") == []
    assert BSEScraper.parse_insider_html("<html><body>no table</body></html>") == []


def test_parse_skips_header_row():
    deals = BSEScraper.parse_insider_html(_FIXTURE_HTML)
    # The <th> header row's "Type" column is neither BUY nor ACQUISITION.
    assert all(d["transaction_type"].upper() == "BUY" for d in deals)
