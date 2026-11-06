"""Кланы: состав, приглашения и рейтинг."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

if TYPE_CHECKING:
    from .users import User


class ClanMember(Base):
    """Участник клана."""

    __tablename__ = "clan_members"

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
        unique=True,
    )
    clan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("clans.id", ondelete="CASCADE"), primary_key=True
    )

    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    is_leader: Mapped[bool] = mapped_column(Boolean, default=False)
    contribution: Mapped[int] = mapped_column(Integer, default=0)
    season_contribution: Mapped[int] = mapped_column(Integer, default=0)

    user: Mapped["User"] = relationship("User", back_populates="clan_member")
    clan: Mapped["Clan"] = relationship(
        "Clan", back_populates="members", lazy="selectin"
    )


class ClanInvitation(Base):
    """Приглашение игрока в клан."""

    __tablename__ = "clan_invitations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    clan_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("clans.id", ondelete="CASCADE")
    )
    sender_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))
    receiver_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))

    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )

    clan: Mapped["Clan"] = relationship("Clan", back_populates="invitations")
    sender: Mapped["User"] = relationship("User", foreign_keys=[sender_id])
    receiver: Mapped["User"] = relationship("User", foreign_keys=[receiver_id])


class Clan(Base):
    """Клан игроков."""

    __tablename__ = "clans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    balance: Mapped[int] = mapped_column(Integer, default=0)

    leader_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id"))

    leader: Mapped["User"] = relationship("User", foreign_keys=[leader_id])
    members: Mapped[list["ClanMember"]] = relationship(
        "ClanMember",
        back_populates="clan",
        lazy="selectin",
        cascade="all, delete-orphan",
    )
    invitations: Mapped[list["ClanInvitation"]] = relationship(
        "ClanInvitation", back_populates="clan", cascade="all, delete-orphan"
    )

    @property
    def season_balance(self) -> int:
        return sum(member.season_contribution for member in self.members)
