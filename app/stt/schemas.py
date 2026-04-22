from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class IncomingAudio:
    file_id: str
    duration_seconds: int | None
    file_size: int | None
    suffix: str
    kind: str
    response_label: str


@dataclass(frozen=True)
class TranscriptionTask:
    task_id: str
    user_id: int
    chat_id: int
    message_id: int
    chat_type: str
    from_username: str | None
    from_full_name: str
    locale: str
    file_path: Path
    audio_duration_seconds: int | None
    audio_kind: str
    response_input_label: str
    created_at: float = field(default_factory=time.time)
