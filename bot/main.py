import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware, Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove, TelegramObject

from app.config import get_settings
from app.db import SessionLocal
from app.models import Ticket, TicketStatus
from app.repositories import (
    attach_group_message,
    complete_ticket,
    create_ticket,
    get_ticket,
    take_ticket,
    update_client_site,
    upsert_client,
)
from bot.keyboards import (
    CHANGE_SITE_BUTTON,
    CREATE_TICKET_BUTTON,
    SKIP_PHOTO_BUTTON,
    TICKET_CATEGORIES,
    TICKET_SUBCATEGORIES,
    category_keyboard,
    main_menu_keyboard,
    skip_photo_keyboard,
    subcategory_keyboard,
    ticket_keyboard,
)
from bot.messages import (
    client_ticket_created_text,
    client_ticket_done_text,
    client_ticket_taken_text,
    ticket_group_text,
)


settings = get_settings()
router = Router()
pending_done_comments: dict[tuple[int, int], int] = {}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


class DbSessionMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        session = SessionLocal()
        data["db"] = session
        try:
            return await handler(event, data)
        finally:
            session.close()
            SessionLocal.remove()


class ClientProfileForm(StatesGroup):
    site = State()


class TicketForm(StatesGroup):
    title = State()
    description = State()
    category = State()
    subcategory = State()
    photo = State()


def user_display_name(message: Message) -> str:
    user = message.from_user
    if user is None:
        return "Клієнт"
    return user.full_name or user.username or str(user.id)


def callback_user_display_name(callback: CallbackQuery) -> str:
    user = callback.from_user
    return user.full_name or user.username or str(user.id)


def normalize_site_url(value: str) -> str | None:
    site_url = value.strip()
    if not site_url:
        return None
    if " " in site_url or "." not in site_url:
        return None
    if not site_url.startswith(("http://", "https://")):
        site_url = f"https://{site_url}"
    return site_url


def ensure_client(message: Message, db):
    if message.from_user is None:
        return None
    return upsert_client(
        db,
        telegram_id=message.from_user.id,
        name=user_display_name(message),
        username=message.from_user.username,
    )


async def ask_for_site(message: Message, state: FSMContext, next_action: str | None = None) -> None:
    await state.set_state(ClientProfileForm.site)
    await state.update_data(next_action=next_action)
    await message.answer(
        "Вкажіть, будь ласка, сайт, по якому будуть тікети.\n"
        "Наприклад: https://example.com",
        reply_markup=ReplyKeyboardRemove(),
    )


async def ask_for_ticket_title(message: Message, state: FSMContext) -> None:
    await state.set_state(TicketForm.title)
    await message.answer("Коротко напишіть тему звернення.", reply_markup=ReplyKeyboardRemove())


async def send_ticket_to_group(bot: Bot, ticket: Ticket) -> Message:
    text = ticket_group_text(ticket)
    keyboard = ticket_keyboard(ticket.id, TicketStatus.NEW.value)

    if ticket.photo_file_id:
        return await bot.send_photo(
            settings.tech_group_id,
            photo=ticket.photo_file_id,
            caption=text,
            reply_markup=keyboard,
        )

    return await bot.send_message(settings.tech_group_id, text, reply_markup=keyboard)


async def update_group_ticket_message(bot: Bot, ticket: Ticket) -> None:
    if not ticket.group_chat_id or not ticket.group_message_id:
        return

    keyboard = ticket_keyboard(ticket.id, ticket.status.value)

    if ticket.photo_file_id:
        await bot.edit_message_caption(
            chat_id=ticket.group_chat_id,
            message_id=ticket.group_message_id,
            caption=ticket_group_text(ticket),
            reply_markup=keyboard,
        )
        return

    await bot.edit_message_text(
        chat_id=ticket.group_chat_id,
        message_id=ticket.group_message_id,
        text=ticket_group_text(ticket),
        reply_markup=keyboard,
    )


async def finish_ticket_creation(
    message: Message,
    state: FSMContext,
    bot: Bot,
    db,
    photo_file_id: str | None,
) -> None:
    if message.from_user is None:
        return

    data = await state.get_data()
    client = ensure_client(message, db)

    if client is None:
        return

    ticket = create_ticket(
        db,
        client,
        data["title"],
        data["description"],
        category=data["category"],
        subcategory=data["subcategory"],
        photo_file_id=photo_file_id,
    )
    ticket.client = client

    group_message = await send_ticket_to_group(bot, ticket)
    attach_group_message(db, ticket.id, group_message.chat.id, group_message.message_id)

    await state.clear()
    await message.answer(client_ticket_created_text(ticket), reply_markup=main_menu_keyboard())


@router.message(CommandStart())
async def start(message: Message, state: FSMContext, db) -> None:
    client = ensure_client(message, db)

    if client is None:
        return

    if not client.site_url:
        await ask_for_site(message, state)
        return

    await message.answer(
        "Привіт! Тут можна подати тікет по сайту.\n\n"
        "Оберіть потрібну дію кнопкою нижче.",
        reply_markup=main_menu_keyboard(),
    )


@router.message(Command("site"))
@router.message(F.text == CHANGE_SITE_BUTTON)
async def site_update_start(message: Message, state: FSMContext, db) -> None:
    if ensure_client(message, db) is None:
        return

    await ask_for_site(message, state)


@router.message(ClientProfileForm.site)
async def save_client_site(message: Message, state: FSMContext, db) -> None:
    if message.from_user is None:
        return

    site_url = normalize_site_url(message.text or "")

    if site_url is None:
        await message.answer(
            "Схоже, це не посилання на сайт. Спробуйте ще раз, наприклад: example.com"
        )
        return

    client = ensure_client(message, db)

    if client is None:
        return

    update_client_site(db, client, site_url)
    data = await state.get_data()

    if data.get("next_action") == "ticket":
        await message.answer("Сайт збережено. Тепер створимо тікет.")
        await ask_for_ticket_title(message, state)
        return

    await state.clear()
    await message.answer(
        "Сайт збережено. Тепер можна створити тікет.",
        reply_markup=main_menu_keyboard(),
    )


@router.message(Command("ticket"))
@router.message(F.text == CREATE_TICKET_BUTTON)
async def ticket_start(message: Message, state: FSMContext, db) -> None:
    client = ensure_client(message, db)

    if client is None:
        return

    if not client.site_url:
        await ask_for_site(message, state, next_action="ticket")
        return

    await ask_for_ticket_title(message, state)


@router.message(TicketForm.title)
async def ticket_title(message: Message, state: FSMContext) -> None:
    title = (message.text or "").strip()

    if len(title) < 3:
        await message.answer("Тема занадто коротка. Напишіть хоча б кілька слів.")
        return

    await state.update_data(title=title)
    await state.set_state(TicketForm.description)
    await message.answer("Опишіть проблему або питання детальніше.")


@router.message(TicketForm.description)
async def ticket_description(message: Message, state: FSMContext) -> None:
    description = (message.text or "").strip()

    if len(description) < 10:
        await message.answer("Опис занадто короткий. Додайте трохи деталей.")
        return

    await state.update_data(description=description)
    await state.set_state(TicketForm.category)
    await message.answer(
        "Оберіть категорію сайту.",
        reply_markup=category_keyboard(),
    )


@router.message(TicketForm.category)
async def ticket_category(message: Message, state: FSMContext) -> None:
    category = (message.text or "").strip()

    if category not in TICKET_CATEGORIES:
        await message.answer("Оберіть категорію кнопкою нижче.", reply_markup=category_keyboard())
        return

    await state.update_data(category=category)
    await state.set_state(TicketForm.subcategory)
    await message.answer(
        "Оберіть тип звернення.",
        reply_markup=subcategory_keyboard(),
    )


@router.message(TicketForm.subcategory)
async def ticket_subcategory(message: Message, state: FSMContext) -> None:
    subcategory = (message.text or "").strip()

    if subcategory not in TICKET_SUBCATEGORIES:
        await message.answer("Оберіть тип звернення кнопкою нижче.", reply_markup=subcategory_keyboard())
        return

    await state.update_data(subcategory=subcategory)
    await state.set_state(TicketForm.photo)
    await message.answer(
        "Якщо потрібно, надішліть фото проблеми одним повідомленням.\n"
        "Якщо фото не потрібно, натисніть кнопку нижче.",
        reply_markup=skip_photo_keyboard(),
    )


@router.message(TicketForm.photo, F.photo)
async def ticket_photo(message: Message, state: FSMContext, bot: Bot, db) -> None:
    photo_file_id = message.photo[-1].file_id
    await finish_ticket_creation(message, state, bot, db, photo_file_id=photo_file_id)


@router.message(TicketForm.photo)
async def ticket_photo_skip(message: Message, state: FSMContext, bot: Bot, db) -> None:
    text = (message.text or "").strip().lower()

    if text not in {SKIP_PHOTO_BUTTON.lower(), "пропустити", "skip", "ні", "no", "-"}:
        await message.answer("Надішліть фото або натисніть кнопку: Пропустити фото")
        return

    await finish_ticket_creation(message, state, bot, db, photo_file_id=None)


@router.callback_query(F.data.startswith("ticket:take:"))
async def take_ticket_callback(callback: CallbackQuery, bot: Bot, db) -> None:
    ticket_id = int(callback.data.split(":")[-1])
    ticket = take_ticket(
        db,
        ticket_id,
        callback.from_user.id,
        callback_user_display_name(callback),
    )

    if ticket is None:
        await callback.answer("Тікет не знайдено.", show_alert=True)
        return

    if ticket.status != TicketStatus.IN_PROGRESS or ticket.assigned_to_id != callback.from_user.id:
        await callback.answer("Цей тікет вже взяли.", show_alert=True)
        return

    await update_group_ticket_message(bot, ticket)
    await bot.send_message(ticket.client.telegram_id, client_ticket_taken_text(ticket))
    await callback.answer("Тікет взято в роботу.")


@router.callback_query(F.data.startswith("ticket:done:"))
async def done_ticket_callback(callback: CallbackQuery, db) -> None:
    ticket_id = int(callback.data.split(":")[-1])
    ticket = get_ticket(db, ticket_id)

    if ticket is None:
        await callback.answer("Тікет не знайдено.", show_alert=True)
        return

    if ticket.assigned_to_id != callback.from_user.id:
        await callback.answer("Закрити може тільки відповідальний спеціаліст.", show_alert=True)
        return

    pending_done_comments[(callback.message.chat.id, callback.from_user.id)] = ticket_id
    await callback.message.answer(
        f"Напишіть коментар для клієнта по тікету #{ticket_id} наступним повідомленням у цій групі."
    )
    await callback.answer("Чекаю коментар.")


@router.message(F.chat.id == settings.tech_group_id)
async def tech_group_message(message: Message, bot: Bot, db) -> None:
    if message.from_user is None:
        return

    key = (message.chat.id, message.from_user.id)
    ticket_id = pending_done_comments.get(key)

    if ticket_id is None:
        return

    comment = (message.text or "").strip()

    if len(comment) < 3:
        await message.reply("Коментар занадто короткий. Напишіть детальніше.")
        return

    pending_done_comments.pop(key, None)
    ticket = complete_ticket(db, ticket_id, comment)

    if ticket is None:
        await message.reply("Тікет не знайдено.")
        return

    await update_group_ticket_message(bot, ticket)
    await bot.send_message(ticket.client.telegram_id, client_ticket_done_text(ticket))
    await message.reply(f"Тікет #{ticket.id} закрито, клієнту надіслано коментар.")


async def main() -> None:
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN is required in .env")

    if not settings.tech_group_id:
        raise RuntimeError("TECH_GROUP_ID is required in .env")

    bot = Bot(settings.bot_token)
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher.update.middleware(DbSessionMiddleware())
    dispatcher.include_router(router)

    logger.info("Bot polling started. Tech group id: %s", settings.tech_group_id)

    try:
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()
        logger.info("Bot polling stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception:
        logger.exception("Bot stopped because of an error.")
        raise