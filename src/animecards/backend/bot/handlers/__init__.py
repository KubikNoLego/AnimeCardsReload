from aiogram import Dispatcher

from .banner import router as banner_router
from .pagination import router as inv_router
from .profile import router as profile_router
from .pvp import router as pvp_router
from .shop import router as shop_router
from .start import router as start_router
from .titles import router as titles_router
from .vip import router as vip_router


def setup_routers(dp: Dispatcher):
    """Подключает все роутера к диспетчеру."""
    dp.include_router(start_router)
    dp.include_router(profile_router)
    dp.include_router(shop_router)
    dp.include_router(banner_router)
    dp.include_router(inv_router)
    dp.include_router(titles_router)
    dp.include_router(vip_router)
    dp.include_router(pvp_router)
