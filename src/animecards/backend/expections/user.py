from .base import AnimeCardsError


class UserError(AnimeCardsError):
    """Ошибки связаные с пользователем"""


class UserNotFound(UserError):
    def __init__(self, user_id: int = "?"):
        self.user_id = user_id
        super().__init__(f"Пользователь ({user_id}) не найден.")
