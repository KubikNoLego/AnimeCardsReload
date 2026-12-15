"""Карты, их редкости, вселенные и карты игроков."""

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
from sqlalchemy import (
    Enum as SQLEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .paths import CARDS_DIR
from .types.enums import CardType

if TYPE_CHECKING:
    from .abilities import CardAbility
    from .pvp import PvPDeck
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

    #: Умение карты для PvP (не более одного на карту).
    ability_id: Mapped[int | None] = mapped_column(
        ForeignKey("card_abilities.id", ondelete="SET NULL"),
        nullable=True,
        default=None,
    )

    verse: Mapped[Verse] = relationship(
        "Verse", back_populates="cards", lazy="selectin"
    )
    rarity: Mapped[Rarity] = relationship(
        "Rarity", back_populates="cards", lazy="selectin"
    )
    ability: Mapped[CardAbility | None] = relationship(
        back_populates="cards", lazy="selectin"
    )
    owners: Mapped[list[UserCard]] = relationship("UserCard", back_populates="card")

    @property
    def has_shiny(self) -> bool:
        return self.shiny_icon is not None

    def is_ability_available(self, shiny: bool) -> bool:
        """Активно ли умение карты на данном экземпляре.

        Умение PvP-карты открывается только на shiny-экземпляре, если карта
        вообще может быть shiny (имеет shiny-версию). Карта без shiny-версии
        всегда считает умение доступным.
        """
        if not self.has_shiny:
            return True
        return shiny

    def price(self, shiny: bool) -> int:
        return self.value if not shiny else int(self.value * 1.5)

    def icon_path(self, shiny: bool = False) -> str:
        if shiny:
            if self.shiny_icon is None:
                raise ValueError(f"Карта {self.id} не имеет шайни версии")
            icon = self.shiny_icon
        else:
            icon = self.icon

        return str(CARDS_DIR / self.verse.name / icon)


class Rarity(Base):
    """Редкость карты."""

    __tablename__ = "rarities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    drop_rate: Mapped[int] = mapped_column(nullable=False, default=100)
    luck_multiplier: Mapped[float] = mapped_column(default=1.0)
    value: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    cards: Mapped[list[Card]] = relationship("Card", back_populates="rarity")
    deck: Mapped[list[PvPDeck]] = relationship("PvPDeck", back_populates="rarity")
    titles: Mapped[list[Title]] = relationship("Title", back_populates="rarity")


class Verse(Base):
    """Вселенная (аниме-тайтл), к которой относятся карты."""

    __tablename__ = "verses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False)
    daily: Mapped[bool] = mapped_column(Boolean, default=False)

    cards: Mapped[list[Card]] = relationship("Card", back_populates="verse")

    @property
    def pretty_name(self) -> str:
        return f"„ {self.name} “"


class UserCard(Base):
    """Экземпляр карты в инвентаре игрока."""

    __tablename__ = "user_cards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE")
    )
    card_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cards.id", ondelete="CASCADE")
    )

    shiny: Mapped[bool] = mapped_column(Boolean, default=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    obtained_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), nullable=False
    )

    user: Mapped[User] = relationship("User", back_populates="inventory")
    card: Mapped[Card] = relationship("Card", back_populates="owners", lazy="selectin")
    deck: Mapped[PvPDeck] = relationship("PvPDeck", back_populates="usercard")

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "card_id",
            name="uq_user_card",
        ),
    )
