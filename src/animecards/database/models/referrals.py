"""Реферальные связи между игроками."""

from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Integer,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .users import User


class Referrals(Base):
    """Приглашённый игрок и награда за него."""

    __tablename__ = "referrals"
    __table_args__ = (
        UniqueConstraint("referral_id", name="uq_referrals_referral"),
        CheckConstraint("user_id != referral_id", name="ck_referrals_not_self"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    referral_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )

    reward: Mapped[int] = mapped_column(Integer, default=0)
    claimed: Mapped[bool] = mapped_column(Boolean, default=False)

    referral: Mapped["User"] = relationship("User", foreign_keys=[referral_id])
    referrer: Mapped["User"] = relationship(
        "User", back_populates="referrals", foreign_keys=[user_id]
    )
