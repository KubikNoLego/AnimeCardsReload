from pydantic import BaseModel, Field


class PvPCardSnapshot(BaseModel):
    """Снимок карты в слоте PvP-колоды.

    Хранит достаточно данных, чтобы история матча корректно отображалась
    даже если карта, её умение или параметры позже изменятся.
    """

    user_card_id: int
    card_id: int
    card_name: str

    rarity_id: int
    rarity_name: str

    shiny: bool

    #: Исходная стоимость карты в йенах (до боевых эффектов).
    base_value: int
    #: Итоговая боевая стоимость после применения эффектов раунда.
    final_value: int

    ability_id: int | None = None
    ability_name: str | None = None


class PvPDeckSnapshot(BaseModel):
    """Зафиксированный снимок колоды игрока на момент постановки в очередь.

    Пустые слоты просто отсутствуют в ``cards``; их стоимость равна 0.
    """

    cards: list[PvPCardSnapshot] = Field(default_factory=list)

    @property
    def value(self) -> int:
        """Стоимость колоды в йенах: сумма исходных стоимостей карт."""
        return sum(card.base_value for card in self.cards)

    def card_for_rarity(self, rarity_id: int) -> PvPCardSnapshot | None:
        return next(
            (card for card in self.cards if card.rarity_id == rarity_id),
            None,
        )
