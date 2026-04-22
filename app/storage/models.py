from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ChatSettings:
    chat_id: int
    chat_type: str
    enabled: bool
    language: str
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row: Any) -> "ChatSettings":
        return cls(
            chat_id=int(row["chat_id"]),
            chat_type=str(row["chat_type"]),
            enabled=bool(row["enabled"]),
            language=str(row["language"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )
