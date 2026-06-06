from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message

from database.connection import get_supabase
from database.queries import run_db
from keyboards.initiative_keyboard import (
    initiative_card_keyboard,
    initiatives_list_keyboard,
    official_vote_keyboard,
)
from keyboards.menu_keyboard import main_menu_keyboard
from services.action_plan_service import action_plan_keyboard, create_action_plan
from services.adaptive_nudge_engine import format_explainable_nudge, select_adaptive_nudge
from services.analytics_service import log_event
from services.civic_readiness_service import compute_and_save_readiness, format_readiness_report
from services.ethical_nudge_service import format_ethical_check, run_and_save_ethical_check
from services.experiment_service import assign_experiment_group, update_behavior_segment
from services.initiative_service import (
    create_vote,
    get_active_initiatives_by_district,
    get_initiative,
)
from services.nudge_tracking_service import (
    create_nudge_exposure,
    mark_nudge_clicked,
    mark_nudge_skipped,
)
from services.user_service import require_user

router = Router()
logger = logging.getLogger(__name__)


def run_background(coro):
    """
    Запускает тяжёлую исследовательскую аналитику в фоне,
    чтобы пользователь не ждал сохранения всех nudge-метрик.
    """

    task = asyncio.create_task(coro)

    def done_callback(t):
        try:
            t.result()
        except Exception as e:
            logger.exception("Background task failed: %s", e)

    task.add_done_callback(done_callback)
    return task


async def show_initiatives(message_or_callback, telegram_id: int, username: str | None) -> None:
    user = await require_user(telegram_id, username)

    if not user:
        await message_or_callback.answer("Не удалось найти пользователя. Попробуйте /start.")
        return

    if not user.get("district_id"):
        await message_or_callback.answer("Сначала выберите район через /start или “Изменить район”.")
        return

    initiatives = await get_active_initiatives_by_district(user.get("district_id"))
    await log_event(user["user_id"], "initiatives_list_viewed")

    if not initiatives:
        await message_or_callback.answer(
            "Сейчас в выбранном районе нет активных инициатив. Вы можете оставить свое предложение.",
            reply_markup=main_menu_keyboard(),
        )
        return

    await message_or_callback.answer(
        "Активные инициативы в вашем районе:",
        reply_markup=initiatives_list_keyboard(initiatives),
    )


async def count_initiative_actions(initiative_id: int) -> int:
    def votes_op():
        return (
            get_supabase()
            .table("votes")
            .select("vote_id", count="exact")
            .eq("initiative_id", initiative_id)
            .execute()
        )

    def feedback_op():
        return (
            get_supabase()
            .table("feedback")
            .select("feedback_id", count="exact")
            .eq("initiative_id", initiative_id)
            .execute()
        )

    votes_response, feedback_response = await asyncio.gather(
        run_db(votes_op),
        run_db(feedback_op),
    )

    votes_count = int(getattr(votes_response, "count", 0) or 0)
    feedback_count = int(getattr(feedback_response, "count", 0) or 0)

    return votes_count + feedback_count


async def count_district_category_feedback(district_id: int | None, category_id: int | None) -> int:
    if not district_id or not category_id:
        return 0

    def op():
        return (
            get_supabase()
            .table("feedback")
            .select("feedback_id", count="exact")
            .eq("district_id", district_id)
            .eq("category_id", category_id)
            .execute()
        )

    response = await run_db(op)
    return int(getattr(response, "count", 0) or 0)


def build_deadline_text(deadline_value: str | None) -> str:
    if not deadline_value:
        return "не указан"

    try:
        deadline_date = datetime.strptime(str(deadline_value), "%Y-%m-%d").date()
        days_left = (deadline_date - date.today()).days
    except ValueError:
        return str(deadline_value)

    if days_left < 0:
        return f"{deadline_value} — срок завершён"

    if days_left == 0:
        return f"{deadline_value} — завершается сегодня"

    return f"{deadline_value} — осталось {days_left} дн."


async def build_nudge_context(user: dict, initiative: dict) -> dict:
    action_count, district_category_feedback = await asyncio.gather(
        count_initiative_actions(initiative["initiative_id"]),
        count_district_category_feedback(initiative.get("district_id"), initiative.get("category_id")),
    )

    return await select_adaptive_nudge(
        user=user,
        initiative=initiative,
        action_count=action_count,
        district_category_feedback=district_category_feedback,
    )


@router.message(F.text == "Посмотреть инициативы")
async def initiatives_from_menu(message: Message) -> None:
    await show_initiatives(message, message.from_user.id, message.from_user.username)


@router.callback_query(F.data == "initiatives_back")
async def initiatives_back(callback: CallbackQuery) -> None:
    await callback.answer("Открываю список...")
    await show_initiatives(callback.message, callback.from_user.id, callback.from_user.username)


@router.callback_query(F.data.startswith("initiative:"))
async def initiative_card(callback: CallbackQuery) -> None:
    await callback.answer("Открываю инициативу...")

    initiative_id = int(callback.data.split(":", 1)[1])

    user, initiative = await asyncio.gather(
        require_user(callback.from_user.id, callback.from_user.username),
        get_initiative(initiative_id),
    )

    if not user or not initiative:
        await callback.message.answer("Инициатива не найдена.")
        return

    district_name = (initiative.get("districts") or {}).get("name_ru", "Не указан")
    category_name = (initiative.get("categories") or {}).get("name_ru", "Не указана")
    deadline_text = build_deadline_text(initiative.get("deadline"))
    official_url = initiative.get("official_url") or "нет"

    readiness_score = user.get("civic_readiness_score") or 0

    quick_nudge_message = (
        "Можно начать с простого действия: открыть объяснение инициативы, "
        "поддержать её одним нажатием или пропустить шаг."
    )

    text = (
        f"<b>{initiative.get('title')}</b>\n\n"
        f"<b>Район:</b> {district_name}\n"
        f"<b>Категория:</b> {category_name}\n"
        f"<b>Срок участия:</b> {deadline_text}\n\n"
        f"{initiative.get('short_description')}\n\n"
        f"<b>Официальная ссылка:</b> {official_url}\n\n"
        f"<b>Ваш индекс готовности:</b> {readiness_score}/100\n\n"
        f"<b>Персональная подсказка:</b>\n{quick_nudge_message}\n\n"
        "Подробное объяснение подсказки и этическая проверка вынесены в отдельные кнопки."
    )

    await callback.message.answer(
        text,
        reply_markup=initiative_card_keyboard(initiative_id, "simplification"),
        parse_mode="HTML",
    )

    async def background_research_logic():
        experiment_group = await assign_experiment_group(user)
        segment, _ = await update_behavior_segment(user["user_id"])

        await log_event(
            user["user_id"],
            "initiative_viewed",
            initiative_id=initiative_id,
            metadata={
                "experiment_group": experiment_group,
                "segment": segment,
            },
        )

        nudge_context = await build_nudge_context(user, initiative)
        nudge_type = nudge_context["nudge_type"]
        nudge_message = nudge_context["message"]

        await create_nudge_exposure(
            user_id=user["user_id"],
            initiative_id=initiative_id,
            nudge_type=nudge_type,
            screen="initiative_card",
            experiment_group=experiment_group,
            metadata={
                "segment": nudge_context.get("segment"),
                "readiness_score": nudge_context.get("readiness", {}).get("score"),
                "reason": nudge_context.get("reason"),
            },
        )

        await run_and_save_ethical_check(
            user_id=user["user_id"],
            initiative_id=initiative_id,
            nudge_type=nudge_type,
            screen="initiative_card",
            message=nudge_message,
            has_skip_option=True,
            uses_real_data=nudge_context.get("uses_real_data", False),
        )

    run_background(background_research_logic())


@router.callback_query(F.data.startswith("explain_nudge:"))
async def explain_nudge(callback: CallbackQuery) -> None:
    await callback.answer("Готовлю объяснение...")

    _, initiative_id_text, _nudge_type = callback.data.split(":", 2)
    initiative_id = int(initiative_id_text)

    user, initiative = await asyncio.gather(
        require_user(callback.from_user.id, callback.from_user.username),
        get_initiative(initiative_id),
    )

    if not user or not initiative:
        await callback.message.answer("Инициатива не найдена.")
        return

    context = await build_nudge_context(user, initiative)

    await mark_nudge_clicked(
        user["user_id"],
        "explainable_nudge_opened",
        initiative_id=initiative_id,
        nudge_type=context["nudge_type"],
    )

    await callback.message.answer(
        format_explainable_nudge(context),
        parse_mode="HTML",
        reply_markup=initiative_card_keyboard(initiative_id, context["nudge_type"]),
    )


@router.callback_query(F.data.startswith("ethical_nudge:"))
async def ethical_nudge(callback: CallbackQuery) -> None:
    await callback.answer("Проверяю этичность...")

    _, initiative_id_text, _nudge_type = callback.data.split(":", 2)
    initiative_id = int(initiative_id_text)

    user, initiative = await asyncio.gather(
        require_user(callback.from_user.id, callback.from_user.username),
        get_initiative(initiative_id),
    )

    if not user or not initiative:
        await callback.message.answer("Инициатива не найдена.")
        return

    context = await build_nudge_context(user, initiative)

    check = await run_and_save_ethical_check(
        user_id=user["user_id"],
        initiative_id=initiative_id,
        nudge_type=context["nudge_type"],
        screen="ethical_check_screen",
        message=context["message"],
        has_skip_option=True,
        uses_real_data=context.get("uses_real_data", False),
    )

    await mark_nudge_clicked(
        user["user_id"],
        "ethical_check_opened",
        initiative_id=initiative_id,
        nudge_type=context["nudge_type"],
    )

    await callback.message.answer(
        format_ethical_check(check, context["nudge_type"]),
        parse_mode="HTML",
        reply_markup=initiative_card_keyboard(initiative_id, context["nudge_type"]),
    )


@router.callback_query(F.data == "readiness_score")
async def readiness_score_callback(callback: CallbackQuery) -> None:
    await callback.answer("Считаю индекс...")

    user = await require_user(callback.from_user.id, callback.from_user.username)

    if not user:
        await callback.message.answer("Не удалось найти пользователя. Попробуйте /start.")
        return

    result = await compute_and_save_readiness(user["user_id"])
    await callback.message.answer(format_readiness_report(result), parse_mode="HTML")


@router.callback_query(F.data.startswith("why_important:"))
async def why_important(callback: CallbackQuery) -> None:
    await callback.answer("Открываю объяснение...")

    initiative_id = int(callback.data.split(":", 1)[1])

    user, initiative = await asyncio.gather(
        require_user(callback.from_user.id, callback.from_user.username),
        get_initiative(initiative_id),
    )

    if not user or not initiative:
        await callback.message.answer("Инициатива не найдена.")
        return

    district_name = (initiative.get("districts") or {}).get("name_ru", "вашем районе")
    category_name = (initiative.get("categories") or {}).get("name_ru", "городская среда")
    related_feedback = await count_district_category_feedback(
        initiative.get("district_id"),
        initiative.get("category_id"),
    )

    await mark_nudge_clicked(
        user["user_id"],
        "why_important_clicked",
        initiative_id=initiative_id,
        nudge_type="information",
    )

    await callback.message.answer(
        "<b>Почему это важно именно для вашего района?</b>\n\n"
        f"Район: <b>{district_name}</b>\n"
        f"Категория: <b>{category_name}</b>\n"
        f"Похожих предложений в районе: <b>{related_feedback}</b>\n\n"
        "Это отдельный информационный экран. В основной карточке нет длинного объяснения nudge, "
        "чтобы не перегружать пользователя.",
        parse_mode="HTML",
        reply_markup=initiative_card_keyboard(initiative_id, "information"),
    )


@router.callback_query(F.data.startswith("support:"))
async def support_initiative(callback: CallbackQuery) -> None:
    await callback.answer("Фиксирую поддержку...")

    initiative_id = int(callback.data.split(":", 1)[1])

    user, initiative = await asyncio.gather(
        require_user(callback.from_user.id, callback.from_user.username),
        get_initiative(initiative_id),
    )

    if not user or not initiative:
        await callback.message.answer("Инициатива не найдена.")
        return

    processing_message = await callback.message.answer(
        "⏳ Поддержка фиксируется. Это может занять несколько секунд..."
    )

    async def save_support_logic():
        official_url = initiative.get("official_url")

        await mark_nudge_clicked(
            user["user_id"],
            "support_clicked",
            initiative_id=initiative_id,
        )

        if official_url:
            await create_vote(user["user_id"], initiative_id, "official_redirect")
            await log_event(user["user_id"], "official_redirect", initiative_id=initiative_id)

            await processing_message.edit_text(
                "Вы можете перейти к официальному голосованию:",
                reply_markup=official_vote_keyboard(official_url),
            )
            return

        await create_vote(user["user_id"], initiative_id, "support")
        await log_event(user["user_id"], "vote_support", initiative_id=initiative_id)

        action_count, readiness_result = await asyncio.gather(
            count_initiative_actions(initiative_id),
            compute_and_save_readiness(user["user_id"]),
        )

        await update_behavior_segment(user["user_id"])

        await processing_message.edit_text(
            "<b>Ваше действие зафиксировано.</b>\n\n"
            "+1 поддержка к инициативе\n"
            f"Всего действий по этой инициативе: <b>{action_count}</b>\n"
            f"Ваш индекс готовности теперь: <b>{readiness_result.get('score')}/100</b>\n\n"
            "Следующий необязательный шаг — оставить короткое мнение или вернуться в меню.",
            parse_mode="HTML",
        )

        await callback.message.answer(
            "Выберите дальнейшее действие:",
            reply_markup=main_menu_keyboard(),
        )

    run_background(save_support_logic())


@router.callback_query(F.data.startswith("plan_reminder:"))
async def plan_reminder(callback: CallbackQuery) -> None:
    await callback.answer("Открываю варианты...")

    initiative_id = int(callback.data.split(":", 1)[1])
    user = await require_user(callback.from_user.id, callback.from_user.username)

    if user:
        await mark_nudge_clicked(
            user["user_id"],
            "plan_reminder_opened",
            initiative_id=initiative_id,
            nudge_type="implementation_intention",
        )

    await callback.message.answer(
        "<b>Когда вам удобнее вернуться к инициативе?</b>\n\n"
        "Вы сами выбираете время. Это не автоматическое давление, а запланированное вами напоминание.",
        reply_markup=action_plan_keyboard(initiative_id),
        parse_mode="HTML",
    )


@router.callback_query(F.data.startswith("plan_time:"))
async def plan_time(callback: CallbackQuery) -> None:
    await callback.answer("Сохраняю выбор...")

    _, initiative_id_text, choice = callback.data.split(":", 2)
    initiative_id = int(initiative_id_text)

    user = await require_user(callback.from_user.id, callback.from_user.username)

    if not user:
        await callback.message.answer("Не удалось найти пользователя. Попробуйте /start.")
        return

    plan = await create_action_plan(user["user_id"], initiative_id, choice)

    if plan:
        await mark_nudge_clicked(
            user["user_id"],
            "implementation_intention_created",
            initiative_id=initiative_id,
            nudge_type="implementation_intention",
        )

        await callback.message.answer(
            "Готово. Бот напомнит вам вернуться к этой инициативе в выбранное время.",
            reply_markup=main_menu_keyboard(),
        )
    else:
        await mark_nudge_skipped(
            user["user_id"],
            initiative_id=initiative_id,
            nudge_type="implementation_intention",
        )

        await callback.message.answer(
            "Хорошо, напоминание не будет создано.",
            reply_markup=main_menu_keyboard(),
        )


@router.callback_query(F.data.startswith("nudge_skip:"))
async def skip_nudge_from_card(callback: CallbackQuery) -> None:
    await callback.answer("Пропущено")

    initiative_id = int(callback.data.split(":", 1)[1])
    user = await require_user(callback.from_user.id, callback.from_user.username)

    await callback.message.answer(
        "Хорошо, действие пропущено. Вы можете вернуться к инициативам позже. "
        "Свобода выбора сохранена.",
        reply_markup=main_menu_keyboard(),
    )

    async def background_skip_logic():
        if user:
            await mark_nudge_skipped(
                user["user_id"],
                initiative_id=initiative_id,
                nudge_type="initiative_card",
            )
            await update_behavior_segment(user["user_id"])
            await compute_and_save_readiness(user["user_id"])

    run_background(background_skip_logic())


@router.callback_query(F.data.startswith("reminder_skip:"))
async def skip_automatic_reminder(callback: CallbackQuery) -> None:
    await callback.answer("Напоминание пропущено")

    initiative_id = int(callback.data.split(":", 1)[1])
    user = await require_user(callback.from_user.id, callback.from_user.username)

    await callback.message.answer(
        "Хорошо, вы можете вернуться к инициативе позже.",
        reply_markup=main_menu_keyboard(),
    )

    async def background_reminder_skip_logic():
        if user:
            await mark_nudge_skipped(
                user["user_id"],
                initiative_id=initiative_id,
                nudge_type="reminder",
            )
            await log_event(
                user["user_id"],
                "automatic_reminder_skipped",
                initiative_id=initiative_id,
                metadata={"nudge_type": "reminder"},
            )
            await update_behavior_segment(user["user_id"])
            await compute_and_save_readiness(user["user_id"])

    run_background(background_reminder_skip_logic())