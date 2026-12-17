"""Умения карт для PvP-матчей."""

from typing import TYPE_CHECKING

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from animecards.schemas.pvp import CardEffectConfig

from .base import Base
from .types import PydanticType

if TYPE_CHECKING:
    from .cards import Card


class CardAbility(Base):
    """Умение карты: вероятность срабатывания и эффект задаются конфигом эффекта.

    У карты может быть не более одного умения (внешний ключ ``ability_id``
    на стороне карты); одно умение может использоваться несколькими картами.
    """

    __tablename__ = "card_abilities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)

    effect: Mapped[CardEffectConfig] = mapped_column(
        PydanticType(CardEffectConfig), nullable=False
    )

    cards: Mapped[list[Card]] = relationship(back_populates="ability")
