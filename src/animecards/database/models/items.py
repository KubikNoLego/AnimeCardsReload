"""Предметы магазина и инвентарь игрока."""

from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, ForeignKey, Integer, String
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .paths import ITEMS_DIR

if TYPE_CHECKING:
    from .shop import DailyShopPurchase
    from .users import User


class ItemUseType(str, Enum):
    """Способ применения предмета."""

    AUTO = "auto"  # применяется автоматически
    ACTIVE = "active"  # игрок активирует, эффект сохраняется
    INSTANT = "instant"  # игрок использует, предмет сразу расходуется


class Item(Base):
    """Предмет, который можно купить или применить."""

    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String, default=None)
    icon: Mapped[str | None] = mapped_column(String)
    price: Mapped[int | None] = mapped_column(Integer, default=None)
    use_type: Mapped[ItemUseType] = mapped_column(
        SQLEnum(ItemUseType, name="item_use_type_enum"), nullable=False
    )

    user_items: Mapped[list[UserItem]] = relationship(
        "UserItem", back_populates="item"
    )
    daily_shop_purchases: Mapped[list[DailyShopPurchase]] = relationship(
        "DailyShopPurchase", back_populates="item"
    )

    @property
    def icon_path(self) -> str | None:
        if not self.icon:
            return None

        return str(ITEMS_DIR / self.icon)


class UserItem(Base):
    """Предмет в инвентаре игрока."""

    __tablename__ = "user_items"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("items.id", ondelete="CASCADE"), primary_key=True
    )

    amount: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped[User] = relationship("User", back_populates="items")
    item: Mapped[Item] = relationship(
        "Item", back_populates="user_items", lazy="selectin"
    )
