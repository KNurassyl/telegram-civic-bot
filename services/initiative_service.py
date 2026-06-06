from database.connection import get_supabase
from database.queries import first, rows, run_db


async def get_active_initiatives_by_district(district_id: int | None) -> list[dict]:
    if not district_id:
        return []

    def op():
        return (
            get_supabase()
            .table('initiatives')
            .select('initiative_id,title,short_description,deadline,status,district_id,category_id')
            .eq('district_id', district_id)
            .in_('status', ['active', 'voting'])
            .order('deadline', desc=False)
            .execute()
        )

    return rows(await run_db(op, default=[]))


async def get_initiative(initiative_id: int) -> dict | None:
    def op():
        return (
            get_supabase()
            .table('initiatives')
            .select('*, districts(name_ru), categories(name_ru)')
            .eq('initiative_id', initiative_id)
            .limit(1)
            .execute()
        )

    return first(await run_db(op))


async def create_vote(user_id: int, initiative_id: int, vote_type: str) -> None:
    payload = {'user_id': user_id, 'initiative_id': initiative_id, 'vote_type': vote_type}

    def op():
        return (
            get_supabase()
            .table('votes')
            .upsert(payload, on_conflict='user_id,initiative_id,vote_type')
            .execute()
        )

    await run_db(op)


async def create_initiative(data: dict) -> dict | None:
    def op():
        return get_supabase().table('initiatives').insert(data).execute()

    return first(await run_db(op))
