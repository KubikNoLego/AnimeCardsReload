"""Открытие стандартного баннера и подготовка карточки для отправки."""

import logging
from html import escape
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from animecards.backend.bot.models.opencard import (
    Card as CardPayload,
    OpenCardClientRequest,
    Pity,
    Rarity,
    RarityKey,
)
from animecards.services.abstract import Service
from animecards.services.clients.opencards import OpenCardServiceClient
from animecards.services.GachaExampleService import GachaExampleService
from animecards.config_reader import config
from animecards.database.models import BannerPity
from animecards.database.repositories import (
    BannerPityRepository,
    BannerRepository,
)

logger = logging.getLogger(__name__)


class CardService(Service):
    """Открывает одну карту стандартного баннера и рендерит картинку."""

    PITY_FIELDS = (("ssr", "SSR"), ("sr", "SR"), ("s", "S"))

    FALLBACK_RARITY_KEY = RarityKey.C

    RARITY_KEY_BY_ID = dict(ssr=5, sr=4, s=3, b=2, c=1)

    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        client: OpenCardServiceClient | None = None,
    ) -> None:
        super().__init__(sessionmaker)
        self.client = client or OpenCardServiceClient()
        self.gacha = GachaExampleService(sessionmaker)

    async def get_card_picture(self, user_id: int) -> tuple[bytes, str]:
        """Открывает баннер и возвращает ``(картинка, подпись)``."""
        logger.info("Открытие стандартного баннера: user=%s", user_id)

        # Ролл редкости, пити, шайни, выдача в инвентарь и начисление йен.
        card, shiny, awarded = await self.gacha.open_standard_banner(user_id)

        async with self.session() as session:
            banner = await BannerRepository(session).find_by_id(
                self.gacha.STANDARD_BANNER_ID)
            pity = await BannerPityRepository(session).get_or_create(
                user_id, self.gacha.STANDARD_BANNER_ID)

            request = self._build_request(card, shiny, banner, pity)
            caption = self._build_caption(card, shiny, awarded)

        image = await self.client.get_cards_picture(request)

        logger.info("Карточка открытия отправлена на рендер: user=%s", user_id)
        return image, caption

    def _build_request(self, card, shiny: bool, banner, pity: BannerPity) -> OpenCardClientRequest:
        """Собирает контекст шаблона open_card из выпавшей карты."""
        return OpenCardClientRequest(
            user_id=pity.user_id,
            banner_name=banner.name if banner else "Стандартный баннер",
            cards=[self._build_card(card, shiny)],
            rarities=[self._build_rarity(card)],
            pities=self._build_pities(pity),
        )

    def _build_card(self, card, shiny: bool) -> CardPayload:
        """Одна карточка на изображении, дублей у одиночного открытия нет."""
        return CardPayload(
            image=self._resolve_image(card, shiny),
            name=card.name,
            amount=1,
            shiny=shiny,
        )

    def _build_rarity(self, card) -> Rarity:
        """Редкость выпавшей карты, amount всегда 1 при одиночном открытии."""
        return Rarity(
            key=self._rarity_key(card.rarity),
            amount=1,
            name=card.rarity.name,
        )

    def _build_pities(self, pity: BannerPity) -> list[Pity]:
        """Прогресс гарантов: текущее из BannerPity, порог из конфига."""
        limits = config.game.pity

        return [
            Pity(
                name=label,
                current=getattr(pity, field, 0),
                maximum=getattr(limits, field),
            )
            for field, label in self.PITY_FIELDS
        ]

    def _rarity_key(self, rarity) -> RarityKey:
        """Приводит редкость из БД к CSS-ключу шаблона.
        Сначала пробуем совпадение по имени (SSR, SR, ...), затем по id из
        RARITY_KEY_BY_ID, иначе резервный ключ.
        """
        name = (rarity.name or "").strip().lower()

        try:
            return RarityKey(name)
        except ValueError:
            pass

        for key, rarity_id in self.RARITY_KEY_BY_ID.items():
            if rarity.id == rarity_id:
                return RarityKey(key)

        logger.warning(
            "Не определён CSS-ключ редкости: id=%s name=%r, используем %s",
            rarity.id, rarity.name, self.FALLBACK_RARITY_KEY.value)
        return self.FALLBACK_RARITY_KEY

    @staticmethod
    def _resolve_image(card, shiny: bool) -> Path:
        """Путь к файлу карты с откатом на обычную версию.
        Card.icon_path возвращает ValueError объектом вместо raise, поэтому
        результат проверяется явно.
        """
        image = card.icon_path(shiny)

        if isinstance(image, ValueError):
            logger.warning(
                "Нет шайни-версии карты id=%s, используем обычную", card.id)
            image = card.icon_path(False)

        return Path(image)

    # ------------------------------------------------------------------
    #  Подпись к картинке
    # ------------------------------------------------------------------
    def _build_caption(self, card, shiny: bool, awarded: int) -> str:
        """Формирует текст о выпавшей карте.
        HTMLShot рендерит без autoescape, поэтому подпись экранируется
        вручную: Telegram парсит в ней HTML-разметку.
        """
        name = escape(card.name)
        verse = escape(card.verse.pretty_name)
        rarity = escape(card.rarity.name)
        price = card.price(shiny)
        shiny_line = "\n✨ <b>Shiny!</b>" if shiny else ""

        return (
            f"🎴 Получена карта: <b>{name}</b>{shiny_line}\n"
            f"\n"
            f"🌐 Вселенная: <i>{verse}</i>\n"
            f"🎨 Редкость: <b>{rarity}</b>\n"
            f"💰 Ценность: <b>{price}</b> ¥\n"
            f"➕ Начислено: <b>{awarded}</b> ¥"
        )
