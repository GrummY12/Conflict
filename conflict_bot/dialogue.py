from __future__ import annotations

from .domain import ConflictSession, Stage
from .privacy import SensitiveFinding, find_sensitive
from .safety import SafetyResult, check_danger


def next_prompt(session: ConflictSession) -> str:
    prompts = {
        Stage.SITUATION: "Опишите ситуацию свободным текстом. Можно отправить несколько сообщений.",
        Stage.PARTICIPANTS: "Кто участвует в конфликте и какие у вас отношения?",
        Stage.GOAL: "Чего вы хотите добиться?",
        Stage.EXTRA: "Добавьте переписку, документы или дополнительные факты либо нажмите «Разобрать ситуацию».",
    }
    return prompts[session.stage]


def inspect_text(text: str) -> tuple[list[SensitiveFinding], SafetyResult]:
    return find_sensitive(text), check_danger(text)
