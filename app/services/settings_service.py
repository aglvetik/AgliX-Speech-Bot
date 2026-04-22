from __future__ import annotations

from app.bot.localization import DEFAULT_LOCALE, Locale, normalize_locale
from app.storage.repositories import ChatSettingsRepository


class SettingsService:
    def __init__(self, repository: ChatSettingsRepository) -> None:
        self._repository = repository

    async def is_enabled(self, chat_id: int, chat_type: str) -> bool:
        if chat_type == "private":
            return True
        settings = await self._repository.get(chat_id)
        return bool(settings.enabled) if settings else False

    async def set_enabled(self, chat_id: int, chat_type: str, enabled: bool) -> None:
        await self._repository.upsert(chat_id=chat_id, chat_type=chat_type, enabled=enabled)

    async def get_language(self, chat_id: int, chat_type: str) -> Locale:
        settings = await self._repository.get(chat_id)
        if settings is None:
            return DEFAULT_LOCALE
        return normalize_locale(settings.language)

    async def set_language(self, chat_id: int, chat_type: str, language: Locale) -> None:
        await self._repository.set_language(chat_id=chat_id, chat_type=chat_type, language=language)
