from __future__ import annotations

import asyncio
import logging
import time

from aiogram import Bot
from aiogram.types import ReplyParameters

from app.bot.formatters import format_transcription_response
from app.bot.localization import t
from app.services.cleanup_service import CleanupService
from app.services.queue_service import QueueService
from app.services.transcription_service import NoSpeechDetected, TranscriptionService
from app.stt.schemas import TranscriptionTask
from app.utils.text import chunk_text


logger = logging.getLogger(__name__)

class STTWorker:
    def __init__(
        self,
        queue_service: QueueService,
        transcription_service: TranscriptionService,
        bot: Bot,
        cleanup_service: CleanupService,
        concurrency: int = 1,
        send_timeout_seconds: int = 15,
    ) -> None:
        self._queue_service = queue_service
        self._transcription_service = transcription_service
        self._bot = bot
        self._cleanup_service = cleanup_service
        self._concurrency = max(1, concurrency)
        self._send_timeout_seconds = send_timeout_seconds
        self._tasks: list[asyncio.Task[None]] = []

    async def start(self) -> None:
        if self._tasks:
            return
        for worker_id in range(self._concurrency):
            task = asyncio.create_task(self._run(worker_id), name=f"stt-worker-{worker_id}")
            self._tasks.append(task)

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

    async def _run(self, worker_id: int) -> None:
        logger.info("worker_started", extra={"worker_id": worker_id})
        while True:
            task = await self._queue_service.get()
            try:
                logger.info(
                    "task_started",
                    extra={
                        "worker_id": worker_id,
                        "task_id": task.task_id,
                        "chat_id": task.chat_id,
                        "user_id": task.user_id,
                        "queue_size": self._queue_service.qsize,
                    },
                )
                start = time.perf_counter()
                transcript = await self._transcription_service.transcribe(
                    task.file_path,
                    audio_duration_seconds=task.audio_duration_seconds,
                )
                logger.info(
                    "task_transcribed",
                    extra={
                        "worker_id": worker_id,
                        "task_id": task.task_id,
                        "chat_id": task.chat_id,
                        "user_id": task.user_id,
                        "duration_ms": int((time.perf_counter() - start) * 1000),
                    },
                )
                await self._send_transcription(task, transcript)
            except NoSpeechDetected:
                await self._send_clean_error(task, t(task.locale, "no_speech"))
            except TimeoutError:
                logger.warning(
                    "task_timeout",
                    extra={"worker_id": worker_id, "task_id": task.task_id, "chat_id": task.chat_id, "user_id": task.user_id},
                )
                await self._send_clean_error(task, t(task.locale, "processing_failed"))
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception(
                    "task_failed",
                    extra={"worker_id": worker_id, "task_id": task.task_id, "chat_id": task.chat_id, "user_id": task.user_id},
                )
                await self._send_clean_error(task, t(task.locale, "processing_failed"))
            finally:
                await self._cleanup_service.delete_file(task.file_path)
                await self._queue_service.finish(task)

    async def _send_transcription(self, task: TranscriptionTask, transcript: str) -> None:
        chunks = list(chunk_text(transcript, limit=3500))
        full_transcript_is_long = len(transcript) > 450
        for index, chunk in enumerate(chunks):
            response = format_transcription_response(
                locale=task.locale,
                chat_type=task.chat_type,
                username=task.from_username,
                full_name=task.from_full_name,
                transcript=chunk,
                expandable=full_transcript_is_long or len(chunk) > 450,
            )
            await self._send_message(task, response, reply=index == 0)

    async def _send_clean_error(self, task: TranscriptionTask, text: str) -> None:
        try:
            await self._send_message(task, text, reply=True)
        except Exception:
            logger.warning("send_error_message_failed", extra={"task_id": task.task_id, "chat_id": task.chat_id})

    async def _send_message(self, task: TranscriptionTask, text: str, reply: bool) -> None:
        kwargs = {"chat_id": task.chat_id, "text": text, "parse_mode": "HTML"}
        if reply:
            kwargs["reply_parameters"] = ReplyParameters(message_id=task.message_id)
        try:
            async with asyncio.timeout(self._send_timeout_seconds):
                await self._bot.send_message(**kwargs)
        except Exception:
            logger.warning("send_failed", extra={"task_id": task.task_id, "chat_id": task.chat_id})
            raise
