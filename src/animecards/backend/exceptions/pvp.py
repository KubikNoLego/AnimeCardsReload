from animecards.backend.exceptions.base import AnimeCardsError


class PvPError(AnimeCardsError):
    """Базовая ошибка PvP-системы."""


class NoActiveSeasonError(PvPError):
    def __init__(self) -> None:
        super().__init__("Сейчас нет активного PvP-сезона")


class EmptyDeckError(PvPError):
    def __init__(self) -> None:
        super().__init__("Колода пуста: выбери хотя бы одну карту")


class CardNotOwnedError(PvPError):
    def __init__(self, usercard_id: int) -> None:
        self.usercard_id = usercard_id
        super().__init__("Этой карты нет в твоём инвентаре")


class NotSeasonalCardError(PvPError):
    def __init__(self, card_name: str) -> None:
        self.card_name = card_name
        super().__init__(f"Карту «{card_name}» нельзя ставить в PvP-колоду")


class CardAlreadyInDeckError(PvPError):
    def __init__(self, card_name: str) -> None:
        self.card_name = card_name
        super().__init__(f"Карта «{card_name}» уже стоит в колоде")


class AlreadyInQueueError(PvPError):
    def __init__(self) -> None:
        super().__init__("Ты уже состояешь в поиске соперника")


class NotInQueueError(PvPError):
    def __init__(self) -> None:
        super().__init__("Ты не состоишь в поиске соперника")


class InvalidPvPDeckError(PvPError):
    def __init__(
        self,
        missing_rarities: set[int],
        invalid_rarities: set[int],
    ) -> None:
        self.missing_rarities = missing_rarities
        self.invalid_rarities = invalid_rarities

        super().__init__(
            f"Неверная PvP колода: "
            f"отсутсвуют={missing_rarities}, "
            f"неверные={invalid_rarities}"
        )
