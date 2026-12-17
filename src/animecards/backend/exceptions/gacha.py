from .base import AnimeCardsError


class GachaError(AnimeCardsError):
    """Ошибки гачи и баннеров"""


class BannerNotFoundError(GachaError):
    def __init__(self, banner_id: int) -> None:
        self.banner_id = banner_id
        super().__init__(f"Баннер с id={banner_id} не найден")


class InvalidOpenAmountError(GachaError):
    def __init__(self, amount: int) -> None:
        self.amount = amount
        super().__init__("Количество открытий должно быть больше нуля")


class StandardBannerLimitError(GachaError):
    def __init__(self, amount: int) -> None:
        self.amount = amount
        super().__init__("Стандартный баннер можно открыть только один раз")


class StandardBannerCooldownError(GachaError):
    def __init__(self) -> None:
        super().__init__("Стандартный баннер пока недоступен")
