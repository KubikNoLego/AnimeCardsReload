from sqlalchemy import select, update

from animecards.schemas.titles import TitleBuffs

from ..models import Title, UserTitle
from .base import Repository


class TitleRepository(Repository):
    model = Title

    async def find_by_id(self, title_id: int) -> Title | None:
        titles = await self.filter(self.model.id == title_id)
        return titles[0] if titles else None

    async def find_droppable(self) -> list[Title]:
        return await self.filter(self.model.droppable == True)

    async def find_by_rarity(self, rarity_id: int) -> list[Title]:
        return await self.filter(self.model.rarity_id == rarity_id)

    async def create_title(
        self,
        title: str,
        buffs: TitleBuffs,
        rarity_id: int,
        droppable: bool = True,
    ) -> Title:
        item = self.model(
            title=title,
            buffs=buffs,
            rarity_id=rarity_id,
            droppable=droppable,
        )
        self.session.add(item)
        await self.session.flush()
        return item

    async def set_droppable(self, title_id: int, droppable: bool) -> bool:
        stmt = (
            update(self.model)
            .where(self.model.id == title_id)
            .values(droppable=droppable)
            .returning(self.model.droppable)
        )
        result = await self.session.execute(stmt)
        current = result.scalar_one_or_none()

        if current is None:
            raise LookupError(f"Титул с id={title_id} не найден")

        return current


class UserTitleRepository(Repository):
    model = UserTitle

    async def find_by_user(self, user_id: int) -> list[UserTitle]:
        return await self.filter(self.model.user_id == user_id)

    async def find_user_title(self, user_id: int, title_id: int) -> UserTitle | None:
        stmt = select(self.model).where(
            self.model.user_id == user_id,
            self.model.title_id == title_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def grant_title(self, user_id: int, title_id: int) -> UserTitle | None:
        exists = await self.find_user_title(user_id, title_id)

        if exists is not None:
            return None

        entry = self.model(user_id=user_id, title_id=title_id)
        self.session.add(entry)
        await self.session.flush()
        return entry
