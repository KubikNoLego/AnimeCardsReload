from dishka import Provider, Scope, provide_all

from animecards.backend.bot.services import (
    BannerImageService,
    ProfileImageService,
    ReferralImageService,
)
from animecards.backend.services import (
    BannerService,
    CardService,
    InventoryService,
    ItemService,
    ReferralService,
    SeasonService,
    ShopService,
    UserService,
)
from animecards.backend.services.buffsservice import BuffsService
from animecards.backend.services.gachaservice import GachaService
from animecards.backend.services.profileservice import ProfileService
from animecards.backend.services.promocodes import PromoService
from animecards.backend.services.pvpservice import (
    PvPDeckService,
    PvPMatchmakingService,
    PvPSeasonService,
)
from animecards.backend.services.rarityservice import RarityService
from animecards.backend.services.titleservice import TitleService
from animecards.backend.services.verseservice import VerseService
from animecards.backend.services.vipservice import VipService


class ServiceProvider(Provider):
    scope = Scope.APP

    services = provide_all(
        # Основные сервисы
        UserService,
        ProfileService,
        TitleService,
        VipService,
        # Игровые сервисы
        CardService,
        SeasonService,
        RarityService,
        PromoService,
        ReferralService,
        BannerService,
        BuffsService,
        VerseService,
        GachaService,
        ItemService,
        InventoryService,
        ShopService,
        # PvP
        PvPDeckService,
        PvPMatchmakingService,
        PvPSeasonService,
        # Сервисы изображений
        ProfileImageService,
        ReferralImageService,
        BannerImageService,
    )
