import logging

from ..models import User

from .base import Repository

logger = logging.getLogger(__name__)

class UserRepository(Repository):
    model = User

    async def find_by_id(self, user_id: int) -> User | None:
        logger.debug("Поиск пользователя по id=%s", user_id)
        users = await self.filter(self.model.id == user_id)
        return users[0] if users else None

