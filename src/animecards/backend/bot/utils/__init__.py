"""Утилиты настройки компонентов бота."""

from .dispatcher import setup_dispatcher
from .logger import setup_logger
from .settings import Settings as settings

__all__ = ["setup_dispatcher", "setup_logger", "settings"]
