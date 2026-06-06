from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


DISTRICTS = [
    (1, 'Алмалинский'),
    (2, 'Алатауский'),
    (3, 'Ауэзовский'),
    (4, 'Бостандыкский'),
    (5, 'Жетысуский'),
    (6, 'Медеуский'),
    (7, 'Наурызбайский'),
    (8, 'Турксибский'),
]


def district_keyboard(prefix: str = 'district') -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for district_id, name in DISTRICTS:
        builder.button(text=name, callback_data=f'{prefix}:{district_id}')
    builder.adjust(1)
    return builder.as_markup()
