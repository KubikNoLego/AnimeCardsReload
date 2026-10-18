from abc import ABC

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

class Repository(ABC):
    model = None

    def __init__(self, session: AsyncSession):
        self.session = session
        super().__init__()

    async def filter_by(self, **filters):

        stmt = select(self.model)

        for field, value in filters.items():
            stmt = stmt.where(getattr(self.model, field) == value)

        result = await self.session.execute(stmt)

        return result.scalars().all()

    async def filter(self, *conditions):

        stmt = select(self.model).where(*conditions)
        result = await self.session.execute(stmt)

        return result.scalars().all()



