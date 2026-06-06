import asyncio
import logging
from typing import Callable, TypeVar, Any

import httpcore
import httpx
from postgrest.exceptions import APIError

logger = logging.getLogger(__name__)

T = TypeVar("T")
_NO_DEFAULT = object()


def rows(response):
    """
    Возвращает список строк из ответа Supabase.
    """
    if response is None:
        return []

    data = getattr(response, "data", None)

    if data is None:
        return []

    return data


def first(response):
    """
    Возвращает первую строку из ответа Supabase.
    Если данных нет — возвращает None.
    """
    data = rows(response)

    if not data:
        return None

    return data[0]


async def run_db(
    operation: Callable[[], T],
    retries: int = 3,
    delay: float = 0.7,
    default: Any = _NO_DEFAULT,
) -> T:
    """
    Безопасный запуск синхронных Supabase/PostgREST операций в отдельном потоке.

    Поддерживает:
    - retry при временной сетевой ошибке Server disconnected;
    - default=... для мест, где при ошибке нужно вернуть пустой список/значение;
    - функции rows() и first() для старых сервисов.
    """

    last_error = None

    for attempt in range(1, retries + 1):
        try:
            return await asyncio.to_thread(operation)

        except (
            httpx.RemoteProtocolError,
            httpx.ConnectError,
            httpx.ReadTimeout,
            httpx.WriteTimeout,
            httpcore.RemoteProtocolError,
        ) as e:
            last_error = e

            logger.warning(
                "Temporary database/network error. attempt=%s/%s error=%s",
                attempt,
                retries,
                e,
            )

            if attempt < retries:
                await asyncio.sleep(delay * attempt)
                continue

        except APIError as e:
            logger.error("Supabase API error: %s", e, exc_info=True)

            if default is not _NO_DEFAULT:
                return default

            raise

        except Exception as e:
            logger.error("Database operation failed: %s", e, exc_info=True)

            if default is not _NO_DEFAULT:
                return default

            raise

    logger.error("Database operation failed after retries: %s", last_error, exc_info=True)

    if default is not _NO_DEFAULT:
        return default

    raise last_error