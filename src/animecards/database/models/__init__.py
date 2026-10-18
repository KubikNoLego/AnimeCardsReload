"""SQLAlchemy-модели базы данных бота."""

from .base import Base
from .enums import CardType

from .cards import Card, Rarity, UserCards, Verse
from .referrals import Referrals
from .titles import Title, UserTitle
from .users import Profile, User, UserSeason, VipSubscription
from .clans import Clan, ClanInvitation, ClanMember
from .promos import Promo, PromoUsers
from .trades import Trade
from .pvp import BattleInventory, PvPSearchQueue
from .shop import DailyShopPurchase
from .banners import Banner, BannerCard, BannerPity
from .backgrounds import Background, UserBackground
from .seasons import Season
from .items import Item, ItemUseType, UserItem

__all__ = [
    # База и перечисления
    "Base",
    "CardType",
    "ItemUseType",
    # Игроки и их данные
    "User",
    "VipSubscription",
    "Profile",
    "UserSeason",
    # Карты
    "Card",
    "Rarity",
    "Verse",
    "UserCards",
    # Титулы
    "Title",
    "UserTitle",
    # Рефералы
    "Referrals",
    # Кланы
    "Clan",
    "ClanMember",
    "ClanInvitation",
    # Промокоды
    "Promo",
    "PromoUsers",
    # Обмены
    "Trade",
    # PvP
    "PvPSearchQueue",
    "BattleInventory",
    # Баннеры и фоны
    "Banner",
    "BannerCard",
    "BannerPity",
    "Background",
    "UserBackground",
    # Магазин, сезоны и предметы
    "DailyShopPurchase",
    "Season",
    "Item",
    "UserItem",
]

