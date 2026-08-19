from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class Stage(StrEnum):
    IDLE = "idle"
    SITUATION = "situation"
    PARTICIPANTS = "participants"
    GOAL = "goal"
    EXTRA = "extra"
    REVIEW = "review"
    STRATEGY = "strategy"
    RESPONSE = "response"


@dataclass
class ConflictSession:
    user_id: int
    stage: Stage = Stage.IDLE
    situation: str = ""
    participants: str = ""
    goal: str = ""
    extra: list[str] = field(default_factory=list)
    analysis: dict[str, Any] | None = None
    response: str = ""
    strategy: str = ""
    no_history: bool = False

    def context(self) -> str:
        parts = [
            f"Ситуация:\n{self.situation}",
            f"Участники:\n{self.participants}",
            f"Цель пользователя:\n{self.goal}",
        ]
        if self.extra:
            parts.append("Дополнительная информация:\n" + "\n".join(self.extra))
        return "\n\n".join(parts)

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["stage"] = self.stage.value
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ConflictSession:
        data = dict(data)
        data["stage"] = Stage(data.get("stage", Stage.IDLE))
        return cls(**data)
