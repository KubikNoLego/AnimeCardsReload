"""SQLAlchemy-модели базы данных бота."""

from .base import Base
from .enums import CardType

from .cards import Card, Rarity, UserCard, Verse
from .gacha_history import GachaHistory
from .referrals import Referral
from .titles import Title, UserTitle
from .users import Profile, User, UserSeason, VipSubscription
from .clans import Clan, ClanInvitation, ClanMember
from .promos import Promo, PromoUser
from .trades import Trade
from .pvp import BattleInventory, PvPSearchQueue
from .shop import DailyShopPurchase
from .banners import Banner, BannerCard, BannerPity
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
    "UserCard",
    "GachaHistory",
    # Титулы
    "Title",
    "UserTitle",
    # Рефералы
    "Referral",
    # Кланы
    "Clan",
    "ClanMember",
    "ClanInvitation",
    # Промокоды
    "Promo",
    "PromoUser",
    # Обмены
    "Trade",
    # PvP
    "PvPSearchQueue",
    "BattleInventory",
    # Баннеры и фоны
    "Banner",
    "BannerCard",
    "BannerPity",
    # Магазин, сезоны и предметы
    "DailyShopPurchase",
    "Season",
    "Item",
    "UserItem",
]
