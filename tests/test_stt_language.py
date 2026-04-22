from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from app.stt.model import FasterWhisperModel


class FakeWhisperModel:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def transcribe(self, path: str, **kwargs):
        self.calls.append(kwargs)
        return [SimpleNamespace(text="привет")], None


def make_model() -> tuple[FasterWhisperModel, FakeWhisperModel]:
    fake = FakeWhisperModel()
    model = FasterWhisperModel(
        model_name="small",
        device="cpu",
        compute_type="int8",
        language=None,
        vad_enabled=True,
        vad_min_silence_ms=500,
        beam_size=1,
        condition_on_previous_text=False,
    )
    model._model = fake
    return model, fake


def test_short_audio_forces_russian_language() -> None:
    model, fake = make_model()

    model.transcribe(Path("/tmp/audio.ogg"), audio_duration_seconds=4)

    assert fake.calls[0]["language"] == "ru"


def test_long_audio_uses_auto_detection() -> None:
    model, fake = make_model()

    model.transcribe(Path("/tmp/audio.ogg"), audio_duration_seconds=30)

    assert "language" not in fake.calls[0]
