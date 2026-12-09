from enum import Enum

from pydantic import BaseModel, Field

from animecards.database.models.types import CardType


class PaginationState(BaseModel):
    page: int = Field(default=0, ge=0)
    per_page: int = Field(default=10, ge=1, le=100)

    @property
    def offset(self) -> int:
        return self.page * self.per_page


class OrderEnum(str, Enum):
    ASC = "asc"
    DESC = "desc"


class UserCardSortEnum(str, Enum):
    QUANTITY = "quantity"
    OBTAINED = "obtained"


class ItemSortEnum(str, Enum):
    QUANTITY = "quantity"
    OBTAINED = "obtained"


class TitleSortEnum(str, Enum):
    OBTAINED = "obtained"
    RARITY = "rarity"


class UserCardState(PaginationState):
    per_page: int = 1

    rarity: int | None = Field(default=None, ge=1)
    verse: int | None = Field(default=None, ge=1)
    card_type: CardType | None = Field(default=None)
    shiny: bool = Field(default=False)  # только shiny-карты

    sort_by: UserCardSortEnum = UserCardSortEnum.OBTAINED
    sort_order: OrderEnum = OrderEnum.DESC


class SeasonalCardState(UserCardState):
    """Состояние пагинации только по сезонным картам пользователя.

    Остальное наследуется от ``UserCardState`` (по одной карте на
    страницу, как в обычном инвентаре карт); ``card_type`` зафиксирован
    и выживает после сброса фильтров.
    """

    card_type: CardType = CardType.SEASONAL


class ItemState(PaginationState):
    sort_by: ItemSortEnum = ItemSortEnum.QUANTITY
    sort_order: OrderEnum = OrderEnum.DESC


class TitleState(PaginationState):
    per_page: int = 1
    rarity: int | None = Field(default=None, ge=1)

    sort_by: TitleSortEnum = TitleSortEnum.RARITY
    sort_order: OrderEnum = OrderEnum.DESC
