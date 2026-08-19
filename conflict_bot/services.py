from __future__ import annotations

from typing import Any

from .domain import ConflictSession
from .llm import LLMClient, LLMUnavailable
from .privacy import anonymize
from .safety import check_response

ANALYSIS_FIELDS = (
    "summary",
    "facts",
    "assumptions_emotions",
    "user_position",
    "other_position",
    "subject",
    "interests",
    "strengths",
    "weaknesses_risks",
    "escalators",
    "options",
    "recommendation",
)


class ConflictService:
    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    async def analyze(self, session: ConflictSession) -> dict[str, Any]:
        safe_context = anonymize(session.context())
        system = (
            "Ты нейтральный конфликтолог. Не принимай сторону автоматически и указывай слабые "
            "места позиции пользователя. Верни только JSON с ключами: " + ", ".join(ANALYSIS_FIELDS)
            + ". Значения facts, interests, strengths, weaknesses_risks, escalators и options — массивы строк."
        )
        try:
            result = await self.llm.complete_json(system, safe_context)
            return {key: result.get(key, []) if key != "summary" and key != "recommendation" else result.get(key, "") for key in ANALYSIS_FIELDS}
        except (LLMUnavailable, ValueError, TypeError):
            return self._fallback_analysis(session)

    async def write_response(self, session: ConflictSession, style: str) -> str:
        context = anonymize(session.context())
        prompt = f"Стратегия: {session.strategy}\nСтиль: {style}\nРазбор: {session.analysis}"
        try:
            return await self.llm.complete(
                "Составь короткое сообщение от первого лица без угроз, оскорблений и признания "
                "вины. Не выдавай себя за юриста. Верни только текст сообщения.",
                f"{context}\n{prompt}",
            )
        except LLMUnavailable:
            return (
                f"Здравствуйте. Предлагаю обсудить ситуацию спокойно и опираться на конкретные факты. "
                f"Моя цель — {session.goal or 'найти рабочее решение'}. "
                "Пожалуйста, уточните вашу позицию и предложите вариант дальнейших действий."
            )

    async def edit_response(self, session: ConflictSession, instruction: str) -> str:
        try:
            result = await self.llm.complete(
                "Отредактируй сообщение по инструкции. Сохрани смысл, убери угрозы, оскорбления "
                "и лишние персональные данные. Верни только готовый текст.",
                f"Текущий текст:\n{session.response}\nИнструкция:\n{instruction}",
            )
            return result
        except LLMUnavailable:
            return session.response

    def response_risks(self, text: str) -> list[str]:
        return check_response(text)

    def _fallback_analysis(self, session: ConflictSession) -> dict[str, Any]:
        return {
            "summary": session.situation[:500],
            "facts": ["Описанные пользователем сведения требуют проверки второй стороной."],
            "assumptions_emotions": ["Часть выводов может быть интерпретацией или эмоциональной оценкой."],
            "user_position": session.goal or "Позиция пользователя пока сформулирована неполно.",
            "other_position": "Позицию второй стороны нужно уточнить напрямую.",
            "subject": "Разногласие вокруг описанной ситуации и ожидаемого результата.",
            "interests": ["Пользователь: ясность, уважительное решение и контроль рисков.", "Вторая сторона: неизвестно, требует уточнения."],
            "strengths": ["Пользователь готов структурировать ситуацию и уточнить цель."],
            "weaknesses_risks": ["Недостаток проверенных фактов может привести к поспешным выводам."],
            "escalators": ["Обвинения, категоричность, угрозы и обсуждение мотивов без доказательств."],
            "options": ["Уточнить факты", "Ответить спокойно", "Взять паузу перед ответом"],
            "recommendation": "Начать с нейтрального уточнения фактов и цели второй стороны.",
        }
