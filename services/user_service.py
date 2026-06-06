from database.connection import get_supabase
from database.queries import first, run_db
from services.experiment_service import assign_experiment_group


async def upsert_user(telegram_id: int, username: str | None = None) -> dict | None:
    payload = {
        'telegram_id': telegram_id,
        'username': username,
        'last_active_at': 'now()',
    }

    def op():
        # Supabase will update username and last_active_at if telegram_id already exists.
        return (
            get_supabase()
            .table('users')
            .upsert(payload, on_conflict='telegram_id')
            .execute()
        )

    response = await run_db(op)
    user = first(response)
    if user:
        await assign_experiment_group(user)
        return user
    user = await get_user_by_telegram_id(telegram_id)
    if user:
        await assign_experiment_group(user)
    return user


async def get_user_by_telegram_id(telegram_id: int) -> dict | None:
    def op():
        return get_supabase().table('users').select('*').eq('telegram_id', telegram_id).limit(1).execute()

    return first(await run_db(op))


async def require_user(telegram_id: int, username: str | None = None) -> dict | None:
    user = await get_user_by_telegram_id(telegram_id)
    if user:
        await assign_experiment_group(user)
        return user
    return await upsert_user(telegram_id, username)


async def update_language(user_id: int, language: str) -> None:
    def op():
        return get_supabase().table('users').update({'language': language}).eq('user_id', user_id).execute()

    await run_db(op)


async def update_district(user_id: int, district_id: int) -> None:
    def op():
        return get_supabase().table('users').update({'district_id': district_id}).eq('user_id', user_id).execute()

    await run_db(op)
