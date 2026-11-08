"""Промокоды и история их использования."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, JSON_TYPE

if TYPE_CHECKING:
    from .users import User


class PromoUser(Base):
    """Факт использования промокода игроком."""

    __tablename__ = "promo_users"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    promo_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("promo_codes.id", ondelete="CASCADE"), primary_key=True
    )

    used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Promo(Base):
    """Промокод с наградой."""

    __tablename__ = "promo_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    promocode: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    reward: Mapped[dict] = mapped_column(JSON_TYPE, nullable=False)

    max_uses: Mapped[int | None]
    current_users: Mapped[int]
    expire_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    used_by: Mapped[list["User"]] = relationship(
        "User", back_populates="used_promos", secondary="promo_users"
    )

    @property
    def is_expired(self) -> bool:
        if self.expire_at is None:
            return False

        expire_at = self.expire_at
        if expire_at.tzinfo is None:
            expire_at = expire_at.replace(tzinfo=timezone.utc)

        return expire_at < datetime.now(timezone.utc)

    @property
    def is_limit_reached(self) -> bool:
        return self.max_uses is not None and self.max_uses <= self.current_users

    @property
    def is_active(self) -> bool:
        return not self.is_expired and not self.is_limit_reached
