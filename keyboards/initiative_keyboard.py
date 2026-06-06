from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


def initiatives_list_keyboard(initiatives: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in initiatives:
        title = item.get('title', 'Инициатива')
        initiative_id = item.get('initiative_id')
        builder.button(text=title[:60], callback_data=f'initiative:{initiative_id}')
    builder.button(text='Главное меню', callback_data='main_menu')
    builder.adjust(1)
    return builder.as_markup()


def initiative_card_keyboard(initiative_id: int, nudge_type: str = 'adaptive') -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text='✅ Поддержать за 1 минуту', callback_data=f'support:{initiative_id}')
    builder.button(text='💬 Оставить мнение', callback_data=f'feedback_initiative:{initiative_id}')
    builder.button(text='ℹ️ Почему это важно?', callback_data=f'why_important:{initiative_id}')
    builder.button(text='🧠 Почему эта подсказка?', callback_data=f'explain_nudge:{initiative_id}:{nudge_type}')
    builder.button(text='🛡 Этичность подсказки', callback_data=f'ethical_nudge:{initiative_id}:{nudge_type}')
    builder.button(text='📊 Мой индекс', callback_data='readiness_score')
    builder.button(text='⏰ Напомнить позже', callback_data=f'plan_reminder:{initiative_id}')
    builder.button(text='⏭ Пропустить', callback_data=f'nudge_skip:{initiative_id}')
    builder.button(text='⬅️ Назад к списку', callback_data='initiatives_back')
    builder.button(text='🏠 Главное меню', callback_data='main_menu')
    builder.adjust(1)
    return builder.as_markup()


def official_vote_keyboard(url: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text='Перейти к голосованию', url=url)
    builder.button(text='Главное меню', callback_data='main_menu')
    builder.adjust(1)
    return builder.as_markup()
