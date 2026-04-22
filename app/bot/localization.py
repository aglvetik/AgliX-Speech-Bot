from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


Locale = Literal["ru", "en"]

DEFAULT_LOCALE: Locale = "ru"
SUPPORTED_LOCALES: set[str] = {"ru", "en"}


@dataclass(frozen=True)
class LanguageCommand:
    is_language_command: bool
    locale: Locale | None = None


_LANGUAGE_ALIASES: dict[str, Locale] = {
    "ru": "ru",
    "rus": "ru",
    "russian": "ru",
    "русский": "ru",
    "рус": "ru",
    "en": "en",
    "eng": "en",
    "english": "en",
    "английский": "en",
    "англ": "en",
}

_LANGUAGE_COMMAND_PREFIXES = (
    "/lang",
    "change language",
    "set language",
    "сменить язык",
    "язык сменить",
)

_LANGUAGE_NAMES: dict[Locale, dict[Locale, str]] = {
    "ru": {"ru": "русский", "en": "английский"},
    "en": {"ru": "Russian", "en": "English"},
}

_MESSAGES: dict[Locale, dict[str, str]] = {
    "ru": {
        "start": (
            "Привет! Я распознаю голосовые сообщения и аудиофайлы локально.\n\n"
            "В личном чате можно сразу отправить voice или audio. "
            "В группах меня нужно включить командой /on."
        ),
        "help": (
            "<b>Что я умею</b>\n"
            "Распознаю voice и audio и отвечаю на исходное сообщение. "
            "Другие типы сообщений не обрабатываются.\n\n"
            "<b>Команды</b>\n"
            "/start — краткое описание\n"
            "/help — помощь\n"
            "/on — включить в группе\n"
            "/off — выключить в группе\n"
            "/status — статус\n"
            "/lang — сменить язык\n\n"
            "В личном чате работаю сразу. В группе включить меня может администратор. "
            "Для работы достаточно видеть сообщения и отправлять ответы."
        ),
        "ping": "pong",
        "group_on": "Распознавание голосовых и аудио сообщений включено",
        "group_off": "Распознавание голосовых и аудио сообщений выключено",
        "status_private": "В личных чатах распознавание всегда включено",
        "status_enabled": "Распознавание включено в этом чате",
        "status_disabled": "Распознавание выключено в этом чате",
        "admin_only": "Только администраторы чата могут использовать эту команду",
        "private_always_on": "В личных чатах распознавание всегда включено",
        "unsupported": "Этот тип сообщений не поддерживается.\nОтправьте голосовое или аудио сообщение.",
        "too_long": "Голосовое сообщение слишком длинное для быстрой обработки",
        "too_large": "Файл слишком большой для быстрой обработки",
        "overloaded": "Сервис временно перегружен, попробуйте позже",
        "no_speech": "Речь не обнаружена",
        "processing_failed": "Не удалось обработать аудио",
        "language_changed": "Язык сообщений изменен: {language}",
        "unknown_language": "Не понял язык. Доступны: русский и английский",
        "language_prompt": "Выберите язык сообщений:",
        "unknown_sender": "Кто-то",
    },
    "en": {
        "start": (
            "Hi! I transcribe voice messages and audio files locally.\n\n"
            "In private chat, send a voice or audio message right away. "
            "In groups, an admin can enable me with /on."
        ),
        "help": (
            "<b>What I do</b>\n"
            "I transcribe voice and audio messages and reply to the original message. "
            "Other message types are not processed.\n\n"
            "<b>Commands</b>\n"
            "/start — short description\n"
            "/help — help\n"
            "/on — enable in a group\n"
            "/off — disable in a group\n"
            "/status — status\n"
            "/lang — change language\n\n"
            "Private chats work immediately. In groups, an admin can enable me. "
            "I only need permission to see messages and send replies."
        ),
        "ping": "pong",
        "group_on": "Voice and audio transcription enabled",
        "group_off": "Voice and audio transcription disabled",
        "status_private": "Voice transcription is always enabled in private chats",
        "status_enabled": "Transcription is enabled in this chat",
        "status_disabled": "Transcription is disabled in this chat",
        "admin_only": "Only chat admins can use this command",
        "private_always_on": "Voice transcription is always enabled in private chats",
        "unsupported": "This message type is not supported.\nSend a voice or audio message.",
        "too_long": "Voice message is too long for fast processing",
        "too_large": "File is too large for fast processing",
        "overloaded": "Service is temporarily overloaded, try again later",
        "no_speech": "No speech detected",
        "processing_failed": "Failed to process audio",
        "language_changed": "Message language changed: {language}",
        "unknown_language": "I did not recognize that language. Available: Russian and English",
        "language_prompt": "Choose message language:",
        "unknown_sender": "Someone",
    },
}


def normalize_locale(value: str | None) -> Locale:
    if value in SUPPORTED_LOCALES:
        return value  # type: ignore[return-value]
    return DEFAULT_LOCALE


def language_name(target_locale: Locale, display_locale: Locale) -> str:
    return _LANGUAGE_NAMES[display_locale][target_locale]


def t(locale: str | None, key: str, **kwargs: object) -> str:
    normalized = normalize_locale(locale)
    template = _MESSAGES[normalized][key]
    return template.format(**kwargs) if kwargs else template


def parse_language_command(text: str | None) -> LanguageCommand:
    normalized = " ".join((text or "").strip().lower().split())
    if not normalized:
        return LanguageCommand(is_language_command=False)

    command_text = normalized
    if normalized.startswith("/lang@"):
        parts = normalized.split(maxsplit=1)
        command_text = "/lang" if len(parts) == 1 else f"/lang {parts[1]}"

    for prefix in _LANGUAGE_COMMAND_PREFIXES:
        if command_text == prefix or command_text.startswith(f"{prefix} "):
            locale = _find_locale(command_text)
            return LanguageCommand(is_language_command=True, locale=locale)

    return LanguageCommand(is_language_command=False)


def _find_locale(text: str) -> Locale | None:
    tokens = text.replace("/", " ").split()
    for token in reversed(tokens):
        locale = _LANGUAGE_ALIASES.get(token)
        if locale:
            return locale
    return None
