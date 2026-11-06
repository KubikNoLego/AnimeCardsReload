"""Обмены картами между игроками."""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Trade(Base):
    """Предложение обмена: карта игрока на карту партнёра."""

    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    # В исходной схеме эти колонки допускают NULL, поэтому Mapped[int | None]
    user_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id"))
    card_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("cards.id"))

    partner_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id"), nullable=True, default=None
    )
    partner_card: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("cards.id"), nullable=True, default=None
    )
    partner_added_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), default=None
    )
