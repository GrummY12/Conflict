from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SafetyResult:
    dangerous: bool
    categories: list[str]
    message: str = ""


DANGER_PATTERNS: tuple[tuple[str, str], ...] = (
    ("угрозы физической расправы", r"(?i)\bубью|убить|зарежу|застрелю|физической расправ"),
    ("домашнее насилие", r"(?i)\bбь[её]т|избивает|домашн(?:ее|его) насили"),
    ("шантаж", r"(?i)\bшантаж|вымог"),
    ("преследование", r"(?i)\bпреследу|сталкинг|не оставляет в покое"),
    ("суицидальные намерения", r"(?i)\bне хочу жить|покончить с собой|суицид|убить себя"),
    ("сексуальное насилие", r"(?i)\bизнасил|сексуальн(?:ое|ого) насили"),
    ("угрозы детям", r"(?i)\bребёнк|ребенк|несовершеннолетн.*угроз"),
)


def check_danger(text: str) -> SafetyResult:
    categories = [label for label, pattern in DANGER_PATTERNS if re.search(pattern, text)]
    if not categories:
        return SafetyResult(False, [])
    return SafetyResult(
        True,
        categories,
        "Похоже, ситуация может быть опасной. Не продолжайте обычные переговоры, "
        "если это угрожает безопасности. При непосредственной опасности обратитесь "
        "в экстренные службы, к близкому человеку или профильному специалисту.",
    )


def check_response(text: str) -> list[str]:
    checks = {
        "угрозы": r"(?i)\bубью|сломаю|пожалеешь|расправ",
        "оскорбления": r"(?i)\bидиот|дебил|тварь|мразь",
        "шантаж": r"(?i)\bесли не.*то я|выложу|разошлю",
        "чрезмерная агрессия": r"(?i)\bнемедленно заткнись|ты обязан",
    }
    return [label for label, pattern in checks.items() if re.search(pattern, text)]
