from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.bot.handlers import handle_unsupported_message


class FakeBot:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    async def send_message(self, **kwargs):
        self.sent.append(kwargs)
        return SimpleNamespace(message_id=999)


class FakeSettingsService:
    async def get_language(self, chat_id: int, chat_type: str) -> str:
        return "en"


class FakeCleanupService:
    def __init__(self) -> None:
        self.scheduled: list[tuple[int, int, int]] = []

    def schedule_message_delete(self, bot, chat_id: int, message_id: int, delay_seconds: int = 60):
        self.scheduled.append((chat_id, message_id, delay_seconds))


def make_message(chat_type: str):
    return SimpleNamespace(
        chat=SimpleNamespace(id=123, type=chat_type),
        message_id=456,
        bot=FakeBot(),
    )


@pytest.mark.asyncio
async def test_unsupported_private_message_gets_warning_and_scheduled_deletion() -> None:
    message = make_message("private")
    cleanup = FakeCleanupService()

    await handle_unsupported_message(
        message=message,
        settings_service=FakeSettingsService(),
        settings=SimpleNamespace(send_message_timeout_seconds=1),
        cleanup_service=cleanup,
    )

    assert len(message.bot.sent) == 1
    assert message.bot.sent[0]["chat_id"] == 123
    assert message.bot.sent[0]["text"] == "This message type is not supported.\nSend a voice or audio message."
    assert "reply_parameters" in message.bot.sent[0]
    assert cleanup.scheduled == [(123, 999, 60)]


@pytest.mark.asyncio
async def test_unsupported_group_message_is_ignored() -> None:
    message = make_message("supergroup")
    cleanup = FakeCleanupService()

    await handle_unsupported_message(
        message=message,
        settings_service=FakeSettingsService(),
        settings=SimpleNamespace(send_message_timeout_seconds=1),
        cleanup_service=cleanup,
    )

    assert message.bot.sent == []
    assert cleanup.scheduled == []
