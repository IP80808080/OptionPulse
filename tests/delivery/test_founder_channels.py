"""
Tests for individual founder delivery channels:
  WhatsAppSender — Twilio/Gupshup send
  PushoverSender — priority escalation, priority=2 for URGENT+VIX>22
  FounderTelegramBot — inline keyboard, mute callback, check_muted
"""
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

from services.delivery.founder.pushover import PushoverSender
from services.delivery.founder.telegram_bot import FounderTelegramBot
from services.delivery.founder.whatsapp import WhatsAppSender


# ---------------------------------------------------------------------------
# WhatsAppSender
# ---------------------------------------------------------------------------

class TestWhatsAppSenderTwilio:
    def _sender(self):
        s = WhatsAppSender(
            provider="twilio",
            from_number="+14155238886",
            to_number="+919876543210",
        )
        return s

    def test_send_calls_twilio_with_whatsapp_prefix(self):
        mock_client = MagicMock()
        mock_msg = MagicMock()
        mock_client.messages.create.return_value = mock_msg

        sender = self._sender()
        with patch.object(sender, "_twilio_client", return_value=mock_client):
            result = sender.send("OI_VELOCITY BANKNIFTY 44000PE: +38L OI. VIX=18.5")

        assert result is True
        call_kwargs = mock_client.messages.create.call_args[1]
        assert call_kwargs["from_"] == "whatsapp:+14155238886"
        assert call_kwargs["to"] == "whatsapp:+919876543210"

    def test_send_truncates_message_over_160_chars(self):
        mock_client = MagicMock()
        mock_client.messages.create.return_value = MagicMock()

        sender = self._sender()
        long_msg = "X" * 200
        with patch.object(sender, "_twilio_client", return_value=mock_client):
            sender.send(long_msg)

        sent_body = mock_client.messages.create.call_args[1]["body"]
        assert len(sent_body) <= 160
        assert sent_body.endswith("...")

    def test_send_returns_false_on_exception(self):
        sender = self._sender()
        with patch.object(sender, "_twilio_client", side_effect=Exception("auth error")):
            result = sender.send("test message")
        assert result is False


class TestWhatsAppSenderGupshup:
    def _sender(self):
        return WhatsAppSender(
            provider="gupshup",
            from_number="+914155238886",
            to_number="+919876543210",
        )

    def test_send_calls_gupshup_endpoint(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200

        sender = self._sender()
        with patch.object(sender, "_gupshup_key", return_value="fake-api-key"), \
             patch("requests.post", return_value=mock_resp) as mock_post:
            result = sender.send("GEX_FLIP NIFTY: GEX turned negative.")

        assert result is True
        url = mock_post.call_args[0][0]
        assert "gupshup.io" in url

    def test_send_returns_false_on_non_200(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 400
        mock_resp.text = "Bad Request"

        sender = self._sender()
        with patch.object(sender, "_gupshup_key", return_value="key"), \
             patch("requests.post", return_value=mock_resp):
            result = sender.send("test")

        assert result is False


# ---------------------------------------------------------------------------
# PushoverSender
# ---------------------------------------------------------------------------

class TestPushoverSender:
    def _sender(self):
        s = PushoverSender()
        return s

    def _mock_secrets(self, sender):
        return (
            patch.object(sender, "_app_token_path", "/dev/null"),
            patch("services.delivery.founder.pushover._read_secret",
                  side_effect=lambda p: "fake-token" if "app" in p else "fake-user-key"),
        )

    def _call(self, sender, priority, vix=0.0, signal_type="", status=200):
        mock_resp = MagicMock()
        mock_resp.status_code = status
        with patch("services.delivery.founder.pushover._read_secret",
                   side_effect=lambda _p: "tok"), \
             patch("requests.post", return_value=mock_resp) as mock_post:
            result = sender.send("title", "msg", priority, vix=vix, signal_type=signal_type)
        return result, mock_post

    def test_urgent_priority_is_1_by_default(self):
        sender = self._sender()
        _, mock_post = self._call(sender, "URGENT")
        payload = mock_post.call_args[1]["data"]
        assert payload["priority"] == 1

    def test_urgent_escalates_to_2_when_vix_over_22(self):
        sender = self._sender()
        _, mock_post = self._call(sender, "URGENT", vix=23.5)
        payload = mock_post.call_args[1]["data"]
        assert payload["priority"] == 2

    def test_urgent_escalates_to_2_for_gex_flip(self):
        sender = self._sender()
        _, mock_post = self._call(sender, "URGENT", signal_type="GEX_FLIP")
        payload = mock_post.call_args[1]["data"]
        assert payload["priority"] == 2

    def test_priority_2_includes_retry_and_expire(self):
        sender = self._sender()
        _, mock_post = self._call(sender, "URGENT", vix=25.0)
        payload = mock_post.call_args[1]["data"]
        assert "retry" in payload
        assert "expire" in payload

    def test_high_priority_is_0(self):
        sender = self._sender()
        _, mock_post = self._call(sender, "HIGH")
        payload = mock_post.call_args[1]["data"]
        assert payload["priority"] == 0

    def test_normal_priority_is_minus_1(self):
        sender = self._sender()
        _, mock_post = self._call(sender, "NORMAL")
        payload = mock_post.call_args[1]["data"]
        assert payload["priority"] == -1

    def test_returns_true_on_200(self):
        sender = self._sender()
        result, _ = self._call(sender, "HIGH")
        assert result is True

    def test_returns_false_on_non_200(self):
        sender = self._sender()
        result, _ = self._call(sender, "HIGH", status=500)
        assert result is False

    def test_urgent_uses_siren_sound(self):
        sender = self._sender()
        _, mock_post = self._call(sender, "URGENT")
        payload = mock_post.call_args[1]["data"]
        assert payload["sound"] == "siren"

    def test_high_uses_bugle_sound(self):
        sender = self._sender()
        _, mock_post = self._call(sender, "HIGH")
        payload = mock_post.call_args[1]["data"]
        assert payload["sound"] == "bugle"


# ---------------------------------------------------------------------------
# FounderTelegramBot
# ---------------------------------------------------------------------------

class TestFounderTelegramBotCheckMuted:
    def test_check_muted_returns_true_when_valkey_key_exists(self):
        valkey = MagicMock()
        valkey.exists.return_value = 1
        bot = FounderTelegramBot(valkey=valkey)
        assert bot.check_muted("OI_SPIKE") is True
        valkey.exists.assert_called_once_with("mute:OI_SPIKE")

    def test_check_muted_returns_false_when_key_absent(self):
        valkey = MagicMock()
        valkey.exists.return_value = 0
        bot = FounderTelegramBot(valkey=valkey)
        assert bot.check_muted("OI_SPIKE") is False

    def test_check_muted_returns_false_without_valkey(self):
        bot = FounderTelegramBot()
        assert bot.check_muted("OI_SPIKE") is False


class TestFounderTelegramBotCallback:
    def _make_update(self, data: str):
        update = MagicMock()
        update.callback_query.data = data
        update.callback_query.answer = AsyncMock()
        update.callback_query.message.reply_text = AsyncMock()
        return update

    def test_mute_callback_sets_valkey_key_with_ttl(self):
        valkey = MagicMock()
        bot = FounderTelegramBot(valkey=valkey)
        update = self._make_update("mute:OI_SPIKE:3600")

        asyncio.run(bot.handle_callback(update, None))

        valkey.set.assert_called_once_with("mute:OI_SPIKE", "1", ex=3600)

    def test_noted_callback_calls_mark_read(self):
        bot = FounderTelegramBot()
        bot._mark_read = MagicMock()
        update = self._make_update("noted:some-uuid-1234")

        asyncio.run(bot.handle_callback(update, None))

        bot._mark_read.assert_called_once_with("some-uuid-1234")

    def test_callback_always_answers_query(self):
        valkey = MagicMock()
        bot = FounderTelegramBot(valkey=valkey)
        update = self._make_update("mute:GEX_FLIP:3600")

        asyncio.run(bot.handle_callback(update, None))

        update.callback_query.answer.assert_called_once()


class TestFounderTelegramBotSendSignal:
    def test_send_signal_calls_bot_send_message(self):
        import sys
        import types

        # Stub the `telegram` package so the import inside send_signal doesn't fail
        tg_mod = types.ModuleType("telegram")
        tg_mod.InlineKeyboardButton = MagicMock(side_effect=lambda text, callback_data: MagicMock())
        tg_mod.InlineKeyboardMarkup = MagicMock(return_value=MagicMock())
        tg_mod.Bot = MagicMock
        sys.modules.setdefault("telegram", tg_mod)

        mock_bot = MagicMock()
        mock_bot.send_message = AsyncMock()

        bot = FounderTelegramBot()
        bot._bot = mock_bot
        bot._chat_id = MagicMock(return_value="123456789")

        router = MagicMock()
        router.format_rich.return_value = "📊 *OI_SPIKE* — NIFTY"

        event = {
            "event_id": "evt-001",
            "signal_type": "OI_SPIKE",
            "symbol": "NIFTY",
        }
        asyncio.run(bot.send_signal(event, router))

        mock_bot.send_message.assert_called_once()
        call_kwargs = mock_bot.send_message.call_args[1]
        assert call_kwargs["chat_id"] == "123456789"
        assert call_kwargs["parse_mode"] == "Markdown"
        assert "reply_markup" in call_kwargs
