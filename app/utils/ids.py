from __future__ import annotations

import uuid


def new_task_id() -> str:
    return uuid.uuid4().hex


def unique_audio_filename(suffix: str) -> str:
    return f"{uuid.uuid4().hex}{safe_suffix(suffix)}"


def safe_suffix(suffix: str | None, default: str = ".ogg") -> str:
    raw = (suffix or default).strip().lower()
    if not raw:
        raw = default
    if not raw.startswith("."):
        raw = f".{raw}"
    cleaned = "." + "".join(ch for ch in raw[1:] if ch.isalnum())
    if len(cleaned) < 2 or len(cleaned) > 12:
        return default
    return cleaned
