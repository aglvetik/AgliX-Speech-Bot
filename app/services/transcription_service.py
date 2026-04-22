from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path
from typing import Any, Protocol

from aiogram.types import Message, ReplyParameters

from app.bot.localization import t
from app.config import Settings
from app.services.cleanup_service import CleanupService
from app.services.queue_service import QueueFullError, QueueService, UserLimitError
from app.services.settings_service import SettingsService
from app.services.telegram_files import TelegramFileService
from app.stt.schemas import IncomingAudio, TranscriptionTask
from app.utils.ids import new_task_id, safe_suffix
from app.utils.text import clean_transcript


logger = logging.getLogger(__name__)

class NoSpeechDetected(RuntimeError):
    pass


class LocalTranscriber(Protocol):
    def transcribe(self, audio_path: Path, audio_duration_seconds: int | None = None) -> str:
        ...


class TranscriptionService:
    def __init__(self, transcriber: LocalTranscriber, timeout_seconds: int) -> None:
        self._transcriber = transcriber
        self._timeout_seconds = timeout_seconds

    async def transcribe(self, audio_path: Path, audio_duration_seconds: int | None = None) -> str:
        start = time.perf_counter()
        async with asyncio.timeout(self._timeout_seconds):
            text = await asyncio.to_thread(
                self._transcriber.transcribe,
                audio_path,
                audio_duration_seconds,
            )
        cleaned = clean_transcript(text)
        if not cleaned:
            raise NoSpeechDetected()
        logger.info("transcription_finished", extra={"duration_ms": int((time.perf_counter() - start) * 1000)})
        return cleaned


class AudioIntakeService:
    def __init__(
        self,
        settings: Settings,
        settings_service: SettingsService,
        telegram_files: TelegramFileService,
        queue_service: QueueService,
        cleanup_service: CleanupService,
    ) -> None:
        self._settings = settings
        self._settings_service = settings_service
        self._telegram_files = telegram_files
        self._queue_service = queue_service
        self._cleanup_service = cleanup_service

    async def handle_message(self, message: Message) -> None:
        incoming = self._extract_audio(message)
        if incoming is None:
            if _chat_type_value(message.chat.type) == "private":
                locale = await self._settings_service.get_language(message.chat.id, "private")
                await self._reply(message, t(locale, "unsupported"))
            return

        chat_type = _chat_type_value(message.chat.type)
        if not await self._settings_service.is_enabled(message.chat.id, chat_type):
            return
        locale = await self._settings_service.get_language(message.chat.id, chat_type)

        if incoming.duration_seconds and incoming.duration_seconds > self._settings.max_audio_duration_seconds:
            await self._reply(message, t(locale, "too_long"))
            return
        if incoming.file_size and incoming.file_size > self._settings.max_file_size_bytes:
            await self._reply(message, t(locale, "too_large"))
            return

        user = message.from_user
        user_id = _user_key(message)
        file_path: Path | None = None
        try:
            file_path = await self._telegram_files.download(
                bot=message.bot,
                file_id=incoming.file_id,
                fallback_suffix=incoming.suffix,
                timeout_seconds=self._settings.download_timeout_seconds,
            )
            if file_path.stat().st_size > self._settings.max_file_size_bytes:
                await self._cleanup_service.delete_file(file_path)
                await self._reply(message, t(locale, "too_large"))
                return

            task = TranscriptionTask(
                task_id=new_task_id(),
                user_id=user_id,
                chat_id=message.chat.id,
                message_id=message.message_id,
                chat_type=chat_type,
                from_username=getattr(user, "username", None),
                from_full_name=_full_name(user),
                locale=locale,
                file_path=file_path,
                audio_duration_seconds=incoming.duration_seconds,
                audio_kind=incoming.kind,
                response_input_label=incoming.response_label,
            )
            await self._queue_service.enqueue(task)
            logger.info(
                "task_enqueued",
                extra={
                    "task_id": task.task_id,
                    "chat_id": task.chat_id,
                    "user_id": task.user_id,
                    "queue_size": self._queue_service.qsize,
                    "queue_maxsize": self._queue_service.maxsize,
                },
            )
        except (QueueFullError, UserLimitError):
            await self._cleanup_service.delete_file(file_path)
            await self._reply(message, t(locale, "overloaded"))
        except TimeoutError:
            logger.warning(
                "download_timeout",
                extra={
                    "chat_id": message.chat.id,
                    "user_id": user_id,
                    "timeout_seconds": self._settings.download_timeout_seconds,
                },
            )
            await self._cleanup_service.delete_file(file_path)
            await self._reply(message, t(locale, "processing_failed"))
        except Exception:
            logger.exception("audio_message_failed", extra={"chat_id": message.chat.id, "user_id": user_id})
            await self._cleanup_service.delete_file(file_path)
            await self._reply(message, t(locale, "processing_failed"))

    @staticmethod
    def _extract_audio(message: Message) -> IncomingAudio | None:
        if message.voice:
            return IncomingAudio(
                file_id=message.voice.file_id,
                duration_seconds=message.voice.duration,
                file_size=message.voice.file_size,
                suffix=".ogg",
                kind="voice",
                response_label="voice",
            )
        if message.audio:
            suffix = safe_suffix(Path(message.audio.file_name or "").suffix, default=".mp3")
            return IncomingAudio(
                file_id=message.audio.file_id,
                duration_seconds=message.audio.duration,
                file_size=message.audio.file_size,
                suffix=suffix,
                kind="audio",
                response_label="audio",
            )
        return None

    async def _reply(self, message: Message, text: str) -> None:
        kwargs = {
            "chat_id": message.chat.id,
            "text": text,
            "reply_parameters": ReplyParameters(message_id=message.message_id),
        }
        try:
            async with asyncio.timeout(self._settings.send_message_timeout_seconds):
                await message.bot.send_message(**kwargs)
        except Exception:
            logger.warning("send_failed", extra={"chat_id": message.chat.id})
            raise


def _chat_type_value(chat_type: Any) -> str:
    return str(getattr(chat_type, "value", chat_type))


def _full_name(user: Any | None) -> str:
    if user is None:
        return "Unknown user"
    parts = [getattr(user, "first_name", "") or "", getattr(user, "last_name", "") or ""]
    return " ".join(part for part in parts if part).strip() or "Unknown user"


def _user_key(message: Message) -> int:
    if message.from_user is not None:
        return int(message.from_user.id)
    if message.sender_chat is not None:
        return -abs(int(message.sender_chat.id))
    return 0
