from __future__ import annotations

from app.storage.db import Database
from app.storage.models import ChatSettings
from app.utils.time import utc_now_iso


class ChatSettingsRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    async def get(self, chat_id: int) -> ChatSettings | None:
        row = await self._db.fetchone("SELECT * FROM chat_settings WHERE chat_id = ?", (chat_id,))
        return ChatSettings.from_row(row) if row else None

    async def upsert(self, chat_id: int, chat_type: str, enabled: bool) -> None:
        now = utc_now_iso()
        await self._db.execute(
            """
            INSERT INTO chat_settings (chat_id, chat_type, enabled, language, created_at, updated_at)
            VALUES (?, ?, ?, 'ru', ?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                chat_type = excluded.chat_type,
                enabled = excluded.enabled,
                updated_at = excluded.updated_at
            """,
            (chat_id, chat_type, int(enabled), now, now),
        )
        await self._db.commit()

    async def set_language(self, chat_id: int, chat_type: str, language: str) -> None:
        now = utc_now_iso()
        enabled = 1 if chat_type == "private" else 0
        await self._db.execute(
            """
            INSERT INTO chat_settings (chat_id, chat_type, enabled, language, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                chat_type = excluded.chat_type,
                language = excluded.language,
                updated_at = excluded.updated_at
            """,
            (chat_id, chat_type, enabled, language, now, now),
        )
        await self._db.commit()
