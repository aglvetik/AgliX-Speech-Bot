from __future__ import annotations

from app.bot.commands import build_bot_commands


def test_commands_are_registered() -> None:
    commands = [command.command for command in build_bot_commands()]

    assert commands == ["start", "help", "on", "off", "status", "lang", "ping"]
