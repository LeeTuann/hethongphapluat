import asyncio
import logging
import random
import time
from typing import Awaitable, Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")

_TRANSIENT_MARKERS: tuple[str, ...] = (
    "429",
    "resource_exhausted",
    "rate limit",
    "quota",
    "503",
    "unavailable",
    "deadline exceeded",
    "timed out",
    "timeout",
    "connection reset",
    "temporarily unavailable",
)


def is_transient_error(exc: Exception) -> bool:
    """Chỉ retry các lỗi tạm thời (429, 503, timeout, mất kết nối); không retry lỗi 400/401/403."""
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return True
    status_code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if status_code in {429, 500, 502, 503, 504}:
        return True
    msg = str(exc).lower()
    if any(code in msg for code in ("400 invalid", "401", "403", "permission_denied", "api_key_invalid")):
        return False
    return any(marker in msg for marker in _TRANSIENT_MARKERS)


def call_with_retry(
    fn: Callable[[], T],
    max_retries: int = 3,
    base_delay: float = 1.0,
    label: str = "external_api",
) -> T:
    last_exc: Exception | None = None
    attempts = max(1, max_retries + 1)
    for attempt in range(attempts):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            if attempt >= attempts - 1 or not is_transient_error(exc):
                raise
            delay = base_delay * (2**attempt) + random.uniform(0.0, 0.35)
            logger.warning(
                "Lỗi tạm thời ở %s (lần %d/%d): %s — thử lại sau %.2fs",
                label,
                attempt + 1,
                attempts,
                str(exc)[:160],
                delay,
            )
            time.sleep(delay)
    assert last_exc is not None
    raise last_exc


async def async_call_with_retry(
    fn: Callable[[], Awaitable[T]],
    max_retries: int = 3,
    base_delay: float = 1.0,
    label: str = "external_async_api",
) -> T:
    last_exc: Exception | None = None
    attempts = max(1, max_retries + 1)
    for attempt in range(attempts):
        try:
            return await fn()
        except Exception as exc:
            last_exc = exc
            if attempt >= attempts - 1 or not is_transient_error(exc):
                raise
            delay = base_delay * (2**attempt) + random.uniform(0.0, 0.35)
            logger.warning(
                "Lỗi tạm thời ở %s (lần %d/%d): %s — thử lại sau %.2fs",
                label,
                attempt + 1,
                attempts,
                str(exc)[:160],
                delay,
            )
            await asyncio.sleep(delay)
    assert last_exc is not None
    raise last_exc
