from __future__ import annotations

from pathlib import Path

import pytest

from app.services.transcription_service import NoSpeechDetected, TranscriptionService


class FakeTranscriber:
    def __init__(self, text: str) -> None:
        self.text = text
        self.calls = 0

    def transcribe(self, audio_path: Path, audio_duration_seconds: int | None = None) -> str:
        self.calls += 1
        return self.text


@pytest.mark.asyncio
async def test_transcription_service_returns_clean_text() -> None:
    transcriber = FakeTranscriber("  hello   world  ")
    service = TranscriptionService(transcriber=transcriber, timeout_seconds=5)

    result = await service.transcribe(Path("/tmp/audio.ogg"))

    assert result == "hello world"
    assert transcriber.calls == 1


@pytest.mark.asyncio
async def test_transcription_service_raises_on_empty_text() -> None:
    service = TranscriptionService(transcriber=FakeTranscriber("   "), timeout_seconds=5)

    with pytest.raises(NoSpeechDetected):
        await service.transcribe(Path("/tmp/audio.ogg"))


@pytest.mark.asyncio
async def test_transcription_service_preserves_repeated_words_and_phrases() -> None:
    service = TranscriptionService(
        transcriber=FakeTranscriber(
            " one, two, three  "
            "\u0418\u0442\u0430\u043a \u0418\u0442\u0430\u043a \u0418\u0442\u0430\u043a "
            "\u044d\u0442\u043e \u0438 \u0431\u043b\u044f\u0442\u044c "
            "\u044d\u0442\u043e \u0438 \u0435\u0449\u0435 500 "
        ),
        timeout_seconds=5,
    )

    result = await service.transcribe(Path("/tmp/audio.ogg"))

    assert (
        result
        == "one, two, three \u0418\u0442\u0430\u043a \u0418\u0442\u0430\u043a \u0418\u0442\u0430\u043a "
        "\u044d\u0442\u043e \u0438 \u0431\u043b\u044f\u0442\u044c \u044d\u0442\u043e \u0438 \u0435\u0449\u0435 500"
    )
