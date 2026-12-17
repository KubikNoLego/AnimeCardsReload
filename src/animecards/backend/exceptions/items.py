from .base import AnimeCardsError


class ItemError(AnimeCardsError):
    """Ошибки, связанные с предметами"""


class ItemNotFoundError(ItemError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"Предмет {code!r} не существует")
