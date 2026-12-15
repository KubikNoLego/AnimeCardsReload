"""Сезоны игры."""

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .banners import Banner
    from .season_results import SeasonResult


class Season(Base):
    """Соревновательный сезон с привязанным баннером."""

    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String)

    banner_id: Mapped[int] = mapped_column(ForeignKey("banners.id"), nullable=False)

    started_at: Mapped[date] = mapped_column(Date, index=True)
    ended_at: Mapped[date] = mapped_column(Date, index=True)

    #: Заполняется при идемпотентном завершении сезона (итоговая таблица
    #: и награды); ``NULL`` означает, что сезон ещё не обработан.
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    banner: Mapped[Banner] = relationship("Banner")
    results: Mapped[list[SeasonResult]] = relationship(
        back_populates="season", cascade="all, delete-orphan"
    )

    @property
    def active(self) -> bool:
        return self.started_at <= date.today() <= self.ended_at
