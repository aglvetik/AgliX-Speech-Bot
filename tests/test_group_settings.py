from __future__ import annotations

import pytest

from app.services.settings_service import SettingsService
from app.storage.db import Database
from app.storage.repositories import ChatSettingsRepository


@pytest.mark.asyncio
async def test_private_chats_are_always_enabled(tmp_path) -> None:
    db = Database(tmp_path / "bot.db")
    await db.connect()
    await db.init()
    service = SettingsService(ChatSettingsRepository(db))

    try:
        assert await service.is_enabled(123, "private") is True
        assert await service.get_language(123, "private") == "ru"
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_group_settings_are_disabled_by_default_and_persisted(tmp_path) -> None:
    db = Database(tmp_path / "bot.db")
    await db.connect()
    await db.init()
    service = SettingsService(ChatSettingsRepository(db))

    try:
        assert await service.is_enabled(-100, "supergroup") is False

        await service.set_enabled(-100, "supergroup", True)
        assert await service.is_enabled(-100, "supergroup") is True

        await service.set_enabled(-100, "supergroup", False)
        assert await service.is_enabled(-100, "supergroup") is False
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_language_is_persisted_per_chat(tmp_path) -> None:
    db = Database(tmp_path / "bot.db")
    await db.connect()
    await db.init()
    service = SettingsService(ChatSettingsRepository(db))

    try:
        assert await service.get_language(-200, "group") == "ru"
        await service.set_language(-200, "group", "en")
        assert await service.get_language(-200, "group") == "en"

        await service.set_enabled(-200, "group", True)
        assert await service.get_language(-200, "group") == "en"
    finally:
        await db.close()
