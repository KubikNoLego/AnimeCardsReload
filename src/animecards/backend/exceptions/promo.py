from .base import AnimeCardsError


class PromoError(AnimeCardsError):
    """Ошибки промокодов"""


class PromocodeNotFound(PromoError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"Промокод «{code}» не найден.")


class PromocodeAlreadyUsed(PromoError):
    def __init__(self) -> None:
        super().__init__("Промокод уже использован")


class PromocodeUseError(PromoError):
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)
