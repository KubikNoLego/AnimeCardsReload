from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy import (
    Enum as SQLEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from animecards.schemas.pvp import (
    PvPCardSnapshot,
    PvPDeckSnapshot,
    RoundEffectLog,
)

from .base import Base
from .types import PvpMatchStatus, PydanticType

if TYPE_CHECKING:
    from .cards import Rarity, UserCard
    from .users import User


class PvPDeck(Base):
    """Слот PvP-колоды игрока: одна редкость — одна карта или пустой слот."""

    __tablename__ = "pvp_decks"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    usercard_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_cards.id", ondelete="SET NULL"), nullable=True
    )
    rarity_id: Mapped[int] = mapped_column(ForeignKey("rarities.id"), nullable=False)

    user: Mapped[User] = relationship("User", back_populates="deck")
    usercard: Mapped[UserCard | None] = relationship(
        "UserCard", back_populates="deck", lazy="selectin"
    )
    rarity: Mapped[Rarity] = relationship("Rarity", back_populates="deck")

    __table_args__ = (
        UniqueConstraint("user_id", "rarity_id"),
        UniqueConstraint("usercard_id"),
    )


class PvPMatchQueue(Base):
    """Активный поиск соперника: игрок и зафиксированный снимок его колоды.

    Пока ``player2_id`` равно NULL, строка ожидает соперника. При подборе обе
    строки пары атомарно помечаются (``player2_id`` устанавливается
    условным UPDATE), после чего создаётся матч и строки удаляются.
    """

    __tablename__ = "pvp_queue"

    #: Часть уникальный индекс по ``player1_id`` действует только для
    #: активных поисков (``player2_id IS NULL``): игрок не может состоять
    #: в нескольких поисках одновременно.
    __table_args__ = (
        Index(
            "uq_pvp_queue_active_search",
            "player1_id",
            unique=True,
            sqlite_where=text("player2_id IS NULL"),
            postgresql_where=text("player2_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id"), nullable=False)

    player1_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)

    player1_value: Mapped[int] = mapped_column(nullable=False)
    player1_deck: Mapped[PvPDeckSnapshot] = mapped_column(
        PydanticType(PvPDeckSnapshot), nullable=False
    )

    player2_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    player2_value: Mapped[int | None] = mapped_column(nullable=True)
    player2_deck: Mapped[PvPDeckSnapshot | None] = mapped_column(
        PydanticType(PvPDeckSnapshot), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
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

    status: Mapped[PvpMatchStatus] = mapped_column(
        SQLEnum(PvpMatchStatus, name="pvp_match_status_enum"),
        default=PvpMatchStatus.IN_PROGRESS,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(),
        nullable=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        nullable=True,
    )

    rounds: Mapped[list[PvpMatchRound]] = relationship(
        back_populates="match",
        cascade="all, delete-orphan",
    )


class PvpMatchRound(Base):
    """Один раунд матча: сравнение слотов одинаковой редкости.

    Снимки карт могут отсутствовать (пустые слоты). Журнал эффектов
    хранит результаты проверок вероятностей и применения умений.
    """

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

    rarity_name: Mapped[str] = mapped_column(String(50), nullable=False)

    player1_card: Mapped[PvPCardSnapshot | None] = mapped_column(
        PydanticType(PvPCardSnapshot),
        nullable=True,
    )

    player2_card: Mapped[PvPCardSnapshot | None] = mapped_column(
        PydanticType(PvPCardSnapshot),
        nullable=True,
    )

    #: 1 или 2 — победитель раунда, ``None`` — ничья.
    winner_player: Mapped[int | None] = mapped_column(nullable=True)

    effects: Mapped[RoundEffectLog] = mapped_column(
        PydanticType(RoundEffectLog),
        nullable=False,
        default=RoundEffectLog,
    )

    match: Mapped[PvpMatch] = relationship(back_populates="rounds")

    __table_args__ = (UniqueConstraint("match_id", "rarity_id"),)
