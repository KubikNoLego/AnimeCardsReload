from sqlalchemy import select, update

from ..models import Verse

from .base import Repository


class VerseRepository(Repository):
    model = Verse

    async def find_by_id(self, verse_id: int) -> Verse | None:
        verses = await self.filter(self.model.id == verse_id)
        return verses[0] if verses else None

    async def find_by_name(self, name: str) -> Verse | None:
        verses = await self.filter(self.model.name == name)
        return verses[0] if verses else None

    async def find_daily(self) -> Verse | None:
        verse = await self.filter(self.model.daily == True)
        return verse[0] if verse else None

    async def list_all(self) -> list[Verse]:
        stmt = select(self.model).order_by(self.model.id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create_verse(self, name: str, daily: bool = False) -> Verse:
        verse = self.model(name=name, daily=daily)
        self.session.add(verse)
        await self.session.flush()
        return verse

    async def set_daily(self, verse_id: int, daily: bool) -> bool:
        stmt = (
            update(self.model)
            .where(self.model.id == verse_id)
            .values(daily=daily)
            .returning(self.model.daily)
        )
        result = await self.session.execute(stmt)
        current = result.scalar_one_or_none()

        if current is None:
            raise LookupError(f"Вселенная с id={verse_id} не найдена")

        return current
