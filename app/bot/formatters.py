from __future__ import annotations

from html import escape

from app.bot.localization import t
from app.utils.text import clean_transcript


EXPANDABLE_TRANSCRIPT_THRESHOLD = 450


def sender_label(username: str | None, full_name: str | None, locale: str = "ru") -> str:
    if username:
        return f"@{username.lstrip('@')}"
    name = (full_name or "").strip()
    return name or t(locale, "unknown_sender")


def format_transcription_response(
    locale: str,
    chat_type: str,
    username: str | None,
    full_name: str | None,
    transcript: str,
    expandable: bool | None = None,
) -> str:
    text = escape(clean_transcript(transcript))
    should_expand = len(text) > EXPANDABLE_TRANSCRIPT_THRESHOLD if expandable is None else expandable
    tag = "blockquote expandable" if should_expand else "blockquote"
    return f"<{tag}>{text}</blockquote>"
