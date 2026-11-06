from datetime import datetime, timezone
import logging
import random

from sqlalchemy.ext.asyncio import AsyncSession

from animecards.backend.services import UserService
from animecards.backend.services.abstract import Service
from animecards.database.models.banners import Banner, BannerPity
from animecards.database.models.cards import Card, Rarity, UserCards
from animecards.database.models.enums import CardType
from animecards.database.models.users import User
from animecards.database.repositories import (BannerPityRepository, BannerRepository,
                                            CardRepository, UserCardsRepository,
                                            UserRepository)
from animecards.backend.config_reader import config
from animecards.database.repositories.rarity_repository import RarityRepository
from animecards.database.repositories.season_repository import SeasonRepository, UserSeasonRepository

logger = logging.getLogger(__name__)


class GachaService(Service):

    async def open_standard_banner(
            self, user_id: int
        ) -> tuple[Card, bool, int]:
            async with self.session() as session:
                user = await UserRepository(session).find_by_id(user_id)
                if user is None:
                    raise LookupError(f"Пользователь с id={user_id} не найден")

                banner = await BannerRepository(session).find_by_id(
                    self.STANDARD_BANNER_ID
                )
                if banner is None:
                    raise LookupError(
                        f"Стандартный баннер (id={self.STANDARD_BANNER_ID}) не найден"
                    )

                cards = await CardRepository(session).filter_by(
                    Card.card_type == CardType.STANDARD,
                    Card.verse_id == banner.verse_id
                )
                if not cards:
                    raise LookupError("В стандартном баннере нет карт")

                rarities = {
                    rarity.id: rarity
                    for rarity in await RarityRepository(session).list_all()
                    if rarity.drop_rate > 0
                }
                pity = await BannerPityRepository(session).get_or_create(
                    user_id, banner.id
                )

                rarity = self._roll_rarity(rarities, pity)
                pool = [card for card in cards if card.rarity_id == rarity.id] or cards
                card = random.choice(pool)
                shiny = self._roll_shiny(card)

                await self._grant_cards(session, user, [(card, shiny)])
                awarded = await self._award_yens(session, user, card, shiny)

                user_service = UserService(self.sessionmaker)
                await user_service.update_last_open(user_id, datetime.now(timezone.utc))

                logger.info(
                    "Стандартное открытие: user=%s card=%s (%s) shiny=%s йен=%s",
                    user.id, card.id, rarity.name, shiny, awarded,
                )
                return card, shiny, awarded

    @classmethod
    def _roll_rarity(
        cls,
        rarities: dict[int, Rarity],
        pity: BannerPity,
    ) -> Rarity:
        pity_cfg = config.game.pity

        if pity.ssr >= pity_cfg.ssr and 5 in rarities:
            pity.ssr = 0
            return rarities[5]
        if pity.sr >= pity_cfg.sr and 4 in rarities:
            pity.sr = 0
            return rarities[4]
        if pity.s >= pity_cfg.s and 3 in rarities:
            pity.s = 0
            return rarities[3]

        rarity_list = list(rarities.values())
        weights: list[float] = []

        for rarity in rarity_list:
            weight = float(rarity.drop_rate)

            if rarity.id == 5 and pity.ssr >= pity_cfg.soft_start:
                weight *= 1 + (pity.ssr - pity_cfg.soft_start) * pity_cfg.soft_step

            weights.append(weight)

        rarity = random.choices(rarity_list, weights=weights, k=1)[0]

        pity.ssr += 1
        pity.sr += 1
        pity.s += 1
        pity_field = cls.PITY_BY_RARITY.get(rarity.id)
        if pity_field:
            setattr(pity, pity_field, 0)

        return rarity

    @classmethod
    def _roll_shiny(cls, card: Card) -> bool:
        return card.has_shiny and random.random() <= config.game.shiny_chance

    @classmethod
    async def _award_yens(
        cls,
        session: AsyncSession,
        user: User,
        card: Card,
        shiny: bool,
    ) -> int:
        price = card.price(shiny)
        user.balance += price

        season = await SeasonRepository(session).get_active()
        if season is not None:
            await UserSeasonRepository(session).add_stats(
                user.id, season.id, balance=price
            )

        await session.flush()

        logger.debug(
            "Начисление йен: user=%s card=%s shiny=%s price=%s",
            user.id, card.id, shiny, price,
        )
        return price

    @classmethod
    async def _grant_cards(
        cls,
        session: AsyncSession,
        user: User,
        cards: list[tuple[Card, bool]],
    ) -> tuple[int, list[tuple[Card, bool]]]:
        if not cards:
            return 0, []

        repo = UserCardsRepository(session)
        owned_list = await repo.find_by_user(user.id)
        owned = {usercard.card_id: usercard for usercard in owned_list}

        duplicates = 0
        display: list[tuple[Card, bool]] = []

        for card, shiny in cards:
            usercard = owned.get(card.id)

            if usercard is None:

                is_shiny = shiny if card.card_type != CardType.SEASONAL else False
                usercard = await repo.add_card(user.id, card.id, shiny=is_shiny)
                owned[card.id] = usercard
                display.append((card, usercard.shiny))
                continue

            duplicates += 1

            if card.card_type == CardType.SEASONAL:
                usercard.level += 1
                if usercard.level >= 3 and card.has_shiny and not usercard.shiny:
                    usercard.shiny = True
                display.append((card, usercard.shiny))
            else:
                if shiny and not usercard.shiny:
                    usercard.shiny = True
                display.append((card, usercard.shiny))

        await session.flush()

        logger.debug(
            "Выдача карт: user=%s всего=%s дублей=%s",
            user.id, len(cards), duplicates,
        )
        return duplicates, display
