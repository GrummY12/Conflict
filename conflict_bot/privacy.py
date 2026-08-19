from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SensitiveFinding:
    category: str
    label: str


PATTERNS: tuple[tuple[str, str, str], ...] = (
    ("passport", "паспортные данные", r"\b(?:паспорт|passport)\D{0,20}\d{4}\s?\d{6}\b"),
    ("bank", "банковские реквизиты", r"\b(?:\d[ -]?){16,20}\b"),
    ("phone", "телефон", r"(?<!\w)(?:\+?\d[\d ()-]{8,}\d)(?!\w)"),
    ("secret", "пароль, токен или ключ", r"(?i)\b(?:password|passwd|token|api[_ -]?key|secret)\s*[:=]\s*\S+"),
    ("address", "адрес", r"(?i)\b(?:ул\.|улица|проспект|г\.|город|адрес)\s+[^\n,]{3,}"),
    ("medical", "медицинские данные", r"(?i)\b(?:диагноз|медицинск|лечение|анализы|больниц)"),
    ("commercial", "коммерческая тайна", r"(?i)\b(?:конфиденциально|коммерческая тайна|NDA|секрет фирмы)"),
    ("military", "потенциально военная или государственная информация", r"(?i)\b(?:военн|госуда|оборон|служебного пользования)"),
)


def find_sensitive(text: str) -> list[SensitiveFinding]:
    findings: list[SensitiveFinding] = []
    for category, label, pattern in PATTERNS:
        if re.search(pattern, text):
            findings.append(SensitiveFinding(category, label))
    return findings


def anonymize(text: str) -> str:
    result = re.sub(r"(?i)(?:\+?\d[\d ()-]{8,}\d)", "[ТЕЛЕФОН]", text)
    result = re.sub(r"(?i)\b(?:password|passwd|token|api[_ -]?key|secret)\s*[:=]\s*\S+", "[СЕКРЕТ]", result)
    result = re.sub(r"(?i)\b(?:ул\.|улица|проспект|г\.|город|адрес)\s+[^\n,]{3,}", "[АДРЕС]", result)
    result = re.sub(r"\b(?:паспорт|passport)\D{0,20}\d{4}\s?\d{6}\b", "[ПАСПОРТНЫЕ ДАННЫЕ]", result, flags=re.I)
    return result
