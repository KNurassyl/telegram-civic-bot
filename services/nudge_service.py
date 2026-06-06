from database.connection import get_supabase
from database.queries import first, run_db
from services.analytics_service import log_event
from services.openai_service import generate_nudge_ai

FALLBACK_NUDGES = {
    'intro': 'Этот бот помогает узнать о городских инициативах Алматы и оставить свое мнение.',
    'personalization': 'Вы выбрали район. Теперь бот покажет инициативы, которые относятся именно к вашей городской среде.',
    'simplification': 'Участие займет меньше минуты. Вы можете поддержать инициативу или оставить мнение.',
    'feedback': 'Спасибо! Ваше предложение сохранено.',
    'reminder': 'До завершения голосования осталось немного времени. Вы можете поддержать инициативу или пропустить это сообщение.',
    'social_norm': 'Жители района уже оставляют предложения. Вы тоже можете добавить идею, если хотите.',
}


async def get_nudge(nudge_type: str, language: str = 'ru', user_id: int | None = None, use_ai: bool = False, context: dict | None = None) -> tuple[str, int | None]:
    def op():
        return (
            get_supabase()
            .table('nudge_messages')
            .select('*')
            .eq('type', nudge_type)
            .eq('is_active', True)
            .limit(1)
            .execute()
        )

    row = first(await run_db(op))
    text = FALLBACK_NUDGES.get(nudge_type, '')
    nudge_id = None
    if row:
        nudge_id = row.get('nudge_id')
        text = row.get('text_kz') if language == 'kz' and row.get('text_kz') else row.get('text_ru', text)

    # AI can improve wording, but templates remain the base/fallback.
    if use_ai:
        ai = await generate_nudge_ai(nudge_type, context or {'base_text': text})
        if ai.get('used_ai') and ai.get('text'):
            text = ai['text']
            await log_event(user_id, 'openai_used', metadata={'task': 'generate_nudge', 'type': nudge_type})
        elif ai.get('error'):
            await log_event(user_id, 'openai_error', metadata={'task': 'generate_nudge', 'error': ai.get('error')})

    await log_event(user_id, 'nudge_sent', nudge_id=nudge_id, metadata={'type': nudge_type})
    return text, nudge_id
