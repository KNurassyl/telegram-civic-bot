from config import get_settings
from database.connection import get_supabase
from database.queries import rows, run_db


def is_admin(telegram_id: int) -> bool:
    return telegram_id in get_settings().admins


async def get_stats() -> dict:
    def op_events():
        return get_supabase().table('user_events').select('event_type').execute()

    def op_users():
        return get_supabase().table('users').select('user_id').execute()

    def op_feedback():
        return get_supabase().table('feedback').select('feedback_id').execute()

    events = rows(await run_db(op_events, default=[]))
    users = rows(await run_db(op_users, default=[]))
    feedback = rows(await run_db(op_feedback, default=[]))

    total_events = len(events)
    counts: dict[str, int] = {}
    for event in events:
        event_type = event.get('event_type')
        counts[event_type] = counts.get(event_type, 0) + 1

    def rate(numerator: int, denominator: int) -> float:
        return round(numerator / denominator * 100, 2) if denominator else 0.0

    return {
        'users': len(users),
        'feedback': len(feedback),
        'events': total_events,
        'counts': counts,
        'completion_rate': rate(counts.get('district_selected', 0), counts.get('bot_started', 0)),
        'initiative_view_rate': rate(counts.get('initiative_viewed', 0), counts.get('initiatives_list_viewed', 0)),
        'feedback_submission_rate': rate(counts.get('feedback_submitted', 0), counts.get('feedback_started', 0)),
        'unknown_intent_rate': rate(counts.get('unknown_intent', 0), total_events),
        'openai_usage_rate': rate(counts.get('openai_used', 0), total_events),
        'fallback_usage_rate': rate(counts.get('fallback_used', 0), total_events),
    }
