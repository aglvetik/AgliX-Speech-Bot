from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.bot.handlers import handle_lang_command


class FakeBot:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send_message(self, **kwargs):
        self.sent.append(kwargs)
        return SimpleNamespace(message_id=999)


class FakeSettingsService:
    async def get_language(self, chat_id: int, chat_type: str) -> str:
        return "en"

    async def set_language(self, chat_id: int, chat_type: str, language: str) -> None:
        raise AssertionError("plain /lang should show keyboard, not update language")


@pytest.mark.asyncio
async def test_plain_lang_command_shows_inline_keyboard() -> None:
    message = SimpleNamespace(
        text="/lang",
        chat=SimpleNamespace(id=1, type="private"),
        message_id=2,
        bot=FakeBot(),
    )

    await handle_lang_command(
        message=message,
        settings_service=FakeSettingsService(),
        settings=SimpleNamespace(send_message_timeout_seconds=1),
    )

    assert message.bot.sent[0]["text"] == "Choose message language:"
    assert "reply_markup" in message.bot.sent[0]
    assert "reply_parameters" in message.bot.sent[0]
