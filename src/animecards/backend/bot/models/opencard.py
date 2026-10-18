"""Pydantic-модели контекста шаблона open_card для сервиса рендеринга."""

from enum import Enum
from pathlib import Path

from pydantic import BaseModel, Field

from animecards.database.models.paths import ASSETS_DIR


class Card(BaseModel):
    """Одна полученная карта: плитка с изображением и счётчиком дублей."""

    image: Path = Field(description="Путь к файлу изображения карты")
    name: str = Field(description="Имя персонажа, попадает в alt изображения")
    amount: int = Field(
        default=1, ge=1, description="Дубли карты, xN показывается при amount > 1")
    shiny: bool = Field(default=False, description="Шайни-обрамление карточки")


class RarityKey(str, Enum):
    """CSS-ключ редкости, должен совпадать с классом .r-<key> в style.css."""

    SSR = "ssr"
    SR = "sr"
    S = "s"
    B = "b"
    C = "c"


class Rarity(BaseModel):
    """Строка блока Редкости."""

    key: RarityKey = Field(description="CSS-ключ редкости, например ssr")
    amount: int = Field(default=0, ge=0, description="Сколько карт такой редкости")
    name: str = Field(description="Подпись под счётчиком, например SSR")


class Pity(BaseModel):
    """Строка блока Гаранты."""

    name: str = Field(description="Подпись, например SSR")
    current: int = Field(default=0, ge=0, description="Текущий прогресс до гаранта")
    maximum: int = Field(default=1, ge=1, description="Порог гаранта из config.game.pity")


class OpenCardClientRequest(BaseModel):
    """Контекст для POST /render?template=open_card.

    user_id исключён из дампа: шаблон его не использует, а в контексте
    он делал бы ключ LRU-кэша персональным.
    """

    user_id: int = Field(exclude=True)
    background: str = Field(
        default=str(ASSETS_DIR / "backgrounds" / "TracenAcademy.webp"),
        description="Фоновое изображение баннера")
    banner_name: str = "Стандартный баннер"
    cards: list[Card]
    rarities: list[Rarity]
    pities: list[Pity]
