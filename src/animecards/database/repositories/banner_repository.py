import logging
from sqlalchemy import and_, select, update

from ..models import Banner, BannerCard, BannerPity

from .base import Repository

logger = logging.getLogger(__name__)


class BannerRepository(Repository):
    model = Banner

    async def find_by_id(self, banner_id: int) -> Banner | None:
        logger.debug("Поиск баннера по id=%s", banner_id)
        banners = await self.filter(self.model.id == banner_id)
        return banners[0] if banners else None

    async def find_by_verse(self, verse_id: int) -> list[Banner]:
        return await self.filter(self.model.verse_id == verse_id)

    async def create_banner(
        self,
        name: str,
        image: str | None = None,
        background_id: int | None = None,
        verse_id: int | None = None,
    ) -> Banner:
        banner = self.model(
            name=name,
            image=image,
            background_id=background_id,
            verse_id=verse_id,
        )
        self.session.add(banner)
        await self.session.flush()
        logger.info("Создан баннер: id=%s name=%r verse_id=%r", banner.id, name, verse_id)
        return banner

    async def add_card(self, banner_id: int, card_id: int) -> BannerCard:
        entry = BannerCard(banner_id=banner_id, card_id=card_id)
        self.session.add(entry)
        await self.session.flush()
        logger.debug("Добавлен карта в баннер: banner=%s card=%s", banner_id, card_id)
        return entry

    async def remove_card(self, banner_id: int, card_id: int) -> None:
        stmt = select(BannerCard).where(
            BannerCard.banner_id == banner_id,
            BannerCard.card_id == card_id,
        )
        result = await self.session.execute(stmt)
        entry = result.scalar_one_or_none()

        if entry is None:
            logger.warning("Удаление карты из баннера: карта %s не найдена в баннере %s", card_id, banner_id)
            raise LookupError(
                f"Карта с id={card_id} не входит в баннер с id={banner_id}"
            )

        await self.session.delete(entry)
        await self.session.flush()
        logger.debug("Удалена карта из баннера: banner=%s card=%s", banner_id, card_id)


class BannerPityRepository(Repository):
    model = BannerPity

    async def find_pity(
        self, user_id: int, banner_id: int
    ) -> BannerPity | None:
        stmt = select(self.model).where(
            and_(
                self.model.user_id == user_id,
                self.model.banner_id == banner_id,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_or_create(
        self, user_id: int, banner_id: int
    ) -> BannerPity:
        pity = await self.find_pity(user_id, banner_id)

        if pity is not None:
            return pity

        pity = self.model(user_id=user_id, banner_id=banner_id)
        self.session.add(pity)
        await self.session.flush()
        return pity

    async def increment(
        self, user_id: int, banner_id: int, field: str
    ) -> BannerPity:
        if field not in {"ssr", "sr", "s"}:
            raise ValueError("Поле pity должно быть одним из: ssr, sr, s")

        pity = await self.get_or_create(user_id, banner_id)
        setattr(pity, field, getattr(pity, field) + 1)
        await self.session.flush()
        return pity

    async def reset(self, user_id: int, banner_id: int) -> BannerPity:
        stmt = (
            update(self.model)
            .where(
                self.model.user_id == user_id,
                self.model.banner_id == banner_id,
            )
            .values(ssr=0, sr=0, s=0)
            .returning(self.model)
        )
        result = await self.session.execute(stmt)
        pity = result.scalar_one_or_none()

        if pity is None:
            raise LookupError(
                f"Pity для пользователя id={user_id} "
                f"и баннера id={banner_id} не найден"
            )

        return pity
