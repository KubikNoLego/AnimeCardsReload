"""SQLAlchemy-модели базы данных бота."""

from .banners import Banner, BannerCard, BannerPity
from .base import Base
from .cards import Card, Rarity, UserCard, Verse
from .clans import Clan, ClanInvitation, ClanMember
from .gacha_history import GachaHistory
from .items import Item, ItemUseType, UserItem
from .promos import Promo, PromoUser
from .pvp import PvPDeck
from .referrals import Referral
from .seasons import Season
from .shop import DailyShopPurchase
from .titles import Title, UserTitle
from .trades import Trade
from .types.enums import CardType
from .users import Profile, User, UserSeason, VipSubscription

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
    "PvPDeck",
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
