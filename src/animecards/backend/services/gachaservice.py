import logging
import random
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import lazyload, selectinload

from animecards.backend.bot.settings import Settings
from animecards.backend.expections import InsufficientFundsError, UserNotFound
from animecards.backend.services.abstract import Service
from animecards.backend.services.bannerservice import BannerService
from animecards.backend.services.buffsservice import BuffsService, UserBuffs
from animecards.backend.services.rarityservice import RarityService
from animecards.database.models.banners import Banner, BannerPity
from animecards.database.models.cards import Card, Rarity, UserCard
from animecards.database.models.titles import Title
from animecards.database.models.types import CardType
from animecards.database.models.users import User
from animecards.database.repositories.gacha_history_repository import (
    GachaHistoryRepository,
)
from animecards.database.repositories.title_repository import (
    TitleRepository,
    UserTitleRepository,
)

logger = logging.getLogger(__name__)


class GachaService(Service):
    async def check_req(
        self,
        banner_id: int,
        user_id: int,
        amount: int = 1,
    ) -> bool:
        if amount < 1:
            return False

        async with self.session() as session:
            user = await session.scalar(
                select(User).where(User.id == user_id).options(lazyload("*"))
            )
            banner = await session.scalar(
                select(Banner).where(Banner.id == banner_id).options(lazyload("*"))
            )
            if user is None or banner is None:
                return False

            if banner_id == Settings.gacha.standard_banner_id:
                if amount != 1:
                    return False
                next_open_at = user.next_open_at
                if next_open_at is None:
                    return True
                return self._as_utc(next_open_at) <= datetime.now(UTC)

            return user.balance >= Settings.gacha.open_cost * amount

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    @staticmethod
    def _standard_cooldown(now: datetime) -> timedelta:
        return timedelta(hours=2 if now.weekday() >= 5 else 3)

    def select_cards(
        self,
        pool: list[Card],
        rarities: list[Rarity],
        buffs: UserBuffs,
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
                    and self.select_shiny(buffs)
                )
                cards.append((card, is_shiny))
                continue

            seasonal_cards = [
                card for card in filtered_cards if card.card_type == CardType.SEASONAL
            ]

            non_seasonal_cards = [
                card for card in filtered_cards if card.card_type != CardType.SEASONAL
            ]

            if seasonal_cards and non_seasonal_cards:
                selected_pool = random.choice([seasonal_cards, non_seasonal_cards])
            elif seasonal_cards:
                selected_pool = seasonal_cards
            else:
                selected_pool = non_seasonal_cards

            card = random.choice(selected_pool)
            if card.card_type == CardType.STANDARD and card.has_shiny:
                is_shiny = self.select_shiny(buffs)
            else:
                is_shiny = False
            cards.append((card, is_shiny))

            if buffs.duplicator and card.card_type == CardType.SEASONAL:
                cards.append((card, False))

        logger.debug(
            "Выбраны карты гачи: cards=%s",
            [(card.id, shiny) for card, shiny in cards],
        )
        return cards

    def select_rarity(
        self,
        pity: BannerPity,
        buffs: UserBuffs,
    ) -> Rarity:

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

    def roll_rarity(
        self,
        pity: BannerPity,
        buffs: UserBuffs | None = None,
    ) -> Rarity:
        buffs = buffs or UserBuffs()

        if not self.rarities:
            raise LookupError("Невозможно выбрать редкость: список редкостей пуст")

        weights = []
        for rarity in self.rarities.values():
            multiplier = getattr(rarity, "luck_multiplier", 1.0)
            weight = rarity.drop_rate * (1 + ((buffs.luck - 1) * multiplier))
            if (
                rarity.id == Settings.rarities.get("SSR", 5)
                and pity.ssr >= Settings.gacha.soft_pity
            ):
                weight += (
                    pity.ssr - Settings.gacha.soft_pity
                ) * Settings.gacha.soft_step
            weights.append(weight)

        if any(weight < 0 for weight in weights) or sum(weights) <= 0:
            logger.error("Некорректные веса выпадения редкостей: %s", weights)
            raise ValueError(
                "Сумма весов выпадения редкостей должна быть положительной"
            )

        return random.choices(list(self.rarities.values()), weights=weights, k=1)[0]

    def select_shiny(self, buffs: UserBuffs) -> bool:
        return random.random() < Settings.gacha.shiny_chance + buffs.shiny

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

        card_ids = {card.id for card, _ in cards}
        existing_cards = await session.scalars(
            select(UserCard)
            .where(
                UserCard.user_id == user_id,
                UserCard.card_id.in_(card_ids),
            )
            .options(lazyload("*"))
        )
        user_cards_by_id: dict[int, UserCard] = {}
        for user_card in existing_cards:
            user_cards_by_id.setdefault(user_card.card_id, user_card)

        for card, shiny in cards:
            user_card = user_cards_by_id.get(card.id)
            if not user_card:
                user_card = UserCard(
                    user_id=user_id,
                    card_id=card.id,
                    quantity=1,
                    shiny=shiny,
                )
                session.add(user_card)
                user_cards_by_id[card.id] = user_card

                display_cards.append((card, shiny))
                if not is_seasonal:
                    yens += card.price(shiny)
                continue

            user_card.quantity += 1

            if (
                (card.card_type == CardType.STANDARD and shiny)
                or (card.card_type == CardType.SEASONAL and user_card.quantity >= 3)
                or (card.card_type == CardType.STANDARD and user_card.quantity >= 20)
            ):
                if card.has_shiny:
                    user_card.shiny = True

            shiny = user_card.shiny
            display_cards.append((card, shiny))

            if not is_seasonal:
                yens += card.price(shiny)
                bonus_yen += int(card.price(shiny) * Settings.gacha.bonus_yen)

        logger.debug(
            "Карты выданы: user=%s cards=%s yens=%s bonus=%s",
            user_id,
            len(cards),
            yens,
            bonus_yen,
        )
        return yens, bonus_yen, display_cards

    async def add_to_history(
        self,
        session: AsyncSession,
        user_id: int,
        banner_id: int,
        cards: list[tuple[Card, bool]],
    ) -> None:
        await GachaHistoryRepository(session).add_openings(
            user_id,
            banner_id,
            [(card.id, shiny) for card, shiny in cards],
        )
        logger.debug(
            "История гачи записана: user=%s banner=%s cards=%s",
            user_id,
            banner_id,
            len(cards),
        )

    async def open_banner(
        self, banner_id: int, user_id: int, amount: int
    ) -> tuple[int, int, int, list[tuple[Card, bool]]]:
        if amount < 1:
            logger.warning(
                "Запрошено некорректное количество открытий: user=%s amount=%s",
                user_id,
                amount,
            )
            raise ValueError("Количество открытий должно быть больше нуля")

        logger.info(
            "Начато открытие баннера: user=%s banner=%s amount=%s",
            user_id,
            banner_id,
            amount,
        )
        async with self.session() as session:
            user = await session.scalar(
                select(User)
                .where(User.id == user_id)
                .options(selectinload(User.vip))
                .with_for_update()
            )

            if not user:
                logger.warning(
                    "Пользователь не найден при открытии гачи: user=%s", user_id
                )
                raise UserNotFound(user_id)

            now = datetime.now(UTC)

            if banner_id == Settings.gacha.standard_banner_id:
                if amount != 1:
                    raise ValueError("Стандартный баннер можно открыть только 1 раз")
                next_open_at = now + self._standard_cooldown(now)
                updated_user_id = await session.scalar(
                    update(User)
                    .where(
                        User.id == user_id,
                        or_(
                            User.next_open_at.is_(None),
                            User.next_open_at <= now,
                        ),
                    )
                    .values(next_open_at=next_open_at)
                    .returning(User.id)
                    .execution_options(synchronize_session=False)
                )
                if updated_user_id is None:
                    raise ValueError("Стандартный баннер пока недоступен")
                user.next_open_at = next_open_at
            else:
                required_balance = (
                    int(
                        Settings.gacha.open_cost
                        if not user.vip
                        else Settings.gacha.open_cost
                        * (1 - Settings.vip.seasonal_banner_discount)
                    )
                    * amount
                )
                new_balance = await session.scalar(
                    update(User)
                    .where(
                        User.id == user_id,
                        User.balance >= required_balance,
                    )
                    .values(balance=User.balance - required_balance)
                    .returning(User.balance)
                )
                if new_balance is None:
                    raise InsufficientFundsError(
                        required=required_balance, available=user.balance
                    )
                user.balance = new_balance

            banner = await session.scalar(
                select(Banner).where(Banner.id == banner_id).options(lazyload("*"))
            )
            if banner is None:
                logger.warning(
                    "Баннер не найден при открытии гачи: banner=%s", banner_id
                )
                raise LookupError(f"Баннер с id={banner_id} не найден")

            rarities = await RarityService(self.sessionmaker).get_rarities(
                session=session
            )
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

            pool = await BannerService(self.sessionmaker).get_card_pool(
                banner, session=session
            )

            buffs = await BuffsService(self.sessionmaker).get_buffs(
                user.id, session=session
            )

            selected_rarities = []

            for _ in range(amount):
                pity.update()
                selected_rarities.append(self.select_rarity(pity, buffs))

            selected_cards = self.select_cards(pool, selected_rarities, buffs)

            yens, bonus, cards = await self.grant_cards(
                session,
                selected_cards,
                banner_id != Settings.gacha.standard_banner_id,
                user_id,
            )

            bonus_from_buff = int(yens * buffs.yen)
            user.balance += yens + bonus + bonus_from_buff

            await self.add_to_history(session, user_id, banner_id, cards)

            logger.info(
                "Баннер открыт: user=%s banner=%s cards=%s yens=%s bonus=%s",
                user_id,
                banner_id,
                len(cards),
                yens,
                bonus,
            )
            return yens, bonus_from_buff, bonus, cards

    async def open_title(self, user_id: int) -> tuple[Title, bool]:

        async with self.session() as session:
            user = await session.scalar(
                select(User).where(User.id == user_id).options(lazyload("*"))
            )
            if not user:
                raise LookupError("Пользователя не существует")

            if user.balance < Settings.gacha.title_open_cost:
                raise InsufficientFundsError(
                    required=Settings.gacha.title_open_cost, available=user.balance
                )

            rarities = await RarityService(self.sessionmaker).get_rarities(
                session=session
            )
            if not rarities:
                logger.error("Не настроены редкости для открытия гачи")
                raise LookupError("Редкостей должно быть > 0")
            self.rarities = {rarity.id: rarity for rarity in rarities}

            buffs = await BuffsService(self.sessionmaker).get_buffs(
                user_id, session=session
            )

            rarity = self.select_rarity(
                BannerPity(user_id=0, banner_id=0, ssr=85, sr=0, s=0), buffs
            )

            titles = await TitleRepository(session).find_by_rarity(rarity.id)
            droppable = [title for title in titles if title.droppable]
            if not droppable:
                logger.error(
                    "Нет доступных для дропа титулов с редкостью id=%s",
                    rarity.id,
                )
                raise LookupError(f"Нет доступных титулов с редкостью {rarity.name}")

            title = random.choice(droppable)

            is_new = await UserTitleRepository(session).grant_title(user_id, title.id)

            user.balance -= Settings.gacha.title_open_cost

            logger.info(
                "Титул открыт: user=%s title=%s rarity=%s",
                user_id,
                title.id,
                rarity.id,
            )
            return title, is_new
