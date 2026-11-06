from aiogram import Dispatcher

from .profile import router as profile_router
from .start import router as start_router
from .referral import router as referral_router

def setup_routers(dp: Dispatcher):
    """Подключает все роутера к диспетчеру."""
    dp.include_router(start_router)
    dp.include_router(profile_router)
    dp.include_router(referral_router)