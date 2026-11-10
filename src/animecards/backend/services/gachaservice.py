import logging
import random

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from animecards.backend.bot.models.buffs import UserBuffs
from animecards.backend.bot.utils.settings import Settings
from animecards.backend.services.bannerservice import BannerService
from animecards.backend.services.buffsservice import BuffsService
from animecards.backend.services.gachahistoryservice import GachaHistoryService
from animecards.backend.services.rarityservice import RarityService
from animecards.database.models.banners import Banner, BannerPity
from animecards.database.models.cards import Card, Rarity, UserCard
from animecards.database.models.enums import CardType
from animecards.database.models.users import User
from animecards.backend.services.abstract import Service


logger = logging.getLogger(__name__)


class Gacha(Service):
    def select_cards(
        self,
        pool: list[Card],
        rarities: list[Rarity],
        has_duplicator: bool,
    ) -> list[tuple[Card, bool]]:
        cards: list[tuple[Card, bool]] = []
        for rarity in rarities:
            filtered_cards = [card for card in pool if card.rarity_id == rarity.id]

            if not filtered_cards:
                logger.warning(
                    "В пуле баннера нет карт нужной редкости: rarity=%s",
                    rarity.id,
                )
                raise LookupError(f"Нет карт с редкостью {rarity.name} в пуле")

            if rarity.id != Settings.rarities.get("SSR", 5):
                card = random.choice(filtered_cards)
                is_shiny = (
                    card.card_type == CardType.STANDARD
                    and card.has_shiny
                    and self.select_shiny()
                )
                cards.append((card, is_shiny))
                continue

            seasonal_cards = [
                card for card in filtered_cards
                if card.card_type == CardType.SEASONAL
            ]

            non_seasonal_cards = [
                card for card in filtered_cards
                if card.card_type != CardType.SEASONAL
            ]

            if seasonal_cards and non_seasonal_cards:
                selected_pool = random.choice([seasonal_cards, non_seasonal_cards])
            elif seasonal_cards:
                selected_pool = seasonal_cards
            else:
                selected_pool = non_seasonal_cards

            card = random.choice(selected_pool)
            if card.card_type == CardType.STANDARD and card.has_shiny:
                is_shiny = self.select_shiny()
            else:
                is_shiny = False
            cards.append((card, is_shiny))

            if has_duplicator and card.card_type == CardType.SEASONAL:
                cards.append((card, False))

        logger.debug(
            "Выбраны карты гачи: cards=%s",
            [(card.id, shiny) for card, shiny in cards],
        )
        return cards

    def select_rarity(self, pity: BannerPity, buffs: UserBuffs) -> Rarity:
        if pity.ssr >= Settings.gacha.pity_ssr:
            pity.ssr = 0
            rarity_id = Settings.rarities.get("SSR", 5)
        elif pity.sr >= Settings.gacha.pity_sr:
            pity.sr = 0
            rarity_id = Settings.rarities.get("SR", 4)
        elif pity.s >= Settings.gacha.pity_s:
            pity.s = 0
            rarity_id = Settings.rarities.get("S", 3)
        else:
            rarity = self.roll_rarity(pity, buffs)
            pity_field = {
                Settings.rarities.get("SSR", 5): "ssr",
                Settings.rarities.get("SR", 4): "sr",
                Settings.rarities.get("S", 3): "s",
            }.get(rarity.id)
            if pity_field is not None:
                setattr(pity, pity_field, 0)
            logger.debug(
                "Выпала редкость: rarity=%s pity=(ssr=%s, sr=%s, s=%s)",
                rarity.id,
                pity.ssr,
                pity.sr,
                pity.s,
            )
            return rarity

        try:
            rarity = self.rarities[rarity_id]
        except KeyError as exc:
            raise LookupError(
                f"Для гарантированной редкости id={rarity_id} нет записи"
            ) from exc
        logger.debug(
            "Сработала гарантия редкости: rarity=%s pity=(ssr=%s, sr=%s, s=%s)",
            rarity.id,
            pity.ssr,
            pity.sr,
            pity.s,
        )
        return rarity

    def roll_rarity(self, pity: BannerPity, buffs: UserBuffs) -> Rarity:
        if not self.rarities:
            raise LookupError("Невозможно выбрать редкость: список редкостей пуст")

        weights = []
        for rarity in self.rarities.values():
            weight = rarity.drop_rate * (1 + ((buffs.luck -1) * rarity.luck_multiplier))
            if (
                rarity.id == Settings.rarities.get("SSR", 5)
                and pity.ssr >= Settings.gacha.soft_pity
            ):
                weight += (pity.ssr - Settings.gacha.soft_pity) * Settings.gacha.soft_step
            weights.append(weight)

        if any(weight < 0 for weight in weights) or sum(weights) <= 0:
            logger.error("Некорректные веса выпадения редкостей: %s", weights)
            raise ValueError("Сумма весов выпадения редкостей должна быть положительной")

        return random.choices(list(self.rarities.values()), weights=weights, k=1)[0]

    def select_shiny(self) -> bool:
        return random.random() < Settings.gacha.shiny_chance

    async def grant_cards(
        self,
        session: AsyncSession,
        cards: list[tuple[Card, bool]],
        is_seasonal: bool,
        user_id: int,
    ) -> tuple[int, int, list[tuple[Card, bool]]]:
        display_cards: list[tuple[Card, bool]] = []
        bonus_yen = 0
        yens = 0

        for card, shiny in cards:
            user_card = await session.scalar(
                select(UserCard)
                .where(
                    UserCard.user_id == user_id,
                    UserCard.card_id == card.id,
                )
            )
            if not user_card:
                session.add(
                    UserCard(user_id=user_id, card_id=card.id, level=1, shiny=shiny)
                )
                display_cards.append((card, shiny))
                if not is_seasonal:
                    yens += card.price(shiny)
                continue

            user_card.level += 1

            if (
                (card.card_type == CardType.STANDARD and shiny)
                or (card.card_type == CardType.SEASONAL and user_card.level >= 3)
                or (card.card_type == CardType.STANDARD and user_card.level >= 20)
            ):
                if card.has_shiny:
                    user_card.shiny = True

            shiny = user_card.shiny
            display_cards.append((card, shiny))

            if not is_seasonal:
                yens += card.price(shiny)
                bonus_yen += int(card.price(shiny) * Settings.gacha.bonus_yen)

        await session.flush()

        logger.debug(
            "Карты выданы: user=%s cards=%s yens=%s bonus=%s",
            user_id, len(cards), yens, bonus_yen,
        )
        return yens, bonus_yen, display_cards

    async def add_to_history(
        self,
        session: AsyncSession,
        user_id: int,
        banner_id: int,
        cards: list[tuple[Card, bool]],
    ) -> None:
        for card, shiny in cards:
            await GachaHistoryService(self.sessionmaker).record_opening(
                user_id,
                banner_id,
                card.id,
                shiny,
                session=session,
            )
        logger.debug(
            "История гачи записана: user=%s banner=%s cards=%s",
            user_id, banner_id, len(cards),
        )

    async def open_banner(
        self, banner_id: int, user_id: int, amount: int
    ) -> tuple[int, int, int, list[tuple[Card, bool]]]:
        if amount < 1:
            logger.warning(
                "Запрошено некорректное количество открытий: user=%s amount=%s",
                user_id, amount,
            )
            raise ValueError("Количество открытий должно быть больше нуля")

        logger.info(
            "Начато открытие баннера: user=%s banner=%s amount=%s",
            user_id, banner_id, amount,
        )
        async with self.session() as session:
            user = await session.scalar(select(User).where(User.id == user_id))

            if not user:
                logger.warning("Пользователь не найден при открытии гачи: user=%s", user_id)
                raise LookupError(f"Пользователя с id={user_id} не существует")

            banner = await session.scalar(select(Banner).where(Banner.id == banner_id))
            if banner is None:
                logger.warning("Баннер не найден при открытии гачи: banner=%s", banner_id)
                raise LookupError(f"Баннер с id={banner_id} не найден")

            rarities = await RarityService(self.sessionmaker).get_rarities()
            if not rarities:
                logger.error("Не настроены редкости для открытия гачи")
                raise LookupError("Редкостей должно быть > 0")
            self.rarities = {rarity.id: rarity for rarity in rarities}

            pity = await session.scalar(
                select(BannerPity).where(
                    BannerPity.user_id == user_id,
                    BannerPity.banner_id == banner_id,
                )
            )
            if pity is None:
                pity = BannerPity(user_id=user_id, banner_id=banner_id)
                session.add(pity)
                await session.flush()

            pool = await BannerService(self.sessionmaker).get_card_pool(banner)

            buffs = await BuffsService(self.sessionmaker).get_buffs(user.id)

            selected_rarities = []

            for _ in range(amount):
                pity.update()
                selected_rarities.append(self.select_rarity(pity, buffs))

            selected_cards = self.select_cards(pool, selected_rarities, buffs.duplicator)

            yens, bonus, cards = await self.grant_cards(
                session,
                selected_cards,
                banner_id != Settings.gacha.standard_banner_id,
                user_id,
            )

            bonus_from_luck = yens - int(yens * buffs.luck)
            user.balance += yens + bonus + bonus_from_luck

            await self.add_to_history(session, user_id, banner_id, cards)

            logger.info(
                "Баннер открыт: user=%s banner=%s cards=%s yens=%s bonus=%s",
                user_id, banner_id, len(cards), yens, bonus,
            )
            return yens, bonus_from_luck, bonus, cards
