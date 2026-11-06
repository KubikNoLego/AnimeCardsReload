"""Ежедневный магазин и его покупки."""

from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Date, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .items import Item
    from .users import User


class DailyShopPurchase(Base):
    """Покупка предмета игроком в конкретный день."""

    __tablename__ = "daily_shop_purchases"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "item_id", "shop_date", name="uq_daily_shop_user_item_date"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    shop_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("items.id", ondelete="CASCADE"), nullable=False
    )

    user: Mapped["User"] = relationship(
        "User", back_populates="daily_shop_purchases"
    )
    item: Mapped["Item"] = relationship("Item", lazy="selectin")
