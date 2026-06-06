from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from .env.

    Security principle:
    - tokens and keys are never hardcoded;
    - user identifiers are not sent to OpenAI;
    - only the text that needs NLP processing is sent to OpenAI.
    """

    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    bot_token: str = Field(alias='BOT_TOKEN')
    supabase_url: str = Field(alias='SUPABASE_URL')
    supabase_key: str = Field(alias='SUPABASE_KEY')
    openai_api_key: str | None = Field(default=None, alias='OPENAI_API_KEY')
    openai_model: str = Field(default='gpt-4o-mini', alias='OPENAI_MODEL')
    admin_telegram_ids: str = Field(default='', alias='ADMIN_TELEGRAM_IDS')

    # Automatic nudge reminders.
    # These settings are safe defaults for MVP testing.
    reminders_enabled: bool = Field(default=False, alias='REMINDERS_ENABLED')
    reminder_check_interval_minutes: int = Field(default=60, alias='REMINDER_CHECK_INTERVAL_MINUTES')
    reminder_days_before: int = Field(default=3, alias='REMINDER_DAYS_BEFORE')
    reminder_max_per_run: int = Field(default=50, alias='REMINDER_MAX_PER_RUN')
    reminder_startup_delay_seconds: int = Field(default=10, alias='REMINDER_STARTUP_DELAY_SECONDS')

    @property
    def admins(self) -> List[int]:
        result: List[int] = []
        for item in self.admin_telegram_ids.split(','):
            item = item.strip()
            if item.isdigit():
                result.append(int(item))
        return result


@lru_cache
def get_settings() -> Settings:
    return Settings()
