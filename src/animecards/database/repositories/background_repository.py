from sqlalchemy import select

from ..models import Background, UserBackground

from .base import Repository


class BackgroundRepository(Repository):
    model = Background

    async def find_by_id(self, background_id: int) -> Background | None:
        items = await self.filter(self.model.id == background_id)
        return items[0] if items else None

    async def find_by_name(self, name: str) -> Background | None:
        items = await self.filter(self.model.name == name)
        return items[0] if items else None

    async def create_background(self, name: str, image: str) -> Background:
        background = self.model(name=name, image=image)
        self.session.add(background)
        await self.session.flush()
        return background


class UserBackgroundRepository(Repository):
    model = UserBackground

    async def find_by_user(self, user_id: int) -> list[UserBackground]:
        return await self.filter(self.model.user_id == user_id)

    async def find_user_background(
        self, user_id: int, background_id: int
    ) -> UserBackground | None:
        stmt = select(self.model).where(
            self.model.user_id == user_id,
            self.model.background_id == background_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def grant_background(
        self, user_id: int, background_id: int
    ) -> UserBackground:
        exists = await self.find_user_background(user_id, background_id)

        if exists is not None:
            return exists

        entry = self.model(user_id=user_id, background_id=background_id)
        self.session.add(entry)
        await self.session.flush()
        return entry
