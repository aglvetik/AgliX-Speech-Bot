from __future__ import annotations

from app.bot.localization import DEFAULT_LOCALE, parse_language_command, t


def test_default_locale_is_russian() -> None:
    assert DEFAULT_LOCALE == "ru"
    assert "\u041e\u0442\u043f\u0440\u0430\u0432\u044c\u0442\u0435" in t(None, "unsupported")


def test_language_command_parser_accepts_russian_phrases() -> None:
    assert parse_language_command("\u0441\u043c\u0435\u043d\u0438\u0442\u044c \u044f\u0437\u044b\u043a \u0440\u0443\u0441\u0441\u043a\u0438\u0439").locale == "ru"
    assert parse_language_command("\u044f\u0437\u044b\u043a \u0441\u043c\u0435\u043d\u0438\u0442\u044c \u0430\u043d\u0433\u043b\u0438\u0439\u0441\u043a\u0438\u0439").locale == "en"


def test_language_command_parser_accepts_english_phrases() -> None:
    assert parse_language_command("change language russian").locale == "ru"
    assert parse_language_command("set language english").locale == "en"


def test_language_command_parser_accepts_slash_command() -> None:
    assert parse_language_command("/lang ru").locale == "ru"
    assert parse_language_command("/lang@mybot en").locale == "en"


def test_language_command_parser_detects_unknown_language_command() -> None:
    parsed = parse_language_command("change language german")

    assert parsed.is_language_command is True
    assert parsed.locale is None
