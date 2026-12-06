from collections import Counter

from animecards.backend.bot.clients.banner import BannerServiceClient
from animecards.backend.bot.models.banner import (
    Card as RenderCard,
)
from animecards.backend.bot.models.banner import (
    OpenCardClientRequest,
    Pity,
    RarityKey,
)
from animecards.backend.bot.models.banner import (
    Rarity as RenderRarity,
)
from animecards.backend.bot.settings import Settings
from animecards.database.models.banners import BannerPity
from animecards.database.models.cards import Card


class BannerImageService:
    def __init__(self, client: BannerServiceClient | None = None) -> None:
        self.client = client or BannerServiceClient()

    async def get_cards_picture(
        self,
        user_id: int,
        banner_name: str,
        cards: list[tuple[Card, bool]],
        pity: BannerPity,
    ) -> bytes:
        card_counts: Counter[tuple[int, bool]] = Counter(
            (card.id, shiny) for card, shiny in cards
        )
        cards_by_key = {(card.id, shiny): card for card, shiny in cards}
        rendered_cards = []
        for key, amount in card_counts.items():
            card = cards_by_key[key]
            rendered_cards.append(
                RenderCard(
                    image=card.icon_path(key[1]),
                    name=card.name,
                    amount=amount,
                    shiny=key[1],
                )
            )

        rarity_counts = Counter(
            RarityKey(card.rarity.name.lower()) for card, _ in cards
        )
        rendered_rarities = [
            RenderRarity(
                key=key,
                amount=rarity_counts[key],
                name=key.value.upper(),
            )
            for key in (
                RarityKey.SSR,
                RarityKey.SR,
                RarityKey.S,
                RarityKey.B,
                RarityKey.C,
            )
        ]
        request = OpenCardClientRequest(
            user_id=user_id,
            banner_name=banner_name,
            cards=rendered_cards,
            rarities=rendered_rarities,
            pities=[
                Pity(
                    name="S",
                    current=pity.s,
                    maximum=Settings.gacha.pity_s,
                ),
                Pity(
                    name="SR",
                    current=pity.sr,
                    maximum=Settings.gacha.pity_sr,
                ),
                Pity(
                    name="SSR",
                    current=pity.ssr,
                    maximum=Settings.gacha.pity_ssr,
                ),
            ],
        )
        return await self.client.get_cards_picture(request)
