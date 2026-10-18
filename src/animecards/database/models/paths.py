"""Пути к медиафайлам, привязанным к моделям.

Ассеты лежат в ``src/animecards/assets``.
"""

from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"

CARDS_DIR = ASSETS_DIR / "cards"
BANNERS_DIR = ASSETS_DIR / "banners"
BACKGROUNDS_DIR = ASSETS_DIR / "backgrounds"
ITEMS_DIR = ASSETS_DIR / "items"
