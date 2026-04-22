from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message, ReplyParameters

from app.bot.localization import language_name, parse_language_command, t
from app.config import Settings
from app.services.cleanup_service import CleanupService
from app.services.settings_service import SettingsService
from app.services.transcription_service import AudioIntakeService


logger = logging.getLogger(__name__)
router = Router()


@router.message(CommandStart())
async def handle_start(message: Message, settings_service: SettingsService, settings: Settings) -> None:
    locale = await _locale(message, settings_service)
    await _answer(message, t(locale, "start"), settings)


@router.message(Command("help"))
async def handle_help(message: Message, settings_service: SettingsService, settings: Settings) -> None:
    locale = await _locale(message, settings_service)
    await _answer(message, t(locale, "help"), settings)


@router.message(Command("ping"))
async def handle_ping(message: Message, settings_service: SettingsService, settings: Settings) -> None:
    locale = await _locale(message, settings_service)
    await _answer(message, t(locale, "ping"), settings)


@router.message(Command("on"))
async def handle_on(message: Message, settings_service: SettingsService, settings: Settings) -> None:
    chat_type = _chat_type_value(message.chat.type)
    locale = await settings_service.get_language(message.chat.id, chat_type)
    if chat_type == "private":
        await _answer(message, t(locale, "private_always_on"), settings)
        return
    if not await _is_admin(message):
        await _answer(message, t(locale, "admin_only"), settings)
        return
    await settings_service.set_enabled(message.chat.id, chat_type, True)
    await _answer(message, t(locale, "group_on"), settings)


@router.message(Command("off"))
async def handle_off(message: Message, settings_service: SettingsService, settings: Settings) -> None:
    chat_type = _chat_type_value(message.chat.type)
    locale = await settings_service.get_language(message.chat.id, chat_type)
    if chat_type == "private":
        await _answer(message, t(locale, "private_always_on"), settings)
        return
    if not await _is_admin(message):
        await _answer(message, t(locale, "admin_only"), settings)
        return
    await settings_service.set_enabled(message.chat.id, chat_type, False)
    await _answer(message, t(locale, "group_off"), settings)


@router.message(Command("status"))
async def handle_status(message: Message, settings_service: SettingsService, settings: Settings) -> None:
    chat_type = _chat_type_value(message.chat.type)
    locale = await settings_service.get_language(message.chat.id, chat_type)
    if chat_type == "private":
        await _answer(message, t(locale, "status_private"), settings)
        return
    enabled = await settings_service.is_enabled(message.chat.id, chat_type)
    await _answer(message, t(locale, "status_enabled" if enabled else "status_disabled"), settings)


@router.message(Command("lang"))
async def handle_lang_command(message: Message, settings_service: SettingsService, settings: Settings) -> None:
    if _is_plain_lang_request(message.text):
        locale = await _locale(message, settings_service)
        await _answer(message, t(locale, "language_prompt"), settings, reply=True, reply_markup=_language_keyboard())
        return
    await _handle_language_message(message, settings_service, settings)


@router.callback_query(F.data.in_({"lang:ru", "lang:en"}))
async def handle_lang_callback(callback: CallbackQuery, settings_service: SettingsService, settings: Settings) -> None:
    if callback.message is None or not isinstance(callback.message, Message):
        await callback.answer()
        return
    locale = "ru" if callback.data == "lang:ru" else "en"
    chat_type = _chat_type_value(callback.message.chat.type)
    await settings_service.set_language(callback.message.chat.id, chat_type, locale)
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except Exception:
        logger.debug("language_keyboard_cleanup_failed", extra={"chat_id": callback.message.chat.id})
    await _answer(
        callback.message,
        t(locale, "language_changed", language=language_name(locale, locale)),
        settings,
        reply=True,
    )
    await callback.answer()


@router.message(F.text)
async def handle_text_message(
    message: Message,
    settings_service: SettingsService,
    settings: Settings,
    cleanup_service: CleanupService,
) -> None:
    parsed = parse_language_command(message.text)
    if parsed.is_language_command:
        await _handle_language_message(message, settings_service, settings)
        return

    if _chat_type_value(message.chat.type) == "private":
        await _send_temporary_private_warning(message, settings_service, settings, cleanup_service)


@router.message(F.voice | F.audio)
async def handle_audio_message(
    message: Message,
    audio_intake_service: AudioIntakeService,
) -> None:
    await audio_intake_service.handle_message(message)


@router.message()
async def handle_unsupported_message(
    message: Message,
    settings_service: SettingsService,
    settings: Settings,
    cleanup_service: CleanupService,
) -> None:
    if _chat_type_value(message.chat.type) != "private":
        return
    await _send_temporary_private_warning(message, settings_service, settings, cleanup_service)


async def _is_admin(message: Message) -> bool:
    user = message.from_user
    if user is None:
        return False
    try:
        member = await message.bot.get_chat_member(message.chat.id, user.id)
    except Exception:
        logger.warning("admin_check_failed", extra={"chat_id": message.chat.id, "user_id": user.id})
        return False
    status = getattr(member, "status", "")
    status_value = getattr(status, "value", status)
    return status_value in {"creator", "administrator"}


def _chat_type_value(chat_type: Any) -> str:
    return str(getattr(chat_type, "value", chat_type))


async def _locale(message: Message, settings_service: SettingsService) -> str:
    chat_type = _chat_type_value(message.chat.type)
    return await settings_service.get_language(message.chat.id, chat_type)


async def _handle_language_message(message: Message, settings_service: SettingsService, settings: Settings) -> None:
    chat_type = _chat_type_value(message.chat.type)
    current_locale = await settings_service.get_language(message.chat.id, chat_type)
    parsed = parse_language_command(message.text)
    if parsed.locale is None:
        await _answer(message, t(current_locale, "unknown_language"), settings, reply=True)
        return
    await settings_service.set_language(message.chat.id, chat_type, parsed.locale)
    await _answer(
        message,
        t(parsed.locale, "language_changed", language=language_name(parsed.locale, parsed.locale)),
        settings,
        reply=True,
    )


async def _send_temporary_private_warning(
    message: Message,
    settings_service: SettingsService,
    settings: Settings,
    cleanup_service: CleanupService,
) -> None:
    locale = await _locale(message, settings_service)
    warning = await _answer(message, t(locale, "unsupported"), settings, reply=True)
    cleanup_service.schedule_message_delete(message.bot, message.chat.id, warning.message_id, delay_seconds=60)


def _is_plain_lang_request(text: str | None) -> bool:
    command = " ".join((text or "").strip().lower().split())
    if command.startswith("/lang@"):
        return len(command.split()) == 1
    return command == "/lang"


def _language_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
                InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en"),
            ]
        ]
    )


async def _answer(
    message: Message,
    text: str,
    settings: Settings,
    reply: bool = False,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> Message:
    kwargs: dict[str, Any] = {"chat_id": message.chat.id, "text": text, "parse_mode": "HTML"}
    if reply:
        kwargs["reply_parameters"] = ReplyParameters(message_id=message.message_id)
    if reply_markup is not None:
        kwargs["reply_markup"] = reply_markup
    try:
        async with asyncio.timeout(settings.send_message_timeout_seconds):
            return await message.bot.send_message(**kwargs)
    except Exception:
        logger.warning("send_failed", extra={"chat_id": message.chat.id})
        raise
