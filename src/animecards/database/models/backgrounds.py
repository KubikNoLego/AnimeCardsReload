"""Фоны профилей и баннеров."""

from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .paths import BACKGROUNDS_DIR

if TYPE_CHECKING:
    from .banners import Banner
    from .users import Profile, User


class Background(Base):
    """Фоновое изображение для профиля или баннера."""

    __tablename__ = "backgrounds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    image: Mapped[str] = mapped_column(String(255), nullable=False)

    profiles: Mapped[list["Profile"]] = relationship(
        "Profile", back_populates="background"
    )
    banners: Mapped[list["Banner"]] = relationship(
        "Banner", back_populates="background"
    )

    @property
    def image_path(self) -> str:
        return str(BACKGROUNDS_DIR / self.image)


class UserBackground(Base):
    """Фон, принадлежащий игроку."""

    __tablename__ = "user_backgrounds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    background_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("backgrounds.id", ondelete="CASCADE"), nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="backgrounds")
    background: Mapped["Background"] = relationship(
        "Background", lazy="selectin"
    )
