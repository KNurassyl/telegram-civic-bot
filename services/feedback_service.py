from database.connection import get_supabase
from database.queries import first, rows, run_db
from keyboards.category_keyboard import category_id_by_name
from services.openai_service import categorize_feedback_ai
from services.rule_based_service import categorize_feedback_rule_based


async def analyze_feedback_text(text: str) -> dict:
    rule_category = categorize_feedback_rule_based(text)
    if rule_category:
        return {
            'rule_category': rule_category,
            'ai_summary': '',
            'ai_tone': 'neutral',
            'used_ai': False,
            'category_id': category_id_by_name(rule_category),
        }

    ai = await categorize_feedback_ai(text)
    category = ai.get('category', 'Другое')
    return {
        'rule_category': category,
        'ai_summary': ai.get('summary', ''),
        'ai_tone': ai.get('tone', 'neutral'),
        'used_ai': bool(ai.get('used_ai')),
        'category_id': category_id_by_name(category),
    }


async def create_feedback(
    user_id: int,
    district_id: int | None,
    category_id: int | None,
    feedback_text: str,
    initiative_id: int | None = None,
) -> dict | None:
    analysis = await analyze_feedback_text(feedback_text)
    final_category_id = category_id or analysis.get('category_id')
    payload = {
        'user_id': user_id,
        'initiative_id': initiative_id,
        'district_id': district_id,
        'category_id': final_category_id,
        'feedback_text': feedback_text,
        'rule_category': analysis.get('rule_category'),
        'ai_summary': analysis.get('ai_summary'),
        'ai_tone': analysis.get('ai_tone'),
        'used_ai': analysis.get('used_ai', False),
        'status': 'new',
    }

    def op():
        return get_supabase().table('feedback').insert(payload).execute()

    return first(await run_db(op))


async def list_recent_feedback(limit: int = 10) -> list[dict]:
    def op():
        return (
            get_supabase()
            .table('feedback')
            .select('feedback_id, feedback_text, rule_category, status, created_at, users(username, telegram_id), districts(name_ru)')
            .order('created_at', desc=True)
            .limit(limit)
            .execute()
        )

    return rows(await run_db(op, default=[]))
