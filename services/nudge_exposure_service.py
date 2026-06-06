from datetime import datetime, timezone

from database.connection import get_supabase
from database.queries import run_db


async def mark_latest_exposure_clicked(
    user_id: int,
    initiative_id: int | None = None,
    nudge_type: str | None = None,
    response_action: str = "action_clicked",
):
    """
    Находит последний показанный nudge пользователя,
    у которого еще нет clicked_at и skipped_at,
    и отмечает его как выполненное действие.
    """

    def select_op():
        query = (
            get_supabase()
            .table("nudge_exposures")
            .select("*")
            .eq("user_id", user_id)
            .is_("clicked_at", "null")
            .is_("skipped_at", "null")
            .order("shown_at", desc=True)
            .limit(1)
        )

        if initiative_id is not None:
            query = query.eq("initiative_id", initiative_id)

        if nudge_type is not None:
            query = query.eq("nudge_type", nudge_type)

        return query.execute()

    response = await run_db(select_op)
    data = response.data or []

    if not data:
        return None

    exposure = data[0]
    exposure_id = exposure["exposure_id"]
    shown_at = exposure.get("shown_at")

    response_time_seconds = None

    if shown_at:
        try:
            shown_dt = datetime.fromisoformat(str(shown_at).replace("Z", "+00:00"))
            now_dt = datetime.now(timezone.utc)
            response_time_seconds = int((now_dt - shown_dt).total_seconds())
        except Exception:
            response_time_seconds = None

    payload = {
        "clicked_at": datetime.now(timezone.utc).isoformat(),
        "response_action": response_action,
        "response_time_seconds": response_time_seconds,
    }

    def update_op():
        return (
            get_supabase()
            .table("nudge_exposures")
            .update(payload)
            .eq("exposure_id", exposure_id)
            .execute()
        )

    updated = await run_db(update_op)
    return updated.data