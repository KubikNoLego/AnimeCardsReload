"""Титулы игроков и их бонусы."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .types import PydanticType

from .base import Base
from animecards.schemas.titles import TitleBuffs

if TYPE_CHECKING:
    from .cards import Rarity
    from .users import Profile, User


class Title(Base):
    """Титул, дающий игроку постоянные бонусы."""

    __tablename__ = "titles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    title: Mapped[str] = mapped_column(String, nullable=False)
    buffs: Mapped["TitleBuffs"] = mapped_column(PydanticType(TitleBuffs), nullable=False)

    rarity_id: Mapped[int] = mapped_column(Integer, ForeignKey("rarities.id"))

    droppable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    rarity: Mapped["Rarity"] = relationship(
        "Rarity", back_populates="titles", lazy="selectin"
    )
    owners: Mapped[list["Profile"]] = relationship(
        "Profile", back_populates="title"
    )
    users: Mapped[list["UserTitle"]] = relationship(
        "UserTitle", back_populates="title"
    )

    def get_buff(self, buff: str) -> int | float | None:
        return self.buffs[buff]

    @property
    def time_skip(self) -> float | None:
        return self.buffs.time_skip

    @property
    def yen_boost(self) -> float | None:
        return self.buffs.yen_boost

    @property
    def luck_boost(self) -> float | None:
        return self.buffs.luck_boost

    @property
    def shiny_boost(self) -> float | None:
        return self.buffs.luck_boost

    @property
    def name(self) -> str:
        return f"「 {self.title} 」"


class UserTitle(Base):
    """Титул, полученный игроком."""

    __tablename__ = "user_titles"
    __table_args__ = (
        UniqueConstraint("user_id", "title_id", name="uq_user_titles_user_title"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE")
    )
    title_id: Mapped[int] = mapped_column(
        ForeignKey("titles.id", ondelete="CASCADE")
    )

    obtained_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="titles")
    title: Mapped["Title"] = relationship(
        "Title", back_populates="users", lazy="selectin"
    )
