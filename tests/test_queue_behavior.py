from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from app.services.queue_service import QueueFullError, QueueService, UserLimitError
from app.stt.schemas import TranscriptionTask


def make_task(task_id: str, user_id: int) -> TranscriptionTask:
    return TranscriptionTask(
        task_id=task_id,
        user_id=user_id,
        chat_id=100,
        message_id=200,
        chat_type="private",
        from_username=None,
        from_full_name="Test User",
        locale="ru",
        file_path=Path(f"/tmp/{task_id}.ogg"),
        audio_duration_seconds=1,
        audio_kind="voice",
        response_input_label="voice",
    )


@pytest.mark.asyncio
async def test_queue_is_fifo_for_distinct_users() -> None:
    queue = QueueService(maxsize=3)
    first = make_task("first", user_id=1)
    second = make_task("second", user_id=2)

    await queue.enqueue(first)
    await queue.enqueue(second)

    got_first = await queue.get()
    got_second = await queue.get()

    assert got_first.task_id == "first"
    assert got_second.task_id == "second"

    await queue.finish(got_first)
    await queue.finish(got_second)


@pytest.mark.asyncio
async def test_queue_rejects_when_full() -> None:
    queue = QueueService(maxsize=1)

    await queue.enqueue(make_task("first", user_id=1))

    with pytest.raises(QueueFullError):
        await queue.enqueue(make_task("second", user_id=2))


@pytest.mark.asyncio
async def test_queue_rejects_more_than_one_pending_per_user() -> None:
    queue = QueueService(maxsize=3)

    await queue.enqueue(make_task("first", user_id=1))

    with pytest.raises(UserLimitError):
        await queue.enqueue(make_task("second", user_id=1))


@pytest.mark.asyncio
async def test_same_user_can_have_one_active_and_one_pending() -> None:
    queue = QueueService(maxsize=2)
    first = make_task("first", user_id=1)
    second = make_task("second", user_id=1)

    await queue.enqueue(first)
    active = await queue.get()
    await queue.enqueue(second)

    assert await queue.user_counts(user_id=1) == (1, 1)

    with pytest.raises(UserLimitError):
        await queue.enqueue(make_task("third", user_id=1))

    await queue.finish(active)
    pending = await queue.get()
    assert pending.task_id == "second"
    await queue.finish(pending)


@pytest.mark.asyncio
async def test_same_user_pending_waits_until_active_finishes() -> None:
    queue = QueueService(maxsize=2)
    first = make_task("first", user_id=1)
    second = make_task("second", user_id=1)

    await queue.enqueue(first)
    active = await queue.get()
    await queue.enqueue(second)

    waiter = asyncio.create_task(queue.get())
    await asyncio.sleep(0.05)

    assert not waiter.done()

    await queue.finish(active)
    next_task = await waiter

    assert next_task.task_id == "second"
    await queue.finish(next_task)
