import random

from animecards.backend.bot.utils.settings import Settings
from animecards.database.models.banners import BannerPity
from animecards.database.models.cards import Rarity
from animecards.backend.services.abstract import Service


class Gacha(Service):


    def select_rarity(rarities: dict[int, Rarity], pity: BannerPity):
        if pity.s == Settings.gacha.pity_s:
            pity.s = 0
            return rarities[Settings.rartiries.get("S", 3)]
        if pity.sr == Settings.gacha.pity_sr:
            pity.sr = 0
            return rarities[Settings.rarities.get("SR", 4)]
        if pity.ssr == Settings.gacha.pity_ssr:
            pity.ssr = 0
            return rarities[Settings.rarities.get("SSR", 5)]
        return random.choices(rarities.values(), k=1)[0]

    def select_shiny() -> bool:
        return random.random() <= Settings.gacha.shiny_chance