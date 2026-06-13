"""Tests for ListmonkClient — REST calls, auth body, graceful failure."""

from unittest.mock import MagicMock

from services.delivery.email.listmonk_client import ListmonkClient


def _resp(status=200, json_body=None):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = json_body or {}
    return r


def _client(session):
    return ListmonkClient(base_url="http://listmonk:9000", session=session)


def test_send_transactional_posts_to_api_tx():
    session = MagicMock()
    session.post.return_value = _resp(200)
    client = _client(session)

    ok = client.send_transactional("user@example.com", 11, {"x": 1})

    assert ok is True
    url = session.post.call_args[0][0]
    body = session.post.call_args.kwargs["json"]
    assert url == "http://listmonk:9000/api/tx"
    assert body["subscriber_email"] == "user@example.com"
    assert body["template_id"] == 11
    assert body["data"] == {"x": 1}


def test_send_transactional_returns_false_on_error_status():
    session = MagicMock()
    session.post.return_value = _resp(500)
    assert _client(session).send_transactional("a@b.com", 1, {}) is False


def test_send_transactional_never_raises():
    session = MagicMock()
    session.post.side_effect = RuntimeError("network down")
    assert _client(session).send_transactional("a@b.com", 1, {}) is False


def test_create_campaign_returns_id():
    session = MagicMock()
    session.post.return_value = _resp(200, {"data": {"id": 42}})
    client = _client(session)

    cid = client.create_campaign("Digest", "Subj", [1], 10, "<html></html>")

    assert cid == 42
    assert session.post.call_args[0][0] == "http://listmonk:9000/api/campaigns"
    assert session.post.call_args.kwargs["json"]["type"] == "regular"


def test_send_campaign_sets_running_status():
    session = MagicMock()
    session.put.return_value = _resp(200)
    client = _client(session)

    assert client.send_campaign(42) is True
    assert session.put.call_args[0][0] == "http://listmonk:9000/api/campaigns/42/status"
    assert session.put.call_args.kwargs["json"] == {"status": "running"}


def test_add_subscriber_returns_id():
    session = MagicMock()
    session.post.return_value = _resp(201, {"data": {"id": 7}})
    client = _client(session)

    sid = client.add_subscriber("u@x.com", "U", [3])

    assert sid == 7
    body = session.post.call_args.kwargs["json"]
    assert body["status"] == "enabled"
    assert body["lists"] == [3]
