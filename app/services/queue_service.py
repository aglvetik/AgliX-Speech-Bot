from __future__ import annotations

import asyncio
from collections import Counter

from app.stt.schemas import TranscriptionTask


class QueueFullError(RuntimeError):
    pass


class UserLimitError(RuntimeError):
    pass


class QueueService:
    def __init__(self, maxsize: int) -> None:
        if maxsize < 1:
            raise ValueError("maxsize must be >= 1")
        self._queue: asyncio.Queue[TranscriptionTask] = asyncio.Queue(maxsize=maxsize)
        self._lock = asyncio.Lock()
        self._condition = asyncio.Condition(self._lock)
        self._pending_by_user: Counter[int] = Counter()
        self._active_by_user: Counter[int] = Counter()
        self._held_count = 0

    @property
    def qsize(self) -> int:
        return self._queue.qsize() + self._held_count

    @property
    def maxsize(self) -> int:
        return self._queue.maxsize

    async def enqueue(self, task: TranscriptionTask) -> None:
        async with self._condition:
            if self.qsize >= self.maxsize:
                raise QueueFullError()
            if self._pending_by_user[task.user_id] >= 1:
                raise UserLimitError()
            try:
                self._queue.put_nowait(task)
            except asyncio.QueueFull as exc:
                raise QueueFullError() from exc
            self._pending_by_user[task.user_id] += 1
            self._condition.notify_all()

    async def get(self) -> TranscriptionTask:
        task = await self._queue.get()
        async with self._condition:
            if self._active_by_user[task.user_id] >= 1:
                self._held_count += 1
                try:
                    await self._condition.wait_for(lambda: self._active_by_user[task.user_id] < 1)
                except BaseException:
                    self._held_count -= 1
                    self._queue.put_nowait(task)
                    self._queue.task_done()
                    self._condition.notify_all()
                    raise
                self._held_count -= 1
            self._mark_started(task)
        return task

    async def finish(self, task: TranscriptionTask) -> None:
        async with self._condition:
            self._active_by_user[task.user_id] -= 1
            if self._active_by_user[task.user_id] <= 0:
                del self._active_by_user[task.user_id]
            self._condition.notify_all()
        self._queue.task_done()

    async def join(self) -> None:
        await self._queue.join()

    async def user_counts(self, user_id: int) -> tuple[int, int]:
        async with self._condition:
            return self._active_by_user[user_id], self._pending_by_user[user_id]

    def _mark_started(self, task: TranscriptionTask) -> None:
        self._pending_by_user[task.user_id] -= 1
        if self._pending_by_user[task.user_id] <= 0:
            del self._pending_by_user[task.user_id]
        self._active_by_user[task.user_id] += 1
