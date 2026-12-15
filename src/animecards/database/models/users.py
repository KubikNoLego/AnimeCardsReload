"""Игроки, их профили, VIP-подписки и статистика по сезонам."""

from datetime import datetime
from time import timezone
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .referrals import Referral

if TYPE_CHECKING:
    from .backgrounds import Background
    from .cards import UserCard
    from .items import Item, UserItem
    from .promos import Promo
    from .pvp import PvPDeck
    from .season_results import SeasonResult
    from .seasons import Season
    from .shop import DailyShopPurchase
    from .titles import Title, UserTitle


class User(Base):
    """Игрок Telegram."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(32), default=None)
    name: Mapped[str]

    next_open_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    balance: Mapped[int] = mapped_column(Integer, default=0)
    wins: Mapped[int] = mapped_column(Integer, default=0)

    inventory: Mapped[list[UserCard]] = relationship(
        "UserCard", back_populates="user", lazy="selectin"
    )
    items: Mapped[list[UserItem]] = relationship(
        "UserItem",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    titles: Mapped[list[UserTitle]] = relationship(
        "UserTitle",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    profile: Mapped[Profile] = relationship(
        "Profile", back_populates="owner", lazy="selectin"
    )
    vip: Mapped[VipSubscription] = relationship(
        "VipSubscription", back_populates="user", lazy="selectin", uselist=False
    )

    referrals: Mapped[list[Referral]] = relationship(
        "Referral",
        back_populates="referrer",
        foreign_keys=[Referral.user_id],
        lazy="selectin",
    )
    used_promos: Mapped[list[Promo]] = relationship(
        "Promo", back_populates="used_by", secondary="promo_users"
    )

    daily_shop_purchases: Mapped[list[DailyShopPurchase]] = relationship(
        "DailyShopPurchase", back_populates="user", lazy="selectin"
    )

    seasons: Mapped[list[UserSeason]] = relationship(
        "UserSeason", back_populates="user"
    )

    season_results: Mapped[list[SeasonResult]] = relationship(back_populates="user")

    deck: Mapped[list[PvPDeck]] = relationship("PvPDeck", back_populates="user")

    @property
    def today_shop_purchases(self) -> set[Item]:
        today = datetime.now(timezone.utc).date()
        return {
            purchase.item
            for purchase in self.daily_shop_purchases
            if purchase.shop_date == today
        }

    @property
    def unlocked_titles(self) -> list[Title]:
        return [user_title.title for user_title in self.titles]


class VipSubscription(Base):
    """VIP-подписка игрока."""

    __tablename__ = "vip_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    start_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    end_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped[User] = relationship("User", back_populates="vip", lazy="selectin")


class Profile(Base):
    """Профиль игрока: титул, фон, статус и витринная карта."""

    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        primary_key=True,
    )

    title_id: Mapped[int | None] = mapped_column(ForeignKey("titles.id"), default=None)
    title: Mapped[Title | None] = relationship(
        "Title", back_populates="owners", lazy="selectin"
    )

    background_id: Mapped[int | None] = mapped_column(
        ForeignKey("backgrounds.id", ondelete="SET NULL"), default=None
    )
    background: Mapped[Background | None] = relationship(
        "Background", back_populates="profiles", lazy="selectin"
    )
    status: Mapped[str | None] = mapped_column(String(120), default=None)
    favorite_card_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_cards.id", ondelete="SET NULL"), default=None
    )
    favorite_card: Mapped[UserCard | None] = relationship("UserCard", lazy="selectin")
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    joined: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    owner: Mapped[User] = relationship(
        "User", back_populates="profile", lazy="selectin"
    )


class UserSeason(Base):
    """Результаты игрока в конкретном сезоне."""

    __tablename__ = "user_seasons"

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    season_id: Mapped[int] = mapped_column(
        ForeignKey("seasons.id", ondelete="CASCADE"), primary_key=True
    )

    balance: Mapped[int] = mapped_column(Integer, default=0)
    wins: Mapped[int] = mapped_column(Integer, default=0)
    contribution: Mapped[int] = mapped_column(Integer, default=0)
    opens: Mapped[int] = mapped_column(Integer, default=0)

    user: Mapped[User] = relationship("User", back_populates="seasons")
    season: Mapped[Season] = relationship("Season")
