from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


CATEGORIES = [
    (1, 'Благоустройство'),
    (2, 'Озеленение'),
    (3, 'Освещение'),
    (4, 'Транспорт'),
    (5, 'Детские площадки'),
    (6, 'Спортивные площадки'),
    (7, 'Санитария'),
    (8, 'Другое'),
]


def category_keyboard(prefix: str = 'category') -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for category_id, name in CATEGORIES:
        builder.button(text=name, callback_data=f'{prefix}:{category_id}')
    builder.adjust(1)
    return builder.as_markup()


def category_name_by_id(category_id: int | None) -> str:
    if not category_id:
        return 'Другое'
    return dict(CATEGORIES).get(category_id, 'Другое')


def category_id_by_name(name: str | None) -> int | None:
    if not name:
        return None
    normalized = name.strip().lower()
    for category_id, category_name in CATEGORIES:
        if category_name.lower() == normalized:
            return category_id
    return None
