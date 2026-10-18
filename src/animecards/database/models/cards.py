"""Карты, их редкости, вселенные и карты игроков."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum as SQLEnum,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .enums import CardType
from .paths import CARDS_DIR

if TYPE_CHECKING:
    from .titles import Title
    from .users import User


class Card(Base):
    """Карта аниме-персонажа."""

    __tablename__ = "cards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(nullable=False)
    value: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    card_type: Mapped[CardType] = mapped_column(
        SQLEnum(CardType, name="card_type_enum"),
        default=CardType.STANDARD,
        nullable=False,
    )

    verse_id: Mapped[int] = mapped_column(ForeignKey("verses.id"))
    rarity_id: Mapped[int] = mapped_column(ForeignKey("rarities.id"))

    icon: Mapped[str]
    shiny_icon: Mapped[str | None]
    droppable: Mapped[bool]

    verse: Mapped["Verse"] = relationship(
        "Verse", back_populates="cards", lazy="selectin"
    )
    rarity: Mapped["Rarity"] = relationship(
        "Rarity", back_populates="cards", lazy="selectin"
    )
    owners: Mapped[list["UserCards"]] = relationship(
        "UserCards", back_populates="card"
    )

    @property
    def has_shiny(self) -> bool:
        return self.shiny_icon is not None

    def price(self, shiny: bool) -> int:
        return self.value if not shiny else int(self.value * 1.5)

    def icon_path(self, shiny: bool = False) -> ValueError | str:
        if shiny:
            if self.shiny_icon is None:
                return ValueError(f"Карта {self.id} не имеет шайни версии")
            icon = self.shiny_icon
        else:
            icon = self.icon

        return str(CARDS_DIR / self.verse.name / icon)

    def format(self, shiny: bool = False) -> ValueError | str:
        if not self.has_shiny and shiny:
            return ValueError(f"Карта {self.id} не имеет шайни версии")

        text = (
            f"<b>{self.name}</b>\n"
            f"\n"
            f"🌐 Вселенная: <i>{self.verse.pretty_name}</i>\n"
            f"🎨 Редкость: <b>{self.rarity.name}</b>\n"
            f"💰 Ценность: <b>{self.price(shiny)}</b> ¥\n"
            f"🗂️ Тип: <i>{self.card_type.value}</i>\n"
        )
        return text if not shiny else text + "✨ Shiny"


class Rarity(Base):
    """Редкость карты."""

    __tablename__ = "rarities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    drop_rate: Mapped[int] = mapped_column(nullable=False, default=100)
    luck_multiplier: Mapped[float] = mapped_column(default=1.0)
    value: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    cards: Mapped[list["Card"]] = relationship("Card", back_populates="rarity")
    titles: Mapped[list["Title"]] = relationship("Title", back_populates="rarity")


class Verse(Base):
    """Вселенная (аниме-тайтл), к которой относятся карты."""

    __tablename__ = "verses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    daily: Mapped[bool] = mapped_column(Boolean, default=False)

    cards: Mapped[list["Card"]] = relationship("Card", back_populates="verse")

    @property
    def pretty_name(self) -> str:
        return f"„ {self.name} “"


class UserCards(Base):
    """Экземпляр карты в инвентаре игрока."""

    __tablename__ = "usercards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE")
    )
    card_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cards.id", ondelete="CASCADE")
    )

    shiny: Mapped[bool] = mapped_column(Boolean, default=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    obtained_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="inventory")
    card: Mapped["Card"] = relationship(
        "Card", back_populates="owners", lazy="selectin"
    )
