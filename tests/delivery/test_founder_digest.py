"""Tests for FounderDigestEmailer — required sections, advice-filter, campaign send."""

from unittest.mock import MagicMock

from services.delivery.email.founder_digest import FounderDigestEmailer


def _emailer(listmonk=None, ch=None, valkey=None):
    if listmonk is None:
        listmonk = MagicMock()
        listmonk.create_campaign.return_value = 5
        listmonk.send_campaign.return_value = True
    return FounderDigestEmailer(listmonk, ch, valkey)


def test_render_includes_required_sections():
    em = _emailer()
    body = em.render_founder_digest(
        signals=[{"ts": "10:00", "signal_type": "OI_SPIKE", "symbol": "NIFTY", "confidence": 80}],
        fii_dii="FII net Rs +1,200 Cr; DII net Rs -300 Cr",
        vix="India VIX closed at 14.20",
        movers="Top movers listed in the terminal.",
        expiry_setup="No expiry tomorrow.",
    )
    # acceptance #7: FII/DII, VIX, tomorrow's setup sections present and populated
    assert 'id="fii-dii"' in body and "FII net Rs +1,200 Cr" in body
    assert 'id="india-vix"' in body and "India VIX closed at 14.20" in body
    assert 'id="tomorrow-setup"' in body and "No expiry tomorrow." in body
    assert "OI_SPIKE" in body  # signals table row


def test_render_passes_advice_filter():
    from services.enrichment.advice_filter import FILTER

    em = _emailer()
    body = em.render_founder_digest(
        signals=[{"ts": "10:00", "signal_type": "GEX_FLIP", "symbol": "BANKNIFTY", "confidence": 90}],
        fii_dii="FII net Rs +900 Cr; DII net Rs +100 Cr",
        vix="India VIX closed at 15.00",
        movers="-",
        expiry_setup="Weekly expiry tomorrow.",
    )
    assert FILTER.is_safe(body) is True


def test_run_daily_creates_and_sends_campaign():
    em = _emailer(ch=None, valkey=None)
    ok = em.run_daily()

    assert ok is True
    em._listmonk.create_campaign.assert_called_once()
    kwargs = em._listmonk.create_campaign.call_args.kwargs
    assert kwargs["list_ids"] == [1]
    assert kwargs["template_id"] == 10
    em._listmonk.send_campaign.assert_called_once_with(5)


def test_run_daily_aborts_if_campaign_creation_fails():
    lm = MagicMock()
    lm.create_campaign.return_value = None
    em = _emailer(listmonk=lm)
    assert em.run_daily() is False
    lm.send_campaign.assert_not_called()
