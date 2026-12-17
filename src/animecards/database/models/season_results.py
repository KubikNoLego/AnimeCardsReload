"""Итоговая таблица и награды за завершённые PvP-сезоны."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from animecards.schemas.pvp import SeasonRewardSummary

from .base import Base
from .types import PydanticType

if TYPE_CHECKING:
    from .seasons import Season
    from .users import User


class SeasonResult(Base):
    """Зафиксированный итог игрока в завершённом сезоне.

    Фиксируется при завершении сезона и не зависит от последующих
    изменений пользовательской статистики. Повторное завершение сезона
    не создаёт новых записей (см. ``Season.finished_at``).
    """

    __tablename__ = "season_results"
    __table_args__ = (
        UniqueConstraint("season_id", "user_id", name="uq_season_results_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    season_id: Mapped[int] = mapped_column(
        ForeignKey("seasons.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )

    place: Mapped[int] = mapped_column(Integer, nullable=False)
    wins: Mapped[int] = mapped_column(Integer, nullable=False)

    reward: Mapped[SeasonRewardSummary] = mapped_column(
        PydanticType(SeasonRewardSummary), nullable=False
    )

    awarded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    awarded_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    season: Mapped[Season] = relationship(back_populates="results")
    user: Mapped[User] = relationship(back_populates="season_results")
