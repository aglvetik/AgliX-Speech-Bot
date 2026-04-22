from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path
from typing import Any


logger = logging.getLogger(__name__)


class CleanupService:
    async def delete_file(self, path: Path | None) -> None:
        if path is None:
            return
        await asyncio.to_thread(self._delete_file_sync, path)

    async def cleanup_old_files(self, temp_dir: Path, max_age_seconds: int = 86_400) -> None:
        await asyncio.to_thread(self._cleanup_old_files_sync, temp_dir, max_age_seconds)

    def schedule_message_delete(
        self,
        bot: Any,
        chat_id: int,
        message_id: int,
        delay_seconds: int = 60,
    ) -> asyncio.Task[None]:
        return asyncio.create_task(
            self._delete_message_later(bot, chat_id, message_id, delay_seconds),
            name=f"delete-message-{chat_id}-{message_id}",
        )

    async def _delete_message_later(self, bot: Any, chat_id: int, message_id: int, delay_seconds: int) -> None:
        try:
            await asyncio.sleep(delay_seconds)
            await bot.delete_message(chat_id=chat_id, message_id=message_id)
        except Exception:
            logger.debug("message_delete_failed", extra={"chat_id": chat_id})

    @staticmethod
    def _delete_file_sync(path: Path) -> None:
        try:
            path.unlink(missing_ok=True)
        except Exception:
            logger.warning("file_cleanup_failed")

    @staticmethod
    def _cleanup_old_files_sync(temp_dir: Path, max_age_seconds: int) -> None:
        temp_dir.mkdir(parents=True, exist_ok=True)
        now = time.time()
        for path in temp_dir.iterdir():
            try:
                if path.is_file() and now - path.stat().st_mtime > max_age_seconds:
                    path.unlink()
            except Exception:
                logger.warning("stale_file_cleanup_failed")
