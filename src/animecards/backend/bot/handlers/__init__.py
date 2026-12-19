import importlib
import logging
import pkgutil

from aiogram import Dispatcher, Router
from aiogram_dialog import setup_dialogs

from animecards.backend.bot.dialogs.gacha.dialog import gacha_dialog
from animecards.backend.bot.dialogs.shop.dialog import shop_dialog

logger = logging.getLogger(__name__)


def setup_routers(dp: Dispatcher):
    """Подключает все роутера к диспетчеру."""

    for module_info in pkgutil.iter_modules(__path__):
        module_name = module_info.name

        if module_name.startswith("_"):
            continue

        full_name = f"{__name__}.{module_name}"

        try:
            module = importlib.import_module(full_name)
        except Exception:
            logger.exception("Не удалось импортировать хендлер: %s", full_name)
            continue

        router = getattr(module, "router", None)

        if not isinstance(router, Router):
            logger.warning("В модуле %s отсутствует Router", full_name)
            continue

        dp.include_router(router)

        logger.info("Загружен роутер: %s", module_name)

    dp.include_router(shop_dialog)
    dp.include_router(gacha_dialog)
    setup_dialogs(dp)
