# План реализации MVP «Бот Конфликтолог»

## Стек

- Python 3.11+
- `python-telegram-bot` в режиме polling
- `httpx` для OpenAI-совместимого LLM API
- SQLite через стандартный `sqlite3` для текущих сессий и настроек
- `pytest`, `ruff`, `mypy`

## Структура

- `conflict_bot/telegram.py` — Telegram-команды, callback-кнопки и сообщения
- `conflict_bot/dialogue.py` — состояния и переходы сценария
- `conflict_bot/domain.py` — модели конфликта, стратегий и ответа
- `conflict_bot/services/` — intake, privacy/safety, анализ, планирование и генерация
- `conflict_bot/storage.py` — SQLite-хранилище сессий и настроек
- `conflict_bot/llm.py` — таймауты, retry и OpenAI-совместимый клиент
- `tests/` — тесты privacy, safety, storage и переходов сценария

## Этапы

1. Создать конфигурацию, модели и SQLite-хранилище.
2. Реализовать проверку чувствительных данных, обезличивание и опасные ситуации.
3. Добавить LLM-сервисы с безопасными JSON-контрактами и fallback при недоступности.
4. Подключить Telegram-сценарий с много-сообщительным intake.
5. Добавить редактирование ответа, удаление сессий и режим без сохранения.
6. Документировать локальный запуск, переменные окружения и ограничения MVP.
7. Выполнить lint, typecheck, тесты и сборку.

## Pre-commit

Репозиторий новый и не содержит `.pre-commit-config.yaml` или `.husky/`; hook setup не требуется.
