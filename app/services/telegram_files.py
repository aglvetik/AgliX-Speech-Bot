from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

from aiogram import Bot

from app.utils.ids import safe_suffix, unique_audio_filename


logger = logging.getLogger(__name__)


class TelegramFileService:
    def __init__(self, temp_dir: Path) -> None:
        self._temp_dir = temp_dir
        self._temp_dir.mkdir(parents=True, exist_ok=True)

    async def download(
        self,
        bot: Bot,
        file_id: str,
        fallback_suffix: str = ".ogg",
        timeout_seconds: int = 30,
    ) -> Path:
        start = time.perf_counter()
        target: Path | None = None
        try:
            async with asyncio.timeout(timeout_seconds):
                telegram_file = await bot.get_file(file_id)
                if not telegram_file.file_path:
                    raise RuntimeError("Telegram file path is empty")

                suffix = safe_suffix(Path(telegram_file.file_path).suffix, default=fallback_suffix)
                target = self._temp_dir / unique_audio_filename(suffix)

                with target.open("wb") as destination:
                    await bot.download_file(telegram_file.file_path, destination=destination)
        except Exception:
            if target is not None:
                target.unlink(missing_ok=True)
            raise

        logger.info(
            "file_downloaded",
            extra={
                "duration_ms": int((time.perf_counter() - start) * 1000),
                "file_size": getattr(telegram_file, "file_size", None),
            },
        )
        return target
