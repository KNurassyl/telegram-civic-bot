import logging
from typing import Any

from database.connection import get_supabase
from database.queries import run_db

logger = logging.getLogger(__name__)


async def log_event(
    user_id: int | None,
    event_type: str,
    initiative_id: int | None = None,
    nudge_id: int | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    if user_id is None:
        return

    payload = {
        'user_id': user_id,
        'event_type': event_type,
        'initiative_id': initiative_id,
        'nudge_id': nudge_id,
        'metadata': metadata or {},
    }

    def op():
        return get_supabase().table('user_events').insert(payload).execute()

    await run_db(op)
    logger.info('event_logged user_id=%s event_type=%s', user_id, event_type)
