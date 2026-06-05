"""
Tests for NSEHiddenAdapter — mocked aiohttp responses.

Covers: session refresh, rate limit, option_chain parse, india_vix, pcr, market_status.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture()
def adapter():
    from services.ingestion.market_data.adapters.nse_hidden import NSEHiddenAdapter

    a = NSEHiddenAdapter()
    a._session = MagicMock()
    a._valkey = None
    return a


# ── Session refresh ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_session_refresh_logs_success(adapter, caplog):
    ctx = AsyncMock()
    ctx.__aenter__ = AsyncMock(return_value=AsyncMock(read=AsyncMock()))
    ctx.__aexit__ = AsyncMock(return_value=False)
    adapter._session.get = MagicMock(return_value=ctx)

    import logging

    with caplog.at_level(logging.INFO):
        await adapter._refresh_session()

    assert "NSE session refreshed" in caplog.text


@pytest.mark.asyncio
async def test_session_refresh_on_error_does_not_raise(adapter):
    adapter._session.get = MagicMock(side_effect=Exception("network error"))
    await adapter._refresh_session()


# ── Rate limit ────────────────────────────────────────────────────────────────


def test_rate_limit_allows_first_call_no_valkey(adapter):
    adapter._valkey = None
    assert adapter._check_rate_limit("option_chain_index") is True


def test_rate_limit_blocks_second_call_with_valkey(adapter):
    mock_valkey = MagicMock()
    mock_valkey.get = MagicMock(return_value="1")
    adapter._valkey = mock_valkey
    result = adapter._check_rate_limit("option_chain_index")
    assert result is False


def test_rate_limit_allows_when_key_absent(adapter):
    mock_valkey = MagicMock()
    mock_valkey.get = MagicMock(return_value=None)
    mock_valkey.setex = MagicMock()
    adapter._valkey = mock_valkey
    result = adapter._check_rate_limit("option_chain_index")
    assert result is True
    mock_valkey.setex.assert_called_once()


# ── Option chain parse ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_option_chain_parses_strikes(adapter):
    raw_payload = {
        "records": {
            "timestamp": "09-Jun-2026 10:00:00",
            "underlyingValue": 22500.0,
            "data": [
                {
                    "strikePrice": 22000,
                    "CE": {
                        "openInterest": 100000,
                        "totalTradedVolume": 5000,
                        "impliedVolatility": 12.5,
                        "lastPrice": 520.0,
                    },
                    "PE": {
                        "openInterest": 80000,
                        "totalTradedVolume": 4000,
                        "impliedVolatility": 11.0,
                        "lastPrice": 30.0,
                    },
                },
            ],
        }
    }

    adapter._check_rate_limit = MagicMock(return_value=True)

    ctx = AsyncMock()
    resp_mock = AsyncMock()
    resp_mock.status = 200
    resp_mock.json = AsyncMock(return_value=raw_payload)
    ctx.__aenter__ = AsyncMock(return_value=resp_mock)
    ctx.__aexit__ = AsyncMock(return_value=False)
    adapter._session.get = MagicMock(return_value=ctx)

    result = await adapter.option_chain("NIFTY")

    assert result["symbol"] == "NIFTY"
    assert result["underlying_value"] == 22500.0
    assert len(result["strikes"]) == 1
    strike = result["strikes"][0]
    assert strike["strike"] == 22000
    assert strike["CE"]["oi"] == 100000
    assert strike["PE"]["last_price"] == 30.0


@pytest.mark.asyncio
async def test_option_chain_uses_equity_endpoint_for_non_index(adapter):
    adapter._check_rate_limit = MagicMock(return_value=True)

    ctx = AsyncMock()
    resp_mock = AsyncMock()
    resp_mock.status = 200
    resp_mock.json = AsyncMock(return_value={"records": {"data": [], "timestamp": "", "underlyingValue": 0}})
    ctx.__aenter__ = AsyncMock(return_value=resp_mock)
    ctx.__aexit__ = AsyncMock(return_value=False)
    adapter._session.get = MagicMock(return_value=ctx)

    await adapter.option_chain("RELIANCE")
    call_url = adapter._session.get.call_args[0][0]
    assert "option-chain-equities" in call_url


@pytest.mark.asyncio
async def test_option_chain_uses_index_endpoint_for_banknifty(adapter):
    adapter._check_rate_limit = MagicMock(return_value=True)

    ctx = AsyncMock()
    resp_mock = AsyncMock()
    resp_mock.status = 200
    resp_mock.json = AsyncMock(return_value={"records": {"data": [], "timestamp": "", "underlyingValue": 0}})
    ctx.__aenter__ = AsyncMock(return_value=resp_mock)
    ctx.__aexit__ = AsyncMock(return_value=False)
    adapter._session.get = MagicMock(return_value=ctx)

    await adapter.option_chain("BANKNIFTY")
    call_url = adapter._session.get.call_args[0][0]
    assert "option-chain-indices" in call_url


# ── India VIX ─────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_india_vix_extracted_correctly(adapter):
    adapter._check_rate_limit = MagicMock(return_value=True)
    payload = {
        "data": [
            {"indexSymbol": "NIFTY 50", "last": "22500.0"},
            {"indexSymbol": "India VIX", "last": "14.25"},
        ]
    }
    ctx = AsyncMock()
    resp_mock = AsyncMock()
    resp_mock.status = 200
    resp_mock.json = AsyncMock(return_value=payload)
    ctx.__aenter__ = AsyncMock(return_value=resp_mock)
    ctx.__aexit__ = AsyncMock(return_value=False)
    adapter._session.get = MagicMock(return_value=ctx)

    vix = await adapter.india_vix()
    assert vix == pytest.approx(14.25)


# ── PCR ───────────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_pcr_returns_correct_value_for_symbol(adapter):
    adapter._check_rate_limit = MagicMock(return_value=True)
    payload = {
        "data": [
            {"symbol": "BANKNIFTY", "pcRatio": "1.35"},
            {"symbol": "NIFTY", "pcRatio": "0.82"},
        ]
    }
    ctx = AsyncMock()
    resp_mock = AsyncMock()
    resp_mock.status = 200
    resp_mock.json = AsyncMock(return_value=payload)
    ctx.__aenter__ = AsyncMock(return_value=resp_mock)
    ctx.__aexit__ = AsyncMock(return_value=False)
    adapter._session.get = MagicMock(return_value=ctx)

    pcr = await adapter.pcr("NIFTY")
    assert pcr == pytest.approx(0.82)


# ── 401 retry ─────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_refreshes_session_on_401(adapter):
    adapter._check_rate_limit = MagicMock(return_value=True)
    adapter._refresh_session = AsyncMock()

    call_count = 0

    async def fake_ctx_enter(self_):
        nonlocal call_count
        call_count += 1
        m = AsyncMock()
        m.status = 401 if call_count == 1 else 200
        m.json = AsyncMock(return_value={})
        return m

    ctx = MagicMock()
    ctx.__aenter__ = fake_ctx_enter
    ctx.__aexit__ = AsyncMock(return_value=False)
    adapter._session.get = MagicMock(return_value=ctx)

    await adapter._get("market_status")
    adapter._refresh_session.assert_called_once()
