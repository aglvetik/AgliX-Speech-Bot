from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any

from app.config import Settings


logger = logging.getLogger(__name__)


class FasterWhisperModel:
    def __init__(
        self,
        model_name: str,
        device: str,
        compute_type: str,
        language: str | None,
        vad_enabled: bool,
        vad_min_silence_ms: int,
        beam_size: int,
        condition_on_previous_text: bool,
    ) -> None:
        self._model_name = model_name
        self._device = device
        self._compute_type = compute_type
        self._language = language
        self._vad_enabled = vad_enabled
        self._vad_min_silence_ms = vad_min_silence_ms
        self._beam_size = beam_size
        self._condition_on_previous_text = condition_on_previous_text
        self._model: Any | None = None
        self._lock = threading.Lock()

    @classmethod
    def from_settings(cls, settings: Settings) -> "FasterWhisperModel":
        return cls(
            model_name=settings.stt_model,
            device=settings.stt_device,
            compute_type=settings.stt_compute_type,
            language=settings.stt_language,
            vad_enabled=settings.vad_enabled,
            vad_min_silence_ms=settings.vad_min_silence_ms,
            beam_size=settings.stt_beam_size,
            condition_on_previous_text=settings.stt_condition_on_previous_text,
        )

    def load(self) -> None:
        with self._lock:
            if self._model is not None:
                return
            from faster_whisper import WhisperModel

            start = time.perf_counter()
            logger.info(
                "model_load_started",
                extra={"model": self._model_name, "device": self._device, "compute_type": self._compute_type},
            )
            self._model = WhisperModel(
                self._model_name,
                device=self._device,
                compute_type=self._compute_type,
            )
            logger.info(
                "model_loaded",
                extra={
                    "model": self._model_name,
                    "device": self._device,
                    "compute_type": self._compute_type,
                    "duration_ms": int((time.perf_counter() - start) * 1000),
                },
            )

    def transcribe(self, audio_path: Path, audio_duration_seconds: int | None = None) -> str:
        self.load()
        if self._model is None:
            raise RuntimeError("STT model is not loaded")

        kwargs: dict[str, Any] = {
            "vad_filter": self._vad_enabled,
            "beam_size": self._beam_size,
            "condition_on_previous_text": self._condition_on_previous_text,
        }
        language = self._language_for_duration(audio_duration_seconds)
        if language:
            kwargs["language"] = language
        if self._vad_enabled:
            kwargs["vad_parameters"] = {"min_silence_duration_ms": self._vad_min_silence_ms}

        segments, _info = self._model.transcribe(str(audio_path), **kwargs)
        parts: list[str] = []
        for segment in segments:
            text = getattr(segment, "text", "").strip()
            if text:
                parts.append(text)
        return " ".join(parts).strip()

    def _language_for_duration(self, audio_duration_seconds: int | None) -> str | None:
        if audio_duration_seconds is not None and audio_duration_seconds < 30:
            return "ru"
        return None
