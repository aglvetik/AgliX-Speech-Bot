from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


class ConfigError(RuntimeError):
    pass


def _read_int(name: str, default: int, minimum: int = 1) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer") from exc
    if value < minimum:
        raise ConfigError(f"{name} must be >= {minimum}")
    return value


def _read_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name, str(default)).strip().lower()
    if raw in {"1", "true", "yes", "y", "on"}:
        return True
    if raw in {"0", "false", "no", "n", "off"}:
        return False
    raise ConfigError(f"{name} must be a boolean")


def _read_optional_str(name: str) -> str | None:
    value = os.getenv(name, "").strip()
    return value or None


def _read_optional_language(name: str, default: str = "auto") -> str | None:
    value = os.getenv(name, default).strip()
    if not value or value.lower() in {"auto", "none", "detect"}:
        return None
    return value


@dataclass(frozen=True)
class Settings:
    bot_token: str
    bot_mode: str
    stt_model: str
    stt_device: str
    stt_compute_type: str
    stt_language: str | None
    vad_enabled: bool
    vad_min_silence_ms: int
    stt_beam_size: int
    stt_condition_on_previous_text: bool
    max_audio_duration_seconds: int
    max_file_size_mb: int
    queue_maxsize: int
    max_concurrent_transcriptions: int
    download_timeout_seconds: int
    transcription_timeout_seconds: int
    send_message_timeout_seconds: int
    temp_dir: Path
    sqlite_path: Path
    log_level: str
    telegram_local_api_url: str | None
    redis_url: str | None

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    @classmethod
    def from_env(cls, env_file: str | Path | None = None) -> "Settings":
        load_dotenv(dotenv_path=env_file)

        bot_token = os.getenv("BOT_TOKEN", "").strip()
        if not bot_token:
            raise ConfigError("BOT_TOKEN is required")

        bot_mode = os.getenv("BOT_MODE", "polling").strip().lower() or "polling"
        if bot_mode != "polling":
            raise ConfigError("Only BOT_MODE=polling is supported in this MVP")

        return cls(
            bot_token=bot_token,
            bot_mode=bot_mode,
            stt_model=os.getenv("STT_MODEL", "small").strip() or "small",
            stt_device=os.getenv("STT_DEVICE", "cpu").strip() or "cpu",
            stt_compute_type=os.getenv("STT_COMPUTE_TYPE", "int8").strip() or "int8",
            stt_language=_read_optional_language("STT_LANGUAGE"),
            vad_enabled=_read_bool("VAD_ENABLED", True),
            vad_min_silence_ms=_read_int("VAD_MIN_SILENCE_MS", 500),
            stt_beam_size=_read_int("STT_BEAM_SIZE", 1),
            stt_condition_on_previous_text=_read_bool("STT_CONDITION_ON_PREVIOUS_TEXT", False),
            max_audio_duration_seconds=_read_int("MAX_AUDIO_DURATION_SECONDS", 180),
            max_file_size_mb=_read_int("MAX_FILE_SIZE_MB", 20),
            queue_maxsize=_read_int("QUEUE_MAXSIZE", 100),
            max_concurrent_transcriptions=_read_int("MAX_CONCURRENT_TRANSCRIPTIONS", 1),
            download_timeout_seconds=_read_int("DOWNLOAD_TIMEOUT_SECONDS", 30),
            transcription_timeout_seconds=_read_int("TRANSCRIPTION_TIMEOUT_SECONDS", 120),
            send_message_timeout_seconds=_read_int("SEND_MESSAGE_TIMEOUT_SECONDS", 15),
            temp_dir=Path(os.getenv("TEMP_DIR", "/opt/tg-stt-bot/tmp")).expanduser(),
            sqlite_path=Path(os.getenv("SQLITE_PATH", "/opt/tg-stt-bot/data/bot.db")).expanduser(),
            log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper() or "INFO",
            telegram_local_api_url=_read_optional_str("TELEGRAM_LOCAL_API_URL"),
            redis_url=_read_optional_str("REDIS_URL"),
        )
