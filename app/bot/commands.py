from __future__ import annotations

from aiogram import Bot
from aiogram.types import BotCommand


def build_bot_commands() -> list[BotCommand]:
    return [
        BotCommand(command="start", description="Start the bot"),
        BotCommand(command="help", description="Show help"),
        BotCommand(command="on", description="Enable group transcription"),
        BotCommand(command="off", description="Disable group transcription"),
        BotCommand(command="status", description="Show transcription status"),
        BotCommand(command="lang", description="Change message language"),
        BotCommand(command="ping", description="Check bot availability"),
    ]


async def register_bot_commands(bot: Bot) -> None:
    await bot.set_my_commands(build_bot_commands())
