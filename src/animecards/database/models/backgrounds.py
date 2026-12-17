"""Фоны для оформления профиля."""

from typing import TYPE_CHECKING

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .paths import BACKGROUNDS_DIR

if TYPE_CHECKING:
    from .users import Profile


class Background(Base):
    """Фон профиля игрока."""

    __tablename__ = "backgrounds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)

    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    icon: Mapped[str | None] = mapped_column(String, default=None)
    description: Mapped[str | None] = mapped_column(String, default=None)

    profiles: Mapped[list[Profile]] = relationship(
        "Profile", back_populates="background"
    )

    @property
    def icon_path(self) -> str | None:
        if not self.icon:
            return None

        return str(BACKGROUNDS_DIR / self.icon)
