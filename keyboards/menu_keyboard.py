from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text='Посмотреть инициативы')],
            [KeyboardButton(text='Оставить предложение'), KeyboardButton(text='Пройти опрос')],
            [KeyboardButton(text='Изменить район'), KeyboardButton(text='Помощь')],
            [KeyboardButton(text='Nudge-механизмы'), KeyboardButton(text='Мини-анкета')],
            [KeyboardButton(text='Мой поведенческий профиль'), KeyboardButton(text='Мой индекс')],
            [KeyboardButton(text='Отчёт района')],
        ],
        resize_keyboard=True,
        input_field_placeholder='Выберите действие',
    )
