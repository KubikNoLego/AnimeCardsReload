"""Баннеры, их пул карт и счётчики гарантированных дропов."""

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .paths import BANNERS_DIR

if TYPE_CHECKING:
    from .cards import Card


class BannerCard(Base):
    """Карта, входящая в пул баннера."""

    __tablename__ = "banner_cards"
    __table_args__ = (
        UniqueConstraint("banner_id", "card_id", name="uq_banner_cards_banner_card"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    banner_id: Mapped[int] = mapped_column(
        ForeignKey("banners.id", ondelete="CASCADE")
    )
    card_id: Mapped[int] = mapped_column(ForeignKey("cards.id"))

    banner: Mapped["Banner"] = relationship("Banner", back_populates="cards")
    card: Mapped["Card"] = relationship("Card", lazy="selectin")


class Banner(Base):
    """Баннер, из которого игрок открывает карты."""

    __tablename__ = "banners"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    image: Mapped[str | None] = mapped_column(String, default=None)

    verse_id: Mapped[int | None] = mapped_column(ForeignKey("verses.id"))

    cards: Mapped[list["BannerCard"]] = relationship(
        "BannerCard", back_populates="banner", lazy="selectin"
    )
    pities: Mapped[list["BannerPity"]] = relationship(
        "BannerPity", back_populates="banner"
    )

    @property
    def image_path(self) -> str | None:
        if not self.image:
            return None

        return str(BANNERS_DIR / self.image)


class BannerPity(Base):
    """Счётчик открытий без карты нужной редкости."""

    __tablename__ = "banner_pities"
    __table_args__ = (
        UniqueConstraint("user_id", "banner_id", name="uq_banner_pities_user_banner"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    banner_id: Mapped[int] = mapped_column(
        ForeignKey("banners.id", ondelete="CASCADE"), nullable=False
    )

    ssr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    s: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    banner: Mapped["Banner"] = relationship("Banner", back_populates="pities")

    def update(self) -> None:
        self.ssr += 1
        self.sr += 1
        self.s += 1
