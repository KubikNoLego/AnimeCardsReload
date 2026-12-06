import logging

from sqlalchemy import update

from ..models import Referral
from .base import Repository

logger = logging.getLogger(__name__)


class ReferralRepository(Repository):
    model = Referral

    async def find_by_id(self, referral_id: int) -> Referral | None:
        items = await self.filter(self.model.id == referral_id)
        return items[0] if items else None

    async def find_by_referrer(self, user_id: int) -> list[Referral]:
        return await self.filter(self.model.user_id == user_id)

    async def find_unclaimed(self, user_id: int) -> list[Referral]:
        return await self.filter(
            self.model.user_id == user_id, self.model.claimed == False
        )

    async def create_referral(
        self, user_id: int, referral_id: int, reward: int = 0
    ) -> Referral:
        if reward < 0:
            raise ValueError("Награда не может быть отрицательной")

        entry = self.model(
            user_id=user_id,
            referral_id=referral_id,
            reward=reward,
        )
        self.session.add(entry)
        await self.session.flush()
        logger.info(
            "Создан реферал: user=%s referral=%s reward=%s",
            user_id,
            referral_id,
            reward,
        )
        return entry

    async def claim_reward(self, referral_id: int) -> Referral:
        stmt = (
            update(self.model)
            .where(self.model.id == referral_id)
            .values(claimed=True)
            .returning(self.model)
        )
        result = await self.session.execute(stmt)
        updated = result.scalar_one_or_none()

        if updated is None:
            logger.warning(
                "Получение награды по рефералу: реферал не найден id=%s", referral_id
            )
            raise LookupError(f"Реферал с id={referral_id} не найден")

        logger.info("Награда по рефералу получена: referral=%s", referral_id)
        return updated
