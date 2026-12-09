import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import lazyload

from animecards.backend.services.buffsservice import UserBuffs
from animecards.backend.services.gachaservice.results import CardsResult
from animecards.database.models import User, UserCard
from animecards.database.models.types import CardType

from .config import GachaConfig
from .results import CardResult

logger = logging.getLogger(__name__)


class GachaRewardService:
    def __init__(self, config: GachaConfig) -> None:
        self.config = config

    async def grant_cards(
        self,
        session: AsyncSession,
        cards: CardsResult,
        user_id: int,
    ) -> CardsResult:
        if not cards:
            return CardsResult()

        card_ids = {card.id for card, _ in cards}

        existing_cards = await session.scalars(
            select(UserCard)
            .where(
                UserCard.user_id == user_id,
                UserCard.card_id.in_(card_ids),
            )
            .options(lazyload("*"))
        )

        user_cards_by_id = {
            user_card.card_id: user_card for user_card in existing_cards
        }

        display_cards: list[CardResult] = []

        for card, shiny in cards:
            user_card = user_cards_by_id.get(card.id)

            if user_card is None:
                shiny = shiny and card.has_shiny

                user_card = UserCard(
                    user_id=user_id,
                    card_id=card.id,
                    quantity=1,
                    shiny=shiny,
                )

                session.add(user_card)
                user_cards_by_id[card.id] = user_card

            else:
                user_card.quantity += 1

                should_be_shiny = (
                    (card.card_type == CardType.STANDARD and shiny)
                    or (card.card_type == CardType.SEASONAL and user_card.quantity >= 3)
                    or (
                        card.card_type == CardType.STANDARD and user_card.quantity >= 20
                    )
                )

                if should_be_shiny and card.has_shiny:
                    user_card.shiny = True

            display_cards.append(CardResult(card=card, shiny=user_card.shiny))

        logger.debug(
            "Карты выданы: user=%s cards=%s",
            user_id,
            len(display_cards),
        )

        return CardsResult(cards=tuple(display_cards))

    async def grant_yens(
        self,
        user: User,
        cards: CardsResult,
        buffs: UserBuffs,
        is_seasonal: bool,
    ) -> tuple[int, int]:
        """Начисляет йены за выпавшие карты с учётом баффа на йены.

        Сезонные баннеры йены не возвращают — их открытие только
        списывает стоимость, поэтому при ``is_seasonal=True`` баланс
        не меняется и возвращается ``(0, 0)``.
        """
        if is_seasonal:
            return 0, 0

        base_yens = sum(card.price(shiny) for card, shiny in cards)

        buff_yens = int(base_yens * (buffs.yen - 1))

        total_yens = base_yens + buff_yens
        user.balance += total_yens

        logger.debug(
            "Йены выданы: user=%s base=%s buff=%s total=%s",
            user.id,
            base_yens,
            buff_yens,
            total_yens,
        )

        return base_yens, buff_yens
