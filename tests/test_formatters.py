from __future__ import annotations

from app.bot.formatters import format_transcription_response, sender_label


def test_private_response_contains_only_transcript_block() -> None:
    assert format_transcription_response("en", "private", None, "Alice", " hello ") == "<blockquote>hello</blockquote>"


def test_group_response_does_not_add_sender_header() -> None:
    assert (
        format_transcription_response("en", "supergroup", "alice", "Alice Smith", "hello")
        == "<blockquote>hello</blockquote>"
    )


def test_long_response_uses_expandable_blockquote() -> None:
    text = "word " * 120

    assert format_transcription_response("en", "private", None, "Alice", text).startswith("<blockquote expandable>")


def test_sender_label_falls_back_to_someone() -> None:
    assert sender_label(None, "", "en") == "Someone"
