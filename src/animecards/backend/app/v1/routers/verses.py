from fastapi import APIRouter, Request

from animecards.backend.app.v1.schemas.verse import VerseSchema
from animecards.backend.services import VerseService

router = APIRouter()


@router.get("/verses", response_model=list[VerseSchema])
async def _(request: Request):
    verse_service = VerseService(request.app.state.sessionmaker)
    verses = await verse_service.get_verses()
    return verses
