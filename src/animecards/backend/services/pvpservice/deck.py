
from animecards.backend.expections import InvalidPvPDeckError
from animecards.database.models.pvp import PvPDeck
from animecards.database.repositories.pvp_repository import PvPDeckRepository

from ..abstract import Service
from . import PVP_CONFIG as config


class PvPDeckService(Service):
    async def get_or_create_deck(self, user_id: int) -> list[PvPDeck]:
        async with self.session() as session:
            repository = PvPDeckRepository(session)

            decks = await self.get_deck(user_id)

            valid_ids = set(config.valid_rarity_ids)
            existing_ids = {deck.rarity_id for deck in decks}

            if not valid_ids.issubset(existing_ids):
                for rarity_id in valid_ids - existing_ids:
                    await repository.create(user_id, rarity_id)

                decks = await repository.get_user_deck(user_id)

            return decks

    async def get_deck(self, user_id: int) -> list[PvPDeck]:
        async with self.session() as session:
            repository = PvPDeckRepository(session)
            return await repository.get_user_deck(user_id=user_id)

    async def validate_deck(self, user_id: int) -> list[PvPDeck]:
        decks = await self.get_deck(user_id)

        valid_rarity_ids = set(config.valid_rarity_ids)
        deck_rarity_ids = {deck.rarity_id for deck in decks}

        missing_rarities = valid_rarity_ids - deck_rarity_ids
        invalid_rarities = deck_rarity_ids - valid_rarity_ids

        if missing_rarities or invalid_rarities:
            raise InvalidPvPDeckError(
                missing_rarities=missing_rarities,
                invalid_rarities=invalid_rarities,
            )

        return decks

    async def set_card(self, rarity_id: int, user_id: int, usecard_id: int): ...

    async def get_deck_value(self, user_id: int): ...
