from __future__ import annotations

from datetime import datetime, timezone

from database.connection import get_supabase
from database.queries import first, rows, run_db
from services.analytics_service import log_event


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec='seconds')


def _response_seconds(shown_at: str | None) -> int | None:
    if not shown_at:
        return None
    try:
        shown = datetime.fromisoformat(str(shown_at).replace('Z', '+00:00')).replace(tzinfo=None)
        return max(0, int((datetime.utcnow() - shown).total_seconds()))
    except Exception:
        return None


async def create_nudge_exposure(
    user_id: int,
    nudge_type: str,
    screen: str,
    experiment_group: str = 'control',
    initiative_id: int | None = None,
    metadata: dict | None = None,
) -> int | None:
    payload = {
        'user_id': user_id,
        'initiative_id': initiative_id,
        'nudge_type': nudge_type,
        'experiment_group': experiment_group,
        'screen': screen,
        'metadata': metadata or {},
    }

    def op():
        return get_supabase().table('nudge_exposures').insert(payload).execute()

    exposure = first(await run_db(op))
    exposure_id = exposure.get('exposure_id') if exposure else None
    await log_event(
        user_id,
        'nudge_shown',
        initiative_id=initiative_id,
        metadata={
            'exposure_id': exposure_id,
            'nudge_type': nudge_type,
            'screen': screen,
            'experiment_group': experiment_group,
        },
    )
    return exposure_id


async def _latest_open_exposure(user_id: int, initiative_id: int | None = None, nudge_type: str | None = None) -> dict | None:
    def op():
        query = (
            get_supabase()
            .table('nudge_exposures')
            .select('*')
            .eq('user_id', user_id)
            .is_('clicked_at', 'null')
            .is_('skipped_at', 'null')
            .order('shown_at', desc=True)
            .limit(1)
        )
        if initiative_id is not None:
            query = query.eq('initiative_id', initiative_id)
        if nudge_type:
            query = query.eq('nudge_type', nudge_type)
        return query.execute()

    return first(await run_db(op))


async def mark_nudge_clicked(
    user_id: int,
    response_action: str,
    initiative_id: int | None = None,
    nudge_type: str | None = None,
) -> None:
    exposure = await _latest_open_exposure(user_id, initiative_id=initiative_id, nudge_type=nudge_type)
    if exposure:
        seconds = _response_seconds(exposure.get('shown_at'))
        payload = {
            'clicked_at': _now_iso(),
            'response_action': response_action,
            'response_time_seconds': seconds,
        }

        def op():
            return (
                get_supabase()
                .table('nudge_exposures')
                .update(payload)
                .eq('exposure_id', exposure['exposure_id'])
                .execute()
            )

        await run_db(op)

    await log_event(
        user_id,
        'nudge_action_clicked',
        initiative_id=initiative_id,
        metadata={'nudge_type': nudge_type, 'response_action': response_action, 'exposure_id': exposure.get('exposure_id') if exposure else None},
    )


async def mark_nudge_skipped(
    user_id: int,
    initiative_id: int | None = None,
    nudge_type: str | None = None,
) -> None:
    exposure = await _latest_open_exposure(user_id, initiative_id=initiative_id, nudge_type=nudge_type)
    if exposure:
        seconds = _response_seconds(exposure.get('shown_at'))
        payload = {
            'skipped_at': _now_iso(),
            'response_action': 'skipped',
            'response_time_seconds': seconds,
        }

        def op():
            return (
                get_supabase()
                .table('nudge_exposures')
                .update(payload)
                .eq('exposure_id', exposure['exposure_id'])
                .execute()
            )

        await run_db(op)

    await log_event(
        user_id,
        'nudge_skipped',
        initiative_id=initiative_id,
        metadata={'nudge_type': nudge_type, 'exposure_id': exposure.get('exposure_id') if exposure else None},
    )


async def nudge_exposure_rows(limit: int = 5000) -> list[dict]:
    def op():
        return get_supabase().table('nudge_exposures').select('*').order('shown_at', desc=True).limit(limit).execute()

    return rows(await run_db(op, default=[]))


async def nudge_report_data() -> dict:
    data = await nudge_exposure_rows(limit=10000)
    total = len(data)
    clicked = sum(1 for row in data if row.get('clicked_at'))
    skipped = sum(1 for row in data if row.get('skipped_at'))

    by_type: dict[str, dict[str, int]] = {}
    by_group: dict[str, dict[str, int]] = {}
    for row in data:
        for key_name, container in [('nudge_type', by_type), ('experiment_group', by_group)]:
            key = row.get(key_name) or 'unknown'
            container.setdefault(key, {'shown': 0, 'clicked': 0, 'skipped': 0})
            container[key]['shown'] += 1
            if row.get('clicked_at'):
                container[key]['clicked'] += 1
            if row.get('skipped_at'):
                container[key]['skipped'] += 1

    return {
        'total': total,
        'clicked': clicked,
        'skipped': skipped,
        'response_rate': round(clicked / total * 100, 2) if total else 0,
        'skip_rate': round(skipped / total * 100, 2) if total else 0,
        'by_type': by_type,
        'by_group': by_group,
    }
