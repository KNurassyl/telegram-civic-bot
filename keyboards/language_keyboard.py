from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def language_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text='Русский', callback_data='lang:ru')
    builder.button(text='Қазақша', callback_data='lang:kz')
    builder.adjust(2)
    return builder.as_markup()
