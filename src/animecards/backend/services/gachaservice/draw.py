import logging
import random

from animecards.backend.exceptions import InvalidOpenAmountError
from animecards.backend.services.buffsservice import UserBuffs
from animecards.database.models.banners import BannerPity
from animecards.database.models.cards import Card, Rarity
from animecards.database.models.types import CardType

from .config import GachaConfig
from .results import CardResult, CardsResult

logger = logging.getLogger(__name__)


class GachaDrawService:
    def __init__(self, config: GachaConfig) -> None:
        self.config = config

    def draw(
        self,
        pool: list[Card],
        rarities: list[Rarity],
        pity: BannerPity,
        buffs: UserBuffs,
        amount: int,
    ) -> CardsResult:
        """Выбирает карты для указанного количества открытий."""
        if amount < 1:
            raise InvalidOpenAmountError(amount)

        if not pool:
            raise LookupError("Пул баннера пуст")

        rarity_map = {rarity.id: rarity for rarity in rarities}
        if not rarity_map:
            raise LookupError("Список редкостей пуст")

        selected_rarities = []

        for _ in range(amount):
            pity.update()
            selected_rarities.append(self.select_rarity(rarity_map, pity, buffs))

        cards = self.select_cards(pool, selected_rarities, buffs)

        logger.debug(
            "Результат гачи: %s",
            [(card.id, shiny) for card, shiny in cards],
        )

        return cards

    def select_rarity(
        self,
        rarities: dict[int, Rarity],
        pity: BannerPity,
        buffs: UserBuffs,
    ) -> Rarity:
        """Выбирает редкость с учётом гарантий и soft pity."""
        guaranteed_rarity = None

        if pity.ssr >= self.config.pity_ssr:
            pity.ssr = 0
            guaranteed_rarity = self.config.rarity_ssr

        elif pity.sr >= self.config.pity_sr:
            pity.sr = 0
            guaranteed_rarity = self.config.rarity_sr

        elif pity.s >= self.config.pity_s:
            pity.s = 0
            guaranteed_rarity = self.config.rarity_s

        if guaranteed_rarity is not None:
            try:
                return rarities[guaranteed_rarity]
            except KeyError as exc:
                raise LookupError(
                    f"Не найдена редкость для гарантии: {guaranteed_rarity}"
                ) from exc

        rarity = self.roll_rarity(rarities, pity, buffs)

        pity_fields = {
            self.config.rarity_ssr: "ssr",
            self.config.rarity_sr: "sr",
            self.config.rarity_s: "s",
        }

        pity_field = pity_fields.get(rarity.id)
        if pity_field is not None:
            setattr(pity, pity_field, 0)

        return rarity

    def roll_rarity(
        self,
        rarities: dict[int, Rarity],
        pity: BannerPity,
        buffs: UserBuffs,
    ) -> Rarity:
        """Случайный выбор редкости с учётом удачи и soft pity."""
        weights = []

        for rarity in rarities.values():
            multiplier = rarity.luck_multiplier
            weight = rarity.drop_rate * (1 + (buffs.luck - 1) * multiplier)

            if (
                rarity.id == self.config.rarity_ssr
                and pity.ssr >= self.config.soft_pity
            ):
                weight += (pity.ssr - self.config.soft_pity) * self.config.soft_step

            weights.append(weight)

        if any(weight < 0 for weight in weights) or sum(weights) <= 0:
            raise ValueError("Некорректные веса выпадения редкостей")

        return random.choices(
            list(rarities.values()),
            weights=weights,
            k=1,
        )[0]

    def select_cards(
        self,
        pool: list[Card],
        rarities: list[Rarity],
        buffs: UserBuffs,
    ) -> CardsResult:
        """Выбирает конкретные карты для выпавших редкостей."""
        result: list[CardResult] = []

        cards_by_rarity: dict[int, list[Card]] = {}

        for card in pool:
            cards_by_rarity.setdefault(card.rarity_id, []).append(card)

        for rarity in rarities:
            candidates = cards_by_rarity.get(rarity.id)

            if not candidates:
                raise LookupError(f"В пуле нет карт редкости {rarity.name}")

            if rarity.id == self.config.rarity_ssr:
                card = self.select_ssr(candidates)
            else:
                card = random.choice(candidates)

            shiny = (
                card.card_type == CardType.STANDARD
                and card.has_shiny
                and self.select_shiny(buffs)
            )

            result.append(CardResult(card=card, shiny=shiny))

            if buffs.duplicator and card.card_type == CardType.SEASONAL:
                result.append(CardResult(card=card, shiny=False))

        return CardsResult(cards=tuple(result))

    @staticmethod
    def select_ssr(candidates: list[Card]) -> Card:
        """Выбирает SSR с учётом сезонных и обычных карт."""
        seasonal = [card for card in candidates if card.card_type == CardType.SEASONAL]
        standard = [card for card in candidates if card.card_type != CardType.SEASONAL]

        if seasonal and standard:
            selected_pool = random.choice([seasonal, standard])
        else:
            selected_pool = seasonal or standard

        return random.choice(selected_pool)

    def select_shiny(self, buffs: UserBuffs) -> bool:
        chance = self.config.shiny_chance + buffs.shiny
        return random.random() < chance
