import asyncio
import logging

from aiogram import Bot, Dispatcher

from config import get_settings
from handlers import admin, district, feedback, initiatives, language, menu, nudge_demo, research, start, survey, text_router
from services.action_plan_service import run_action_plan_scheduler
from services.reminder_service import run_reminder_scheduler


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s | %(levelname)s | %(name)s | %(message)s',
    )

    settings = get_settings()
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()

    # Order matters: text_router must be the last fallback router.
    dp.include_router(start.router)
    dp.include_router(language.router)
    dp.include_router(district.router)
    dp.include_router(menu.router)
    dp.include_router(initiatives.router)
    dp.include_router(feedback.router)
    dp.include_router(survey.router)
    dp.include_router(admin.router)
    dp.include_router(nudge_demo.router)
    dp.include_router(research.router)
    dp.include_router(text_router.router)

    reminder_task = asyncio.create_task(run_reminder_scheduler(bot))
    action_plan_task = asyncio.create_task(run_action_plan_scheduler(bot))

    try:
        logging.info('Telegram Civic Bot started in long polling mode')
        await dp.start_polling(bot)
    finally:
        reminder_task.cancel()
        action_plan_task.cancel()
        await bot.session.close()


if __name__ == '__main__':
    asyncio.run(main())
