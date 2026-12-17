"""Промокоды и история их использования."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from animecards.database.models.types import PydanticType
from animecards.schemas.promo import PromoReward

from .base import JSON_TYPE, Base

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

    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    reward: Mapped[PromoReward] = mapped_column(
        PydanticType(PromoReward), nullable=False
    )

    max_uses: Mapped[int | None]
    current_uses: Mapped[int] = mapped_column(Integer, default=0)
    expire_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    used_by: Mapped[list[User]] = relationship(
        "User", back_populates="used_promos", secondary="promo_users"
    )

    @property
    def is_expired(self) -> bool:
        if self.expire_at is None:
            return False

        expire_at = self.expire_at
        if expire_at.tzinfo is None:
            expire_at = expire_at.replace(tzinfo=UTC)

        return expire_at < datetime.now(UTC)

    @property
    def is_limit_reached(self) -> bool:
        return self.max_uses is not None and self.max_uses <= self.current_uses

    @property
    def is_active(self) -> bool:
        return not self.is_expired and not self.is_limit_reached
