from animecards.backend.expections.base import AnimeCardsError


class InvalidPvPDeckError(AnimeCardsError):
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
