from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from animecards.backend.bot.models.pagination import (
    ItemState,
    TitleState,
    UserCardState,
)
from animecards.backend.services.abstract import Service
from animecards.database.models import (
    Card,
    Rarity,
    Title,
    UserCard,
    UserItem,
    UserTitle,
)


class InventoryService(Service):
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
    ) -> None:
        super().__init__(sessionmaker)

    async def count_user_cards(self, user_id: int, filters: UserCardState) -> int:
        stmt = (
            select(func.count())
            .select_from(UserCard)
            .join(Card, Card.id == UserCard.card_id)
            .where(UserCard.user_id == user_id)
        )
        if filters.rarity is not None:
            stmt = stmt.where(Card.rarity_id == filters.rarity)
        if filters.verse is not None:
            stmt = stmt.where(Card.verse_id == filters.verse)
        if filters.card_type is not None:
            stmt = stmt.where(Card.card_type == filters.card_type)
        if filters.shiny:
            stmt = stmt.where(UserCard.shiny.is_(True))

        async with self.session() as session:
            result = await session.execute(stmt)
            return result.scalar_one()

    async def get_user_cards(
        self, user_id: int, filters: UserCardState
    ) -> list[UserCard]:
        stmt = (
            select(UserCard)
            .join(Card, Card.id == UserCard.card_id)
            .options(
                selectinload(UserCard.card).selectinload(Card.verse),
                selectinload(UserCard.card).selectinload(Card.rarity),
            )
            .where(UserCard.user_id == user_id)
        )
        if filters.rarity is not None:
            stmt = stmt.where(Card.rarity_id == filters.rarity)
        if filters.verse is not None:
            stmt = stmt.where(Card.verse_id == filters.verse)
        if filters.card_type is not None:
            stmt = stmt.where(Card.card_type == filters.card_type)
        if filters.shiny:
            stmt = stmt.where(UserCard.shiny.is_(True))

        if filters.sort_by.value == "quantity":
            sort_column = UserCard.quantity
        else:
            sort_column = UserCard.obtained_at

        order = (
            sort_column.desc()
            if filters.sort_order.value == "desc"
            else sort_column.asc()
        )
        stmt = (
            stmt.order_by(order, UserCard.id)
            .offset(filters.offset)
            .limit(filters.per_page)
        )
        async with self.session() as session:
            result = await session.execute(stmt)
            return list(result.scalars().all())

    async def count_user_items(self, user_id: int, filters: ItemState) -> int:
        stmt = (
            select(func.count())
            .select_from(UserItem)
            .where(UserItem.user_id == user_id, UserItem.amount > 0)
        )
        async with self.session() as session:
            result = await session.execute(stmt)
            return result.scalar_one()

    async def get_user_items(self, user_id: int, filters: ItemState) -> list[UserItem]:
        stmt = (
            select(UserItem)
            .options(selectinload(UserItem.item))
            .where(UserItem.user_id == user_id, UserItem.amount > 0)
        )
        if filters.sort_by.value == "quantity":
            sort_column = UserItem.amount
            order = (
                sort_column.desc()
                if filters.sort_order.value == "desc"
                else sort_column.asc()
            )
            stmt = stmt.order_by(order, UserItem.item_id)
        else:
            order = (
                UserItem.item_id.desc()
                if filters.sort_order.value == "desc"
                else UserItem.item_id.asc()
            )
            stmt = stmt.order_by(order)
        stmt = stmt.offset(filters.offset).limit(filters.per_page)

        async with self.session() as session:
            result = await session.execute(stmt)
            return list(result.scalars().all())

    async def count_user_titles(self, user_id: int, filters: TitleState) -> int:
        stmt = (
            select(func.count())
            .select_from(UserTitle)
            .join(Title, Title.id == UserTitle.title_id)
            .where(UserTitle.user_id == user_id)
        )
        if filters.rarity is not None:
            stmt = stmt.where(Title.rarity_id == filters.rarity)
        async with self.session() as session:
            result = await session.execute(stmt)
            return result.scalar_one()

    async def get_user_titles(
        self, user_id: int, filters: TitleState
    ) -> list[UserTitle]:
        stmt = (
            select(UserTitle)
            .join(Title, Title.id == UserTitle.title_id)
            .join(Rarity, Rarity.id == Title.rarity_id)
            .options(selectinload(UserTitle.title).selectinload(Title.rarity))
            .where(UserTitle.user_id == user_id)
        )
        if filters.rarity is not None:
            stmt = stmt.where(Title.rarity_id == filters.rarity)

        if filters.sort_by.value == "rarity":
            order = (
                Rarity.value.desc()
                if filters.sort_order.value == "desc"
                else Rarity.value.asc()
            )
            stmt = stmt.order_by(order, UserTitle.obtained_at)
        else:
            order = (
                UserTitle.obtained_at.desc()
                if filters.sort_order.value == "desc"
                else UserTitle.obtained_at.asc()
            )
            stmt = stmt.order_by(order)

        stmt = stmt.offset(filters.offset).limit(filters.per_page)
        async with self.session() as session:
            result = await session.execute(stmt)
            return list(result.scalars().all())
