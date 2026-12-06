from fastapi import APIRouter, Request

from animecards.backend.app.v1.schemas import RaritySchema
from animecards.backend.services.rarityservice import RarityService

router = APIRouter()


@router.get("/rarities", response_model=list[RaritySchema])
async def _(request: Request):
    rarity_service = RarityService(request.app.state.sessionmaker)
    rarities = await rarity_service.get_rarities()
    return rarities
