import logging

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject, User as TgUser
from sqlalchemy.ext.asyncio import async_sessionmaker

from ....database.models import User

logger = logging.getLogger(__name__)

class UpdateUserMiddleware(BaseMiddleware):
    def __init__(self, sessionmaker):
        self.sessionmaker = sessionmaker

    async def __call__(self, handler, event: TelegramObject, data: dict):
        tg_user: TgUser | None = data.get("event_from_user")

        if tg_user:
            try:
                async with self.sessionmaker() as session:
                    user = await session.get(User, tg_user.id)

                    if user:
                        changed = (
                            user.username != tg_user.username
                            or user.name != tg_user.full_name)

                        if changed:
                            logger.debug(
                                "Обновление данных пользователя (%s)", user.id
                            )

                            user.username = tg_user.username
                            user.name = tg_user.full_name
                            await session.commit()

            except Exception:
                logger.exception(
                    "Не удалось обновить данные пользователя (%s)",
                    getattr(tg_user, "id", "-"),
                )

        return await handler(event, data)
