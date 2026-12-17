from ..models import User
from .base import Repository


class UserRepository(Repository):
    model = User

    async def find_by_id(self, user_id: int) -> User | None:
        users = await self.filter(self.model.id == user_id)
        return users[0] if users else None
