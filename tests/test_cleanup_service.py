from __future__ import annotations

import os
import time

import pytest

from app.services.cleanup_service import CleanupService


@pytest.mark.asyncio
async def test_cleanup_service_deletes_file(tmp_path) -> None:
    target = tmp_path / "audio.ogg"
    target.write_bytes(b"audio")

    await CleanupService().delete_file(target)

    assert not target.exists()


@pytest.mark.asyncio
async def test_cleanup_service_removes_stale_files(tmp_path) -> None:
    stale = tmp_path / "stale.ogg"
    fresh = tmp_path / "fresh.ogg"
    stale.write_bytes(b"old")
    fresh.write_bytes(b"new")
    old_time = time.time() - 10_000
    os.utime(stale, (old_time, old_time))

    await CleanupService().cleanup_old_files(tmp_path, max_age_seconds=60)

    assert not stale.exists()
    assert fresh.exists()


class FakeBot:
    def __init__(self) -> None:
        self.deleted: list[tuple[int, int]] = []

    async def delete_message(self, chat_id: int, message_id: int) -> None:
        self.deleted.append((chat_id, message_id))


@pytest.mark.asyncio
async def test_cleanup_service_schedules_message_deletion() -> None:
    bot = FakeBot()
    task = CleanupService().schedule_message_delete(bot, chat_id=1, message_id=2, delay_seconds=0)

    await task

    assert bot.deleted == [(1, 2)]
