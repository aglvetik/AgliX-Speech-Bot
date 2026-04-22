from __future__ import annotations

import asyncio
import logging
import os
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer

from app.bot.commands import register_bot_commands
from app.bot.handlers import router
from app.bot.middlewares import UpdateLoggingMiddleware
from app.config import ConfigError, Settings
from app.logging_setup import setup_logging
from app.services.cleanup_service import CleanupService
from app.services.queue_service import QueueService
from app.services.settings_service import SettingsService
from app.services.telegram_files import TelegramFileService
from app.services.transcription_service import AudioIntakeService, TranscriptionService
from app.storage.db import Database
from app.storage.repositories import ChatSettingsRepository
from app.stt.model import FasterWhisperModel
from app.stt.worker import STTWorker


logger = logging.getLogger(__name__)


def _install_uvloop() -> None:
    if not sys.platform.startswith("linux"):
        return
    try:
        import uvloop
    except ImportError:
        return
    uvloop.install()


async def run() -> None:
    try:
        settings = Settings.from_env()
    except ConfigError as exc:
        setup_logging(os.getenv("LOG_LEVEL", "INFO"))
        logging.getLogger(__name__).error("configuration_error", extra={"error": str(exc)})
        raise SystemExit(1) from exc

    setup_logging(settings.log_level)
    settings.temp_dir.mkdir(parents=True, exist_ok=True)
    settings.sqlite_path.parent.mkdir(parents=True, exist_ok=True)

    logger.info("startup_begin")

    db = Database(settings.sqlite_path)
    await db.connect()
    await db.init()

    bot = create_bot(settings)
    dispatcher = Dispatcher()
    router.message.middleware(UpdateLoggingMiddleware())
    dispatcher.include_router(router)

    repository = ChatSettingsRepository(db)
    settings_service = SettingsService(repository)
    telegram_files = TelegramFileService(settings.temp_dir)
    cleanup_service = CleanupService()
    queue_service = QueueService(maxsize=settings.queue_maxsize)

    transcriber = FasterWhisperModel.from_settings(settings)
    transcription_service = TranscriptionService(
        transcriber=transcriber,
        timeout_seconds=settings.transcription_timeout_seconds,
    )
    worker = STTWorker(
        queue_service=queue_service,
        transcription_service=transcription_service,
        bot=bot,
        cleanup_service=cleanup_service,
        concurrency=settings.max_concurrent_transcriptions,
        send_timeout_seconds=settings.send_message_timeout_seconds,
    )
    audio_intake_service = AudioIntakeService(
        settings=settings,
        settings_service=settings_service,
        telegram_files=telegram_files,
        queue_service=queue_service,
        cleanup_service=cleanup_service,
    )

    try:
        await cleanup_service.cleanup_old_files(settings.temp_dir)
        await asyncio.to_thread(transcriber.load)
        await register_bot_commands(bot)
        await worker.start()
        logger.info(
            "startup_complete",
            extra={
                "queue_maxsize": settings.queue_maxsize,
                "model": settings.stt_model,
                "device": settings.stt_device,
                "compute_type": settings.stt_compute_type,
            },
        )
        await dispatcher.start_polling(
            bot,
            allowed_updates=dispatcher.resolve_used_update_types(),
            settings=settings,
            settings_service=settings_service,
            telegram_files=telegram_files,
            queue_service=queue_service,
            cleanup_service=cleanup_service,
            audio_intake_service=audio_intake_service,
        )
    finally:
        logger.info("shutdown_begin")
        await worker.stop()
        await bot.session.close()
        await db.close()
        logger.info("shutdown_complete")


def main() -> None:
    _install_uvloop()
    asyncio.run(run())


def create_bot(settings: Settings) -> Bot:
    session = None
    if settings.telegram_local_api_url:
        api_server = TelegramAPIServer.from_base(settings.telegram_local_api_url)
        session = AiohttpSession(api=api_server)
    return Bot(token=settings.bot_token, session=session, default=DefaultBotProperties(parse_mode=None))


if __name__ == "__main__":
    main()
