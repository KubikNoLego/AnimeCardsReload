"""Пример сервиса открытия баннеров (гача).

Демонстрирует два вида баннеров:

* **Стандартный баннер** (``id == 1``) — игрок открывает случайную карту
  стандартного типа из вселенной баннера. Карта попадает в коллекцию,
  а её ценность (``card.price(shiny)``) начисляется на баланс йенами.
* **Сезонный баннер** (баннер активного сезона) — за йены открывается
  ``amount`` сезонных карт баннера, которые складываются в инвентарь
  (дубли повышают уровень карты, шайни — с 3-го уровня).

Это упрощённый, но рабочий пример, написанный по текущей архитектуре
проекта: сервисы поверх репозиториев с использованием ``self.session()``
и настроек из ``config.game``.

В отличие от старого ``GachaService`` здесь намеренно НЕ используются
сервисы, которых больше нет в кодовой базе (``DB``, ``BuffService``,
``ItemService``, ``ReferralService``, генерация картинок), а параметры
(пити, шанс шайни, стоимость сезонной крутки) берутся из ``config.kbk``.
"""

import logging
import random
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from animecards.services import UserService
from animecards.services.abstract import Service
from animecards.backend.config_reader import config
from animecards.database.models import (
    BannerCard,
    BannerPity,
    Card,
    CardType,
    Rarity,
    User,
)
from animecards.database.repositories import (
    BannerPityRepository,
    BannerRepository,
    RarityRepository,
    SeasonRepository,
    UserCardsRepository,
    UserRepository,
    UserSeasonRepository,
)

logger = logging.getLogger(__name__)


class GachaExampleService(Service):
    """Учебный сервис открытия стандартного и сезонного баннеров."""

    #: id стандартного баннера в таблице баннеров
    STANDARD_BANNER_ID = 1

    #: Соответствие редкости (по id) и счётчика пити: 5 -> SSR, 4 -> SR, 3 -> S
    PITY_BY_RARITY = {5: "ssr", 4: "sr", 3: "s"}

    # ------------------------------------------------------------------
    #  Пити и ролл редкости
    # ------------------------------------------------------------------
    @classmethod
    def _roll_rarity(
        cls,
        rarities: dict[int, Rarity],
        pity: BannerPity,
    ) -> Rarity:
        """Выбирает редкость с учётом жёсткого и мягкого пити.

        Хард-пити: при достижении порога гарантированно выдаётся редкость.
        Софт-пити: после ``soft_start`` шанс топ-редкости постепенно растёт.
        """
        pity_cfg = config.game.pity

        # --- Жёсткий пити (гарантированный дроп) ---
        if pity.ssr >= pity_cfg.ssr and 5 in rarities:
            pity.ssr = 0
            return rarities[5]
        if pity.sr >= pity_cfg.sr and 4 in rarities:
            pity.sr = 0
            return rarities[4]
        if pity.s >= pity_cfg.s and 3 in rarities:
            pity.s = 0
            return rarities[3]

        # --- Взвешенный случайный выбор ---
        rarity_list = list(rarities.values())
        weights: list[float] = []

        for rarity in rarity_list:
            weight = float(rarity.drop_rate)

            # Мягкий пити для топ-редкости.
            if rarity.id == 5 and pity.ssr >= pity_cfg.soft_start:
                weight *= 1 + (pity.ssr - pity_cfg.soft_start) * pity_cfg.soft_step

            weights.append(weight)

        rarity = random.choices(rarity_list, weights=weights, k=1)[0]

        # Увеличиваем все счётчики и сбрасываем сработавший.
        pity.ssr += 1
        pity.sr += 1
        pity.s += 1
        pity_field = cls.PITY_BY_RARITY.get(rarity.id)
        if pity_field:
            setattr(pity, pity_field, 0)

        return rarity

    @classmethod
    def _roll_shiny(cls, card: Card) -> bool:
        """С небольшой вероятностью карта может выпасть шайни."""
        return card.has_shiny and random.random() <= config.game.shiny_chance

    # ------------------------------------------------------------------
    #  Начисление йен
    # ------------------------------------------------------------------
    @classmethod
    async def _award_yens(
        cls,
        session: AsyncSession,
        user: User,
        card: Card,
        shiny: bool,
    ) -> int:
        """Начисляет пользователю йены равные ценности карты (``card.price``).

        Если идёт сезон — те же йены учитываются и в сезонном балансе.
        """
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

    # ------------------------------------------------------------------
    #  Выдача карт в инвентарь
    # ------------------------------------------------------------------
    @classmethod
    async def _grant_cards(
        cls,
        session: AsyncSession,
        user: User,
        cards: list[tuple[Card, bool]],
    ) -> tuple[int, list[tuple[Card, bool]]]:
        """Добавляет карты в коллекцию пользователя.

        * Новая карта — создаётся запись ``UserCards``.
        * Дубль сезонной карты — повышает ``level``; с 3-го уровня может
          стать шайни.
        * Дубль обычной карты — может стать шайни.

        Возвращает ``(количество_дублей, карты_для_отображения)``.
        """
        if not cards:
            return 0, []

        repo = UserCardsRepository(session)
        owned_list = await repo.find_by_user(user.id)
        owned = {usercard.card_id: usercard for usercard in owned_list}

        duplicates = 0
        display: list[tuple[Card, bool]] = []

        for card, shiny in cards:
            usercard = owned.get(card.id)

            # Карта ещё не получена — добавляем новую запись.
            if usercard is None:
                # Сезонные карты шайни становятся только по уровню.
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

    # ------------------------------------------------------------------
    #  Стандартный баннер
    # ------------------------------------------------------------------
    async def open_standard_banner(
        self, user_id: int
    ) -> tuple[Card, bool, int]:
        """Открывает стандартный баннер.

        Начисляет йены (``card.price``) на баланс и сохраняет карту
        в коллекцию. Возвращает ``(карта, шайни, начислено_йен)``.
        """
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

            cards = list(
                (
                    await session.scalars(
                        select(Card).where(
                            Card.verse_id == banner.verse_id,
                            Card.card_type == CardType.STANDARD,
                        )
                    )
                ).all()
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

            # Карта уходит в коллекцию...
            await self._grant_cards(session, user, [(card, shiny)])
            # ...а её ценность — на баланс йенами.
            awarded = await self._award_yens(session, user, card, shiny)

            await UserRepository(session).update_last_open(
                user_id, datetime.now(timezone.utc)
            )

            logger.info(
                "Стандартное открытие: user=%s card=%s (%s) shiny=%s йен=%s",
                user.id, card.id, rarity.name, shiny, awarded,
            )
            return card, shiny, awarded

    # ------------------------------------------------------------------
    #  Сезонный баннер
    # ------------------------------------------------------------------
    async def open_seasonal_banner(
        self, user_id: int, amount: int = 10
    ) -> tuple[list[tuple[Card, bool]], int]:
        """Открывает сезонный баннер активного сезона ``amount`` раз.

        За каждое открытие списывается ``season_roll_cost`` йен.
        Выдаются сезонные карты баннера в инвентарь.
        Возвращает ``(карты_для_отображения, списано_йен)``.
        """
        if amount < 1:
            raise ValueError("Количество открытий должно быть не меньше 1")

        async with self.session() as session:
            user = await UserRepository(session).find_by_id(user_id)
            if user is None:
                raise LookupError(f"Пользователь с id={user_id} не найден")

            season = await SeasonRepository(session).get_active()
            if season is None:
                raise LookupError("Нет активного сезона")

            banner = await BannerRepository(session).find_by_id(season.banner_id)
            if banner is None:
                raise LookupError("У сезона нет баннера")

            # Пул: дроппable сезонные карты баннера, сгруппированные по редкости.
            banner_cards = list(
                (
                    await session.scalars(
                        select(BannerCard)
                        .join(Card, BannerCard.card_id == Card.id)
                        .where(
                            BannerCard.banner_id == banner.id,
                            Card.card_type == CardType.SEASONAL,
                            Card.droppable.is_(True),
                        )
                    )
                ).all()
            )

            pool: dict[int, list[Card]] = defaultdict(list)
            for banner_card in banner_cards:
                pool[banner_card.card.rarity_id].append(banner_card.card)

            if not pool:
                raise LookupError("В сезонном баннере нет карт")

            # Оплата открытий.
            cost = config.game.season_roll_cost * amount
            if user.balance < cost:
                raise ValueError("Недостаточно йен для открытия")
            user_service = UserService(self.sessionmaker)
            await user_service.remove_balance(user_id, cost)

            rarities = {
                rarity.id: rarity
                for rarity in await RarityRepository(session).list_all()
                if rarity.drop_rate > 0
            }
            pity = await BannerPityRepository(session).get_or_create(
                user_id, banner.id
            )

            results: list[tuple[Card, bool]] = []
            for _ in range(amount):
                rarity = self._roll_rarity(rarities, pity)
                rarity_pool = pool.get(rarity.id)
                if not rarity_pool:
                    # Нет карты нужной редкости — берём любую из баннера.
                    rarity_pool = [
                        card for cards in pool.values() for card in cards
                    ]
                card = random.choice(rarity_pool)
                # Сезонные карты шайни становятся только по уровню (см. _grant_cards).
                results.append((card, False))

            _, display = await self._grant_cards(session, user, results)

            logger.info(
                "Сезонное открытие: user=%s количество=%s списано=%s¥ баннер=%s",
                user.id, amount, cost, banner.name,
            )
            return display, cost

