from urllib.parse import quote

from fastapi import APIRouter, Query, Request

from animecards.backend.app.v1.schemas import CardSchema
from animecards.backend.services.cardservice import CardService

router = APIRouter()

PAGE_SIZE = 30


def _asset_url(request: Request, *parts: str) -> str:
    base = str(request.base_url).rstrip("/")
    path = "/".join(quote(str(p), safe="") for p in parts)
    return f"{base}/assets/{path}"


def _icon_url(request: Request, verse_name: str, icon: str | None) -> str | None:
    if not icon:
        return None
    if icon.startswith(("http://", "https://", "/")):
        return icon
    if icon.startswith("assets/"):
        base = str(request.base_url).rstrip("/")
        return f"{base}/{icon}"
    return _asset_url(request, "cards", verse_name, icon)


@router.get("/cards", response_model=list[CardSchema])
async def _(
    request: Request,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=PAGE_SIZE, ge=1, le=100),
    name: str | None = Query(default=None, description="Подстрока имени персонажа"),
    verse_id: int | None = Query(default=None, description="ID вселенной"),
    rarity_id: int | None = Query(default=None, description="ID редкости"),
):
    card_service = CardService(request.app.state.sessionmaker)
    cards = await card_service.search_cards(
        name=name,
        verse_id=verse_id,
        rarity_id=rarity_id,
        offset=offset,
        limit=limit,
    )
    result: list[CardSchema] = []
    for card in cards:
        result.append(
            CardSchema(
                id=card.id,
                name=card.name,
                value=card.price(False),
                shiny=False,
                icon=_icon_url(request, card.verse.name, card.icon),
                verse=card.verse,
                rarity=card.rarity,
            )
        )

        if card.has_shiny:
            result.append(
                CardSchema(
                    id=int(card.id) + 0.5,
                    name=card.name,
                    value=card.price(True),
                    shiny=True,
                    icon=_icon_url(request, card.verse.name, card.shiny_icon),
                    verse=card.verse,
                    rarity=card.rarity,
                )
            )

    return result
