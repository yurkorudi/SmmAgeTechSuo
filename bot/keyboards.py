from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)


CREATE_TICKET_BUTTON = "Створити тікет"
CHANGE_SITE_BUTTON = "Змінити сайт"
SKIP_PHOTO_BUTTON = "Пропустити фото"

TICKET_CATEGORIES = {
    "Лендінг: будиночки": "landing_houses",
    "Лендінг: інше": "landing_other",
    "Кастомний веб-сайт": "custom_website",
    "Онлайн продажі": "online_sales",
}

TICKET_SUBCATEGORIES = {
    "Сайт не працює / проблема": "site_problem",
    "Зміни функціоналу": "feature_change",
    "Зміни дизайну": "design_change",
    "Інше питання": "other_issue",
}


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=CREATE_TICKET_BUTTON)],
            [KeyboardButton(text=CHANGE_SITE_BUTTON)],
        ],
        resize_keyboard=True,
        input_field_placeholder="Оберіть дію",
    )


def skip_photo_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=SKIP_PHOTO_BUTTON)]],
        resize_keyboard=True,
        input_field_placeholder="Надішліть фото або пропустіть",
    )


def category_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=label)] for label in TICKET_CATEGORIES],
        resize_keyboard=True,
        input_field_placeholder="Оберіть категорію",
    )


def subcategory_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=label)] for label in TICKET_SUBCATEGORIES],
        resize_keyboard=True,
        input_field_placeholder="Оберіть тип звернення",
    )


def ticket_keyboard(ticket_id: int, status: str) -> InlineKeyboardMarkup | None:
    buttons: list[list[InlineKeyboardButton]] = []

    if status == "new":
        buttons.append(
            [
                InlineKeyboardButton(
                    text="Взяти тікет",
                    callback_data=f"ticket:take:{ticket_id}",
                )
            ]
        )
    elif status == "in_progress":
        buttons.append(
            [
                InlineKeyboardButton(
                    text="Виконано",
                    callback_data=f"ticket:done:{ticket_id}",
                )
            ]
        )

    if not buttons:
        return None
    return InlineKeyboardMarkup(inline_keyboard=buttons)