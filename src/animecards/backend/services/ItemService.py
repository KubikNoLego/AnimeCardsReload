"""Сервис предметов инвентаря и таинственного ящика.

Пример сервиса, написанный по текущей архитектуре проекта: наследник
``Service`` с ``self.session()`` поверх репозиториев, настройки из
``config`` и стандартный ``logging`` (без ``loguru``).

Функциональность (перенесена из старого ``ItemService``):

* Работа с инвентарём по строковому ``code`` предмета:
  ``get_amount`` / ``has_item`` / ``add`` / ``remove`` /
  ``is_active`` / ``activate`` / ``deactivate``.
* Таинственный ящик (``open_mystery_box``): выдаёт йены, бусты удачи и
  йен, билеты и лимитированную карту. Таблица дропа и параметры берутся
  из ``config.mystery_box``.
"""

import logging
import random

from sqlalchemy import select

from animecards.backend.services.abstract import Service
from animecards.backend.bot.utils.plural import plural
from animecards.backend.config_reader import config
from animecards.database.models import UserCards
from animecards.database.repositories import (
    CardRepository,
    ItemRepository,
    UserItemRepository,
    UserRepository,
)

logger = logging.getLogger(__name__)


# Код награды "йены" (начисляются на баланс, а не как предмет)
YENS_CODE = "yens"
# Код награды "лимитированная карта" (обрабатывается отдельно)
LIMITED_CARD_CODE = "limited_card"

# Отображение наград: код -> (эмодзи, формы слова для plural)
REWARD_TITLES = {
    YENS_CODE: ("💰", "йена", "йены", "йен"),
    "luck_bonus": ("🍀", "бонус удачи", "бонуса удачи", "бонусов удачи"),
    "yen_bonus": ("💰", "бонус йен", "бонуса йен", "бонусов йен"),
    "ticket": ("🎟️", "билет", "билета", "билетов"),
}

# Названия наград для описания в магазине
REWARD_NAMES = {
    LIMITED_CARD_CODE: "🎴 ЛИМИТИРОВАННАЯ КАРТА",
    YENS_CODE: "💰 Йены",
    "luck_bonus": "🍀 Бусты удачи",
    "yen_bonus": "👝 Бусты йен",
    "ticket": "🎟️ Бесплатные сезонные крутки",
}


class ItemService(Service):
    """Предметы инвентаря игрока и таинственный ящик."""

    async def get_amount(self, code: str, user_id: int) -> int:
        """Возвращает количество предмета ``code`` у игрока (0 если нет)."""
        async with self.session() as session:
            item = await UserItemRepository(session).get_user_item_by_code(
                user_id, code
            )
            return item.amount if item else 0

    async def has_item(self, code: str, user_id: int, amount: int = 1) -> bool:
        """Есть ли у игрока не менее ``amount`` предметов ``code``."""
        return await self.get_amount(code, user_id) >= amount

    async def add(self, user_id: int, code: str, amount: int = 1) -> None:
        """Выдаёт ``amount`` предметов ``code`` игроку."""
        if amount < 0:
            logger.warning(
                "Некорректное количество предмета: code=%r amount=%s user=%s",
                code, amount, user_id,
            )
            raise ValueError("Количество должно быть >= 0")

        async with self.session() as session:
            item = await ItemRepository(session).find_by_code(code)

            if item is None:
                logger.warning(
                    "Предмет %r не существует (запрос от user=%s)", code, user_id
                )
                raise ValueError(f"Предмет {code!r} не существует")

            await UserItemRepository(session).add_amount(user_id, item.id, amount)

        logger.debug("Предмет выдан: user=%s code=%s amount=%s", user_id, code, amount)

    async def remove(self, user_id: int, code: str, amount: int = 1) -> None:
        """Списывает ``amount`` предметов ``code`` у игрока."""
        if amount < 0:
            logger.warning(
                "Некорректное количество предмета: code=%r amount=%s user=%s",
                code, amount, user_id,
            )
            raise ValueError("Количество должно быть >= 0")

        async with self.session() as session:
            item = await ItemRepository(session).find_by_code(code)

            if item is None:
                logger.warning(
                    "Предмет %r не существует (запрос от user=%s)", code, user_id
                )
                raise ValueError(f"Предмет {code!r} не существует")

            await UserItemRepository(session).remove_amount(
                user_id, item.id, amount
            )

        logger.debug("Предмет списан: user=%s code=%s amount=%s", user_id, code, amount)

    async def is_active(self, user_id: int, code: str) -> bool:
        """Активен ли предмет ``code`` у игрока."""
        async with self.session() as session:
            user_item = await UserItemRepository(session).get_user_item_by_code(
                user_id, code
            )
            return user_item is not None and user_item.active

    async def activate(self, user_id: int, code: str) -> None:
        """Активирует предмет ``code`` у игрока."""
        async with self.session() as session:
            item = await ItemRepository(session).find_by_code(code)

            if item is None:
                logger.warning(
                    "Предмет %r не существует (запрос от user=%s)", code, user_id
                )
                raise ValueError(f"Предмет {code!r} не существует")

            await UserItemRepository(session).set_active(user_id, item.id, True)

        logger.debug("Предмет активирован: user=%s code=%s", user_id, code)

    async def deactivate(self, user_id: int, code: str) -> None:
        """Деактивирует предмет ``code`` и полностью его списывает."""
        async with self.session() as session:
            item = await ItemRepository(session).find_by_code(code)

            if item is None:
                logger.warning(
                    "Предмет %r не существует (запрос от user=%s)", code, user_id
                )
                raise ValueError(f"Предмет {code!r} не существует")

            repo = UserItemRepository(session)
            await repo.set_active(user_id, item.id, False)
            await repo.remove_amount(user_id, item.id, 1)

        logger.debug("Предмет деактивирован: user=%s code=%s", user_id, code)


    async def _try_give_limited_card(
        self, session, user, rewards: list[str]
    ) -> None:
        """Выдаёт лимитированную карту или компенсацию йенами, если она уже есть."""
        mb = config.mystery_box

        card = await CardRepository(session).find_by_id(mb.limited_card_id)

        if card is None:
            logger.warning(
                "Не удалось выдать лимитированную карту пользователю (%s): "
                "карта id=%s не найдена", user.id, mb.limited_card_id,
            )
            return

        existing_card = await session.scalar(
            select(UserCards.id).where(
                UserCards.user_id == user.id,
                UserCards.card_id == card.id,
                UserCards.shiny.is_(False),
            )
        )

        if existing_card:
            extra_yen = random.randint(
                mb.limited_card_compensation_min,
                mb.limited_card_compensation_max,
            )
            user.balance += extra_yen

            rewards.append(
                f"🎉 ЛИМИТИРОВАННАЯ КАРТА: <b>{card.name}</b> (уже есть)"
            )
            rewards.append(
                f"💰 <b>{extra_yen}</b> ¥ <i>(компенсация)</i>"
            )

            logger.info(
                "Лимитированная карта уже была у (%s), выдана компенсация %s¥",
                user.id, extra_yen,
            )
            return

        user.inventory.append(
            UserCards(
                user_id=user.id,
                card_id=card.id,
                shiny=False,
                level=1,
            )
        )

        rewards.append(f"🎉 ЛИМИТИРОВАННАЯ КАРТА: <b>{card.name}</b>!")

        logger.info(
            "Выдана лимитированная карта: user=%s card=%s (%s)",
            user.id, card.id, card.name,
        )

    @staticmethod
    def _add_yens(user, amount: int) -> None:
        """Начисляет пользователю йены (в рамках текущей сессии)."""
        user.balance += amount
        logger.debug("Начислены йены: user=%s amount=%s", user.id, amount)

    @staticmethod
    def _format_reward(reward, amount: int) -> str:
        """Формирует текст описания выпавшей награды."""
        emoji, one, two, five = REWARD_TITLES.get(
            reward.code, ("📦", reward.code, reward.code, reward.code)
        )
        return f"{emoji} <b>{amount}</b> {plural(amount, one, two, five)}"

    async def _give_reward(
        self, session, user, reward, rewards: list[str]
    ) -> None:
        """Выдаёт награду из таблицы дропа таинственного ящика (в текущей сессии)."""
        code = reward.code
        amount = random.randint(reward.min, reward.max)

        if code == LIMITED_CARD_CODE:
            await self._try_give_limited_card(session, user, rewards)
            return

        if code == YENS_CODE:
            self._add_yens(user, amount)
        else:
            item = await ItemRepository(session).find_by_code(code)

            if item is None:
                logger.warning(
                    "Не удалось выдать награду %r пользователю (%s) — "
                    "проверьте config.mystery_box.rewards", code, user.id,
                )
                return

            await UserItemRepository(session).add_amount(user.id, item.id, amount)

        rewards.append(self._format_reward(reward, amount))

    @staticmethod
    def get_mystery_box_info() -> str:
        """Описание наград таинственного ящика для сообщения магазина."""
        lines = []

        for reward in config.mystery_box.rewards:
            chance = round(reward.chance * 100, 2)
            chance = int(chance) if chance.is_integer() else chance

            amount = (
                f" ({reward.min}-{reward.max})"
                if reward.min != reward.max else ""
            )

            name = REWARD_NAMES.get(reward.code, f"📦 {reward.code}")

            lines.append(f"<p><b>{name}</b>{amount} - <i>{chance}%</i></p>")

        return "\n".join(lines)

    async def open_mystery_box(self, user_id: int) -> str:
        """Открывает таинственный ящик и выдаёт все выпавшие награды."""
        mb = config.mystery_box
        rewards: list[str] = []

        async with self.session() as session:
            user = await UserRepository(session).find_by_id(user_id)

            if user is None:
                raise LookupError(f"Пользователь с id={user_id} не найден")

            for reward in mb.rewards:
                if random.random() < reward.chance:
                    await self._give_reward(session, user, reward, rewards)

            if not rewards:
                await self._give_reward(session, user, mb.fallback_reward, rewards)

        logger.info(
            "Таинственный ящик открыт: user=%s награды=%s", user_id, rewards
        )

        return (
            "📦 Таинственный ящик открыт!\n\n"
            + ("\n".join(rewards) if rewards else "<i>Пусто...</i>")
        )
