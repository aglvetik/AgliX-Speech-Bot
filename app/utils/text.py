from __future__ import annotations

import re
from collections.abc import Iterator


_SPACE_BEFORE_PUNCTUATION_RE = re.compile(r"\s+([,.!?;:])")
_SPACE_AFTER_OPENING_RE = re.compile(r"([(\"'])\s+")
_SPACE_BEFORE_CLOSING_RE = re.compile(r"\s+([)\"'])")


def clean_transcript(value: str) -> str:
    text = " ".join((value or "").split()).strip()
    text = _SPACE_BEFORE_PUNCTUATION_RE.sub(r"\1", text)
    text = _SPACE_AFTER_OPENING_RE.sub(r"\1", text)
    text = _SPACE_BEFORE_CLOSING_RE.sub(r"\1", text)
    return text


def chunk_text(text: str, limit: int = 3900) -> Iterator[str]:
    if limit < 1:
        raise ValueError("limit must be >= 1")
    remaining = text.strip()
    while len(remaining) > limit:
        split_at = remaining.rfind("\n", 0, limit)
        if split_at < limit // 2:
            split_at = remaining.rfind(" ", 0, limit)
        if split_at <= 0:
            split_at = limit
        yield remaining[:split_at].rstrip()
        remaining = remaining[split_at:].lstrip()
    if remaining:
        yield remaining
