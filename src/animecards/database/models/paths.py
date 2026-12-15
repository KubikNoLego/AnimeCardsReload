"""Пути к медиафайлам, привязанным к моделям.

Ассеты лежат в ``src/assets``.
"""

from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parents[3] / "assets"

CARDS_DIR = ASSETS_DIR / "cards"
BANNERS_DIR = ASSETS_DIR / "banners"
ITEMS_DIR = ASSETS_DIR / "items"
BACKGROUNDS_DIR = ASSETS_DIR / "backgrounds"
