from fastapi import APIRouter

from animecards.backend.app.v1.routers import setup_routers

router = APIRouter(prefix="/v1")

setup_routers(router)

__all__ = ["router"]
