class AnimeCardsError(Exception):

    def __init__(
        self,
        message: str = "Произошла неожиданная ошибка",
    ) -> None:
        self.message = message
        super().__init__(message)