import logging
from datetime import UTC, datetime

from sqlalchemy import select, update

from ..models import Promo, PromoUser
from .base import Repository

logger = logging.getLogger(__name__)


class PromoRepository(Repository):
    model = Promo

    async def find_by_id(self, promo_id: int) -> Promo | None:
        promos = await self.filter(self.model.id == promo_id)
        return promos[0] if promos else None

    async def find_by_code(self, code: str) -> Promo | None:
        promos = await self.filter(self.model.code == code)
        return promos[0] if promos else None

    async def create_promo(
        self,
        code: str,
        reward: dict,
        max_uses: int | None = None,
        expire_at: datetime | None = None,
    ) -> Promo:
        promo = self.model(
            code=code,
            reward=reward,
            max_uses=max_uses,
            current_uses=0,
            expire_at=expire_at,
        )
        self.session.add(promo)
        await self.session.flush()
        logger.info(
            "Создан промокод: code=%r reward=%r max_uses=%r",
            code,
            reward,
            max_uses,
        )
        return promo

    async def use_promo(self, promo_id: int, user_id: int) -> PromoUser:
        stmt = select(PromoUser).where(
            PromoUser.user_id == user_id,
            PromoUser.promo_id == promo_id,
        )
        result = await self.session.execute(stmt)

        if result.scalar_one_or_none() is not None:
            logger.warning(
                "Использование промокода: промокод уже использован пользователем id=%s promo=%s",
                user_id,
                promo_id,
            )
            raise ValueError(
                f"Промокод с id={promo_id} уже использован пользователем с id={user_id}"
            )

        promos = await self.filter(self.model.id == promo_id)
        promo = promos[0] if promos else None

        if promo is None:
            logger.warning(
                "Использование промокода: промокод не найден id=%s", promo_id
            )
            raise LookupError(f"Промокод с id={promo_id} не найден")

        if promo.is_expired:
            logger.warning("Использование промокода: промокод истёк id=%s", promo_id)
            raise ValueError(f"Промокод с id={promo_id} истёк")

        if promo.is_limit_reached:
            raise ValueError(f"Лимит использований промокода с id={promo_id} исчерпан")

        entry = PromoUser(
            user_id=user_id,
            promo_id=promo_id,
            used_at=datetime.now(UTC),
        )
        self.session.add(entry)

        stmt = (
            update(self.model)
            .where(self.model.id == promo_id)
            .values(current_uses=self.model.current_uses + 1)
        )
        await self.session.execute(stmt)
        await self.session.flush()
        return entry

    async def find_user_promos(self, user_id: int) -> list[PromoUser]:
        stmt = select(PromoUser).where(PromoUser.user_id == user_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_user_promo(self, user_id: int, code: str) -> PromoUser | None:
        stmt = (
            select(PromoUser)
            .join(Promo)
            .where(PromoUser.user_id == user_id, Promo.code == code)
        )
        result = await self.session.execute(stmt)
        return result.scalar()
