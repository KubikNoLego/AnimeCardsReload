from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .types import PydanticType
from animecards.schemas.pvp import PvPCardSnapshot, PvPDeckSnapshot

if TYPE_CHECKING:
    from .cards import UserCard, Rarity
    from .users import User


class PvPDeck(Base):

    __tablename__ = "pvp_decks"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    usercard_id: Mapped[int | None] = mapped_column(ForeignKey("user_cards.id", ondelete="SET NULL"), nullable=True)
    rarity_id: Mapped[int] = mapped_column(ForeignKey("rarities.id"), nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="deck")
    usercard: Mapped[Optional["UserCard"]] = relationship("UserCard", back_populates="deck", lazy="selectin")
    rarity: Mapped["Rarity"] = relationship("Rarity", back_populates="deck")

    __table_args__ = (
        UniqueConstraint("user_id", "rarity_id"),
        UniqueConstraint("usercard_id"),
    )

class PvPMatchQueue(Base):

    __tablename__ = "pvp_queue"

    id: Mapped[int] = mapped_column(primary_key=True)

    season_id: Mapped[int] = mapped_column(
        ForeignKey("seasons.id"),
        nullable=False
    )

    player1_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    player1_value: Mapped[int] = mapped_column(nullable=False)
    player1_deck: Mapped["PvPDeckSnapshot"] = mapped_column(
        PydanticType(PvPDeckSnapshot),
        nullable=False
    )

    player2_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True
    )

    player2_value: Mapped[int | None] = mapped_column(nullable=True)
    player2_deck: Mapped[PvPDeckSnapshot | None] = mapped_column(
        PydanticType(PvPDeckSnapshot),
        nullable=True
    )

class PvpMatch(Base): 
    __tablename__ = "pvp_matches"

    id: Mapped[int] = mapped_column(primary_key=True)

    season_id: Mapped[int] = mapped_column(
        ForeignKey("seasons.id"),
        nullable=False,
    )

    player1_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    player2_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    winner_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
    )

    player1_score: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
    )

    player2_score: Mapped[int] = mapped_column(
        default=0,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        nullable=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        nullable=True,
    )

    rounds: Mapped[list["PvpMatchRound"]] = relationship(
        back_populates="match",
        cascade="all, delete-orphan",
    )

class PvpMatchRound(Base):
    __tablename__ = "pvp_match_rounds"

    id: Mapped[int] = mapped_column(primary_key=True)

    match_id: Mapped[int] = mapped_column(
        ForeignKey("pvp_matches.id", ondelete="CASCADE"),
        nullable=False,
    )

    rarity_id: Mapped[int] = mapped_column(
        ForeignKey("rarities.id"),
        nullable=False,
    )

    player1_card: Mapped[PvPCardSnapshot] = mapped_column(
        PydanticType(PvPCardSnapshot),
        nullable=False,
    )

    player2_card: Mapped[PvPCardSnapshot] = mapped_column(
        PydanticType(PvPCardSnapshot),
        nullable=False,
    )

    match: Mapped["PvpMatch"] = relationship(back_populates="rounds")

    __table_args__ = (
        UniqueConstraint("match_id", "rarity_id"),
    )