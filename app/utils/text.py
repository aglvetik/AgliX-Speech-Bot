from __future__ import annotations

from collections.abc import Iterator
import re


_SPACE_BEFORE_PUNCTUATION_RE = re.compile(r"\s+([,.!?;:])")
_SPACE_AFTER_OPENING_RE = re.compile(r"([(\"'])\s+")
_SPACE_BEFORE_CLOSING_RE = re.compile(r"\s+([)\"'])")
_FILLER_WORDS = {
    "это",
    "и",
    "ну",
    "вот",
    "типа",
    "как",
    "like",
    "just",
    "so",
    "and",
}


def clean_transcript(value: str) -> str:
    text = " ".join((value or "").split()).strip()
    text = _remove_near_duplicate_fragments(text)
    text = _SPACE_BEFORE_PUNCTUATION_RE.sub(r"\1", text)
    text = _SPACE_AFTER_OPENING_RE.sub(r"\1", text)
    text = _SPACE_BEFORE_CLOSING_RE.sub(r"\1", text)
    return text


def _remove_near_duplicate_fragments(text: str) -> str:
    words = text.split()
    if len(words) < 6:
        return text

    result = words[:]
    index = 0
    while index < len(result):
        removed = False
        for phrase_len in range(4, 1, -1):
            phrase = result[index : index + phrase_len]
            if len(phrase) < phrase_len or not _looks_like_filler_fragment(phrase):
                continue
            max_next = min(index + phrase_len + 5, len(result) - phrase_len + 1)
            for next_index in range(index + phrase_len, max_next):
                if _normalized_words(result[next_index : next_index + phrase_len]) == _normalized_words(phrase):
                    del result[next_index : next_index + phrase_len]
                    removed = True
                    break
            if removed:
                break
        if not removed:
            index += 1
    return " ".join(result)


def _looks_like_filler_fragment(words: list[str]) -> bool:
    normalized = _normalized_words(words)
    return any(word in _FILLER_WORDS for word in normalized)


def _normalized_words(words: list[str]) -> list[str]:
    return [re.sub(r"^\W+|\W+$", "", word.lower()) for word in words]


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
