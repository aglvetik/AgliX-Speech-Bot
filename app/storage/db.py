from __future__ import annotations

from pathlib import Path
from typing import Any

import aiosqlite


class Database:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._connection: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = await aiosqlite.connect(self._path)
        self._connection.row_factory = aiosqlite.Row
        await self.execute("PRAGMA journal_mode=WAL")
        await self.execute("PRAGMA busy_timeout=5000")
        await self.commit()

    async def init(self) -> None:
        await self.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_settings (
                chat_id INTEGER PRIMARY KEY,
                chat_type TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 0,
                language TEXT NOT NULL DEFAULT 'ru',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        await self._migrate_chat_settings()
        await self.commit()

    async def _migrate_chat_settings(self) -> None:
        cursor = await self.execute("PRAGMA table_info(chat_settings)")
        try:
            columns = {str(row["name"]) for row in await cursor.fetchall()}
        finally:
            await cursor.close()
        if "language" not in columns:
            await self.execute("ALTER TABLE chat_settings ADD COLUMN language TEXT NOT NULL DEFAULT 'ru'")

    async def execute(self, sql: str, parameters: tuple[Any, ...] = ()) -> aiosqlite.Cursor:
        return await self.connection.execute(sql, parameters)

    async def fetchone(self, sql: str, parameters: tuple[Any, ...] = ()) -> aiosqlite.Row | None:
        cursor = await self.execute(sql, parameters)
        try:
            return await cursor.fetchone()
        finally:
            await cursor.close()

    async def commit(self) -> None:
        await self.connection.commit()

    async def close(self) -> None:
        if self._connection is not None:
            await self._connection.close()
            self._connection = None

    @property
    def connection(self) -> aiosqlite.Connection:
        if self._connection is None:
            raise RuntimeError("Database is not connected")
        return self._connection
