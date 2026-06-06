from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def yes_no_keyboard(prefix: str = 'yes_no') -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text='Да', callback_data=f'{prefix}:yes')
    builder.button(text='Нет', callback_data=f'{prefix}:no')
    builder.adjust(2)
    return builder.as_markup()


def main_menu_inline_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text='Главное меню', callback_data='main_menu')
    return builder.as_markup()
