from fastapi import APIRouter

from .cards import router as card_router
from .rarities import router as rarity_router
from .verses import router as verse_router


def setup_routers(router: APIRouter):
    """Подключает все роутеры."""
    router.include_router(card_router)
    router.include_router(rarity_router)
    router.include_router(verse_router)
