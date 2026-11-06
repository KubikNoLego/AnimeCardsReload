"""PvP: очередь поиска соперников и боевые колоды."""

from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .cards import Card
    from .users import User


class PvPSearchQueue(Base):
    """Игрок, ожидающий соперника для PvP."""

    __tablename__ = "pvp_search_queue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    deck_value: Mapped[int] = mapped_column(Integer, nullable=False)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    user: Mapped["User"] = relationship("User")


class BattleInventory(Base):
    """Боевая колода игрока из пяти карт разных редкостей."""

    __tablename__ = "battle_inventories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )

    common_id: Mapped[int | None] = mapped_column(ForeignKey("cards.id"))
    uncommon_id: Mapped[int | None] = mapped_column(ForeignKey("cards.id"))
    mythic_id: Mapped[int | None] = mapped_column(ForeignKey("cards.id"))
    legend_id: Mapped[int | None] = mapped_column(ForeignKey("cards.id"))
    hrono_id: Mapped[int | None] = mapped_column(ForeignKey("cards.id"))

    common: Mapped["Card | None"] = relationship(
        "Card", foreign_keys=[common_id], lazy="selectin"
    )
    uncommon: Mapped["Card | None"] = relationship(
        "Card", foreign_keys=[uncommon_id], lazy="selectin"
    )
    mythic: Mapped["Card | None"] = relationship(
        "Card", foreign_keys=[mythic_id], lazy="selectin"
    )
    legend: Mapped["Card | None"] = relationship(
        "Card", foreign_keys=[legend_id], lazy="selectin"
    )
    hrono: Mapped["Card | None"] = relationship(
        "Card", foreign_keys=[hrono_id], lazy="selectin"
    )

    user: Mapped["User"] = relationship(
        "User", back_populates="battle_inventory", lazy="selectin"
    )

    @property
    def cards(self) -> list["Card"]:
        return [
            card
            for card in (self.common, self.uncommon, self.mythic, self.legend, self.hrono)
            if card
        ]

    @property
    def total_cards_count(self) -> int:
        return len(self.cards)

    @property
    def is_full(self) -> bool:
        return self.total_cards_count == 5
