import asyncio
import logging
import math
import time
from collections import defaultdict
from collections.abc import Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from ..messages import throttling

logger = logging.getLogger(__name__)


class ThrottlingMiddleware(BaseMiddleware):
    def __init__(
        self,
        delay: float = 5.0,
        callback_prefixes: tuple[str, ...] = (),
    ):
        self.delay = delay
        self.callback_prefixes = callback_prefixes

        self.last_time: dict[tuple[int, str], float] = defaultdict(float)
        self.notification_lock: set[tuple[int, str]] = set()

    async def __call__(
        self,
        handler: Callable,
        event: TelegramObject,
        data: dict,
    ):
        if isinstance(event, Message):
            user_id = event.from_user.id if event.from_user else None
            event_type = "message"

        elif isinstance(event, CallbackQuery):
            user_id = event.from_user.id
            callback_data = event.data or ""

            if not any(
                callback_data.startswith(prefix) for prefix in self.callback_prefixes
            ):
                return await handler(event, data)

            event_type = "callback"

        else:
            return await handler(event, data)

        if user_id is None:
            return await handler(event, data)

        key = (user_id, event_type)
        current_time = time.monotonic()

        elapsed = current_time - self.last_time[key]

        if elapsed < self.delay:
            remaining = math.ceil(self.delay - elapsed)

            logger.debug(
                "Троттлинг: user=%s type=%s remaining=%s",
                user_id,
                event_type,
                remaining,
            )

            if isinstance(event, CallbackQuery):
                await event.answer("Не так быстро! Попробуйте позже.")

            elif key not in self.notification_lock:
                self.notification_lock.add(key)

                try:
                    notify = await event.answer(
                        throttling.WAIT.format(seconds=remaining)
                    )

                    await asyncio.sleep(remaining)

                    try:
                        await notify.delete()
                    # Telegram мог удалить это уведомление самостоятельно.
                    except Exception as exc:  # noqa: BLE001
                        logger.debug(
                            "Не удалось удалить уведомление: user=%s error=%s",
                            user_id,
                            exc,
                        )

                finally:
                    self.notification_lock.discard(key)

            return

        self.last_time[key] = current_time

        return await handler(event, data)
