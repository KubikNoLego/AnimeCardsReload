"""Реферальная система: регистрация связей и выдача наград."""

import logging
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from animecards.backend.settings import Settings
from animecards.database.models import Referral, User
from animecards.database.repositories import (
    ReferralRepository,
    UserCardsRepository,
    UserRepository,
)

from .abstract import Service
from .userservice import UserService

logger = logging.getLogger(__name__)


class ReferralReward(BaseModel):
    """Итог атомарного начисления реферальной награды."""

    model_config = ConfigDict(frozen=True)

    referrer_id: int
    """ID пригласившего — получателя награды."""

    invitee_id: int
    """ID приглашённого, собравшего необходимое количество карт."""

    amount: int
    """Количество йен, начисленных пригласившему."""

    cards_required: int
    """Порог уникальных карт из конфигурации."""

    balance: int
    """Баланс пригласившего после начисления."""


@dataclass(slots=True)
class ReferralStats:
    """Статистика пригласившего для экрана рефералов."""

    invited_count: int
    completed_count: int
    rewards_claimed: int


@dataclass(slots=True)
class ReferralRegistration:
    """Итог регистрации реферальной связи."""

    link: Referral | None
    """Созданная или существующая связь; ``None`` — связь невозможна."""

    reward: ReferralReward | None
    """Награда, начисленная при регистрации, если порог уже достигнут."""


class ReferralService(Service):
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        user_service: UserService,
    ) -> None:
        super().__init__(sessionmaker)
        self.user_service = user_service

    def get_referral_link(self, bot_username: str, user_id: int) -> str:
        return f"https://t.me/{bot_username}?start=ref_{user_id}"

    async def register_referral(
        self,
        referral_id: int,
        referrer_id: int,
    ) -> ReferralRegistration:
        """Создаёт реферальную связь «пригласивший → приглашённый».

        У приглашённого может быть только один пригласивший, и изменить
        его после регистрации нельзя. Если приглашённый уже собрал
        необходимое количество уникальных карт до регистрации связи,
        награда начисляется пригласившему сразу — в той же транзакции,
        что и создание связи.

        Возвращает ``ReferralRegistration``: связь (``None``, если связь
        невозможна — самореферал или несуществующий пригласивший) и
        награду, начисленную при регистрации (``None``, если порог не
        достигнут или награда уже была получена ранее).
        """
        if referrer_id == referral_id:
            logger.warning(
                "Попытка пригласить самого себя отклонена: user=%s",
                referral_id,
            )
            return ReferralRegistration(link=None, reward=None)

        try:
            async with self.session() as session:
                repository = ReferralRepository(session)

                existing = await repository.find_by_invitee(referral_id)
                if existing is not None:
                    logger.info(
                        "Реферальная связь уже существует, приглашающий не меняется: "
                        "invitee=%s referrer=%s",
                        referral_id,
                        existing.user_id,
                    )
                    reward = await self.check_referral_progress(session, referral_id)
                    return ReferralRegistration(link=existing, reward=reward)

                referrer = await UserRepository(session).find_by_id(referrer_id)
                if referrer is None:
                    logger.warning(
                        "Реферальная ссылка ведёт на несуществующего пользователя: "
                        "referrer=%s invitee=%s",
                        referrer_id,
                        referral_id,
                    )
                    return ReferralRegistration(link=None, reward=None)

                link = await repository.create_referral(
                    referrer_id,
                    referral_id=referral_id,
                    reward=Settings.referral.reward_amount,
                )
                # Приглашённый мог собрать нужное количество карт ещё до
                # регистрации связи — проверяем прогресс в той же транзакции.
                reward = await self.check_referral_progress(session, referral_id)
                return ReferralRegistration(link=link, reward=reward)
        except IntegrityError:
            # Параллельный запрос мог создать связь раньше — уникальное
            # ограничение на приглашённого защищает данные. Неудачная
            # транзакция уже откатлена, восстановление — в новой сессии.
            async with self.session() as session:
                existing = await ReferralRepository(session).find_by_invitee(
                    referral_id
                )
                if existing is None:
                    raise

                logger.warning(
                    "Реферальная связь уже создана параллельным запросом: "
                    "invitee=%s referrer=%s",
                    referral_id,
                    existing.user_id,
                )
                reward = await self.check_referral_progress(session, referral_id)
                return ReferralRegistration(link=existing, reward=reward)

    async def check_referral_progress(
        self,
        session: AsyncSession,
        user_id: int,
    ) -> ReferralReward | None:
        """Проверяет цель приглашённого и выдаёт награду пригласившему.

        Вызывается внутри транзакции, изменившей коллекцию пользователя.
        Начисление йен и отметка о получении атомарны: условный UPDATE
        ``referrals.claimed`` не позволяет выплатить награду повторно
        при параллельной обработке нескольких событий.

        Строка приглашённого блокируется (``FOR UPDATE``) до конца
        транзакции. Это сериализует проверку с потоками изменения
        инвентаря (гача, сезон) и с регистрацией связи — они держат ту же
        блокировку. Без неё карты, закоммиченные после проверки, но до
        коммита связи, могли бы не попасть ни в одну из проверок.
        """
        # Блокировка приглашённого сериализует параллельные проверки
        # прогресса с транзакциями, меняющими его инвентарь.
        await session.scalar(select(User).where(User.id == user_id).with_for_update())

        repository = ReferralRepository(session)

        link = await repository.find_by_invitee(user_id)
        if link is None or link.claimed:
            return None

        unique_cards = await UserCardsRepository(session).count_unique_cards(user_id)
        if unique_cards < Settings.referral.cards_required:
            return None

        amount = link.reward if link.reward > 0 else Settings.referral.reward_amount
        claimed = await repository.claim_reward(link.id, reward=amount)
        if claimed is None:
            logger.info(
                "Реферальная награда уже получена, повторное начисление пропущено: "
                "invitee=%s referrer=%s",
                user_id,
                link.user_id,
            )
            return None

        balance = await self.user_service.add_balance(
            claimed.user_id,
            amount,
            session=session,
        )

        logger.info(
            "Реферальная награда начислена: referrer=%s invitee=%s "
            "unique_cards=%s amount=%s balance=%s",
            claimed.user_id,
            user_id,
            unique_cards,
            amount,
            balance,
        )

        return ReferralReward(
            referrer_id=claimed.user_id,
            invitee_id=user_id,
            amount=amount,
            cards_required=Settings.referral.cards_required,
            balance=balance,
        )

    async def get_referral_stats(self, user_id: int) -> ReferralStats:
        """Сводка по приглашённым пользователям для экрана рефералов."""
        async with self.session() as session:
            referrals = await ReferralRepository(session).find_by_referrer(user_id)

        return ReferralStats(
            invited_count=len(referrals),
            completed_count=sum(1 for referral in referrals if referral.claimed),
            rewards_claimed=sum(
                referral.reward for referral in referrals if referral.claimed
            ),
        )
