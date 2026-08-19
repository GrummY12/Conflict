from __future__ import annotations

import logging
from typing import cast

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from .config import Settings
from .dialogue import inspect_text, next_prompt
from .domain import ConflictSession, Stage
from .llm import LLMClient
from .services import ConflictService
from .storage import Storage

logger = logging.getLogger(__name__)
MAIN_BUTTONS = [["Новый конфликт"], ["Продолжить", "Добавить информацию"], ["Удалить конфликт", "Начать заново"]]
DISCLAIMER = "Ответы бота не являются юридической, медицинской или психологической консультацией."


class Bot:
    def __init__(self, settings: Settings) -> None:
        self.storage = Storage(settings.database_path, settings.session_ttl_hours)
        self.service = ConflictService(LLMClient(settings))
        self.volatile_sessions: dict[int, ConflictSession] = {}

    def application(self, token: str) -> Application:  # type: ignore[type-arg]
        app = Application.builder().token(token).build()
        app.add_handler(CommandHandler("start", self.start))
        app.add_handler(CommandHandler("new", self.new))
        app.add_handler(CommandHandler("help", self.help))
        app.add_handler(CommandHandler("delete", self.delete))
        app.add_handler(CommandHandler("settings", self.settings))
        app.add_handler(CallbackQueryHandler(self.callback))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.text))
        app.add_error_handler(self.error)
        return app

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await self.reply(update, f"Я помогу разобрать конфликт нейтрально и подготовить черновик ответа.\n{DISCLAIMER}", True)

    async def help(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        await self.reply(update, "/new — начать конфликт\n/delete — удалить текущий конфликт\n/settings — режим хранения\n" + DISCLAIMER)

    async def new(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user_id = self.user_id(update)
        self.delete_session(user_id)
        session = ConflictSession(user_id=user_id, stage=Stage.SITUATION, no_history=self.storage.no_history(user_id))
        self.save_session(session)
        await self.reply(update, next_prompt(session))

    async def delete(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        self.delete_session(self.user_id(update))
        await self.reply(update, "Текущий конфликт удалён.")

    async def settings(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        enabled = self.storage.no_history(self.user_id(update))
        keyboard = [[InlineKeyboardButton(f"Не сохранять историю: {'включено' if enabled else 'выключено'}", callback_data="toggle_history")]]
        await self.reply(update, "Настройка хранения текущей сессии:", keyboard=InlineKeyboardMarkup(keyboard))

    async def text(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        text = update.effective_message.text if update.effective_message else ""
        text = text or ""
        session = self.get_session(self.user_id(update))
        if text == "Новый конфликт":
            await self.new(update, context)
            return
        if text == "Начать заново":
            await self.new(update, context)
            return
        if text == "Удалить конфликт":
            await self.delete(update, context)
            return
        if session is None:
            await self.reply(update, "Нажмите «Новый конфликт» или используйте /new.")
            return
        if text == "Добавить информацию":
            session.stage = Stage.EXTRA
            self.save_session(session)
            await self.reply(update, "Отправьте дополнительную информацию.")
            return
        if text == "Продолжить" and session.stage == Stage.EXTRA:
            await self.reply(
                update,
                next_prompt(session),
                keyboard=InlineKeyboardMarkup(
                    [[InlineKeyboardButton("Разобрать ситуацию", callback_data="analyze")]]
                ),
            )
            return
        if session.stage == Stage.RESPONSE and text:
            session.response = await self.service.edit_response(session, text)
            self.save_session(session)
            await self.reply(update, f"Обновлённый черновик:\n\n{session.response}", keyboard=self.edit_keyboard())
            return
        findings, danger = inspect_text(text)
        if danger.dangerous:
            await self.reply(update, danger.message)
            return
        if findings:
            labels = ", ".join(item.label for item in findings)
            keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("Обезличить и продолжить", callback_data="privacy_anonymize")],
                [InlineKeyboardButton("Продолжить без изменений", callback_data="privacy_confirm")],
                [InlineKeyboardButton("Отменить обработку", callback_data="privacy_cancel")],
            ])
            assert context.user_data is not None
            context.user_data["pending_text"] = text
            await self.reply(update, f"В тексте возможно есть чувствительные данные: {labels}.\nУдалите их или замените обозначениями. Можно продолжить после подтверждения.", keyboard=keyboard)
            return
        await self.accept_text(update, session, text)

    async def accept_text(self, update: Update, session: ConflictSession, text: str) -> None:
        if session.stage == Stage.SITUATION:
            session.situation = text
            session.stage = Stage.PARTICIPANTS
        elif session.stage == Stage.PARTICIPANTS:
            session.participants = text
            session.stage = Stage.GOAL
        elif session.stage == Stage.GOAL:
            session.goal = text
            session.stage = Stage.EXTRA
        elif session.stage == Stage.EXTRA:
            session.extra.append(text)
        elif session.stage == Stage.RESPONSE:
            session.response = text
        else:
            session.extra.append(text)
        self.save_session(session)
        if session.stage == Stage.EXTRA:
            await self.reply(
                update,
                next_prompt(session),
                keyboard=InlineKeyboardMarkup(
                    [[InlineKeyboardButton("Разобрать ситуацию", callback_data="analyze")]]
                ),
            )
        elif session.stage in (Stage.SITUATION, Stage.PARTICIPANTS, Stage.GOAL):
            await self.reply(update, next_prompt(session))
        else:
            await self.reply(update, "Информация добавлена.")

    async def callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        if query is None:
            return
        await query.answer()
        user_id = self.user_id(update)
        session = self.get_session(user_id)
        data = query.data or ""
        if data == "toggle_history":
            enabled = not self.storage.no_history(user_id)
            self.storage.set_no_history(user_id, enabled)
            if enabled and session:
                session.no_history = True
                self.storage.delete(user_id)
                self.volatile_sessions[user_id] = session
            elif not enabled and session:
                session.no_history = False
                self.volatile_sessions.pop(user_id, None)
                self.storage.save(session)
            await query.edit_message_text(f"Режим «Не сохранять историю» {'включён' if enabled else 'выключен'}.")
            return
        if session is None:
            await query.edit_message_text("Сессия не найдена. Начните заново через /new.")
            return
        assert context.user_data is not None
        pending = cast(str, context.user_data.get("pending_text", ""))
        if data == "privacy_cancel":
            context.user_data.pop("pending_text", None)
            await query.edit_message_text("Обработка отменена. Отправьте обезличенный текст.")
        elif data == "privacy_anonymize":
            from .privacy import anonymize
            context.user_data.pop("pending_text", None)
            await query.edit_message_text("Данные обезличены перед обработкой.")
            await self.accept_text(update, session, anonymize(pending))
        elif data == "privacy_confirm":
            context.user_data.pop("pending_text", None)
            await query.edit_message_text("Продолжаю после вашего подтверждения.")
            await self.accept_text(update, session, pending)
        elif data == "analyze":
            await self.analyze(update, session)
        elif data.startswith("strategy:"):
            session.strategy = data.split(":", 1)[1]
            self.save_session(session)
            await query.edit_message_text(
                "Выберите стиль готового ответа:",
                reply_markup=self.style_keyboard(),
            )
        elif data.startswith("style:"):
            style = data.split(":", 1)[1]
            session.stage = Stage.RESPONSE
            session.response = await self.service.write_response(session, style)
            self.save_session(session)
            await query.edit_message_text(
                f"Черновик ответа:\n\n{session.response}\n\nВыберите действие:",
                reply_markup=self.edit_keyboard(),
            )
        elif data == "add":
            session.stage = Stage.EXTRA
            self.save_session(session)
            await query.edit_message_text("Отправьте дополнительную информацию.")
        elif data == "restart":
            await self.new(update, context)
        elif data == "delete":
            await self.delete(update, context)
        elif data.startswith("edit:"):
            instruction = data.split(":", 1)[1]
            session.response = await self.service.edit_response(session, instruction)
            self.save_session(session)
            await query.edit_message_text(f"Обновлённый черновик:\n\n{session.response}", reply_markup=self.edit_keyboard())
        elif data == "risks":
            risks = self.service.response_risks(session.response)
            text = "Риски не обнаружены по базовым проверкам." if not risks else "Возможные риски: " + ", ".join(risks)
            await query.edit_message_text(text, reply_markup=self.edit_keyboard())

    async def analyze(self, update: Update, session: ConflictSession) -> None:
        session.analysis = await self.service.analyze(session)
        session.stage = Stage.STRATEGY
        self.save_session(session)
        analysis = session.analysis or {}
        lines = [f"*{key}:* {value}" for key, value in analysis.items()]
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("Договориться", callback_data="strategy:договориться"), InlineKeyboardButton("Ответить спокойно", callback_data="strategy:спокойно")],
            [InlineKeyboardButton("Ответить твёрдо", callback_data="strategy:твёрдо"), InlineKeyboardButton("Запросить конкретику", callback_data="strategy:конкретика")],
            [InlineKeyboardButton("Официальная претензия", callback_data="strategy:официально"), InlineKeyboardButton("Прекратить спор", callback_data="strategy:прекратить")],
            [InlineKeyboardButton("Пока не отвечать", callback_data="strategy:пауза")],
        ])
        await self.reply(update, "\n".join(lines) + "\n\nВыберите стратегию:", keyboard=keyboard)

    def edit_keyboard(self) -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("Сделать короче", callback_data="edit:сделай короче"), InlineKeyboardButton("Сделать мягче", callback_data="edit:сделай мягче")],
            [InlineKeyboardButton("Сделать твёрже", callback_data="edit:сделай твёрже"), InlineKeyboardButton("Убрать обвинения", callback_data="edit:убери обвинения")],
            [InlineKeyboardButton("Риски ответа", callback_data="risks"), InlineKeyboardButton("Добавить информацию", callback_data="add")],
            [InlineKeyboardButton("Начать заново", callback_data="restart"), InlineKeyboardButton("Удалить конфликт", callback_data="delete")],
        ])

    def style_keyboard(self) -> InlineKeyboardMarkup:
        styles = ("спокойный", "дипломатичный", "деловой", "твёрдый", "официальный", "короткий", "сочувствующий")
        return InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(styles[index], callback_data=f"style:{styles[index]}")
                    for index in range(start, min(start + 2, len(styles)))
                ]
                for start in range(0, len(styles), 2)
            ]
        )

    async def error(self, update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
        logger.exception("Unhandled bot error", exc_info=context.error)

    def get_session(self, user_id: int) -> ConflictSession | None:
        return self.volatile_sessions.get(user_id) or self.storage.get(user_id)

    def save_session(self, session: ConflictSession) -> None:
        if session.no_history:
            self.volatile_sessions[session.user_id] = session
        else:
            self.storage.save(session)

    def delete_session(self, user_id: int) -> None:
        self.volatile_sessions.pop(user_id, None)
        self.storage.delete(user_id)

    @staticmethod
    def user_id(update: Update) -> int:
        if update.effective_user is None:
            raise ValueError("Telegram user is required")
        return update.effective_user.id

    async def reply(self, update: Update, text: str, reply_keyboard: bool = False, keyboard: InlineKeyboardMarkup | None = None) -> None:
        if update.effective_message is None:
            return
        await update.effective_message.reply_text(text, reply_markup=keyboard or (ReplyKeyboardMarkup(MAIN_BUTTONS, resize_keyboard=True) if reply_keyboard else None))
