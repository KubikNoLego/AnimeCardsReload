from .base import AnimeCardsError


class EconomyError(AnimeCardsError):
    """Экономические ошибки"""


class InsufficientFundsError(EconomyError):
    def __init__(
        self,
        required: int,
        available: int,
    ) -> None:
        self.required = required
        self.available = available

        super().__init__(
            f"Недостаточно валюты: "
            f"требуется {required}, доступно {available}."
        )