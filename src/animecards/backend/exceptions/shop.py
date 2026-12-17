from .base import AnimeCardsError


class ShopError(AnimeCardsError):
    """Ошибки магазина"""


class ShopItemNotFoundError(ShopError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__("Такого предмета нет в магазине")


class ItemNotAvailableError(ShopError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__("Этот предмет сейчас не продаётся")


class PriceChangedError(ShopError):
    def __init__(self, shown_price: int, actual_price: int) -> None:
        self.shown_price = shown_price
        self.actual_price = actual_price
        super().__init__("Цена предмета изменилась, откройте магазин заново")


class ItemAlreadyPurchasedError(ShopError):
    def __init__(self, item_id: int) -> None:
        self.item_id = item_id
        super().__init__("Этот предмет уже был куплен вами сегодня")
