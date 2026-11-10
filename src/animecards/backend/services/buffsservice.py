
from animecards.backend.bot.models.buffs import UserBuffs
from animecards.backend.services.abstract import Service
from animecards.database.models.titles import Title
from animecards.database.repositories.profile_repository import ProfileRepository
from animecards.database.repositories.user_repository import UserRepository


class BuffsService(Service):


    async def get_buffs(self, user_id: int) -> UserBuffs:
        buffs = UserBuffs()

        async with self.session() as session:
            profilerepo  = ProfileRepository(session)

            profile  = await profilerepo.find_by_id(user_id)
            if not profile:
                raise LookupError("Нет профиля пользователя")

            title = profile.title

            buffs  = self.calculate_buffs(buffs, title)
            return buffs

    @staticmethod
    def calculate_buffs(
            buffs: UserBuffs,
            title: Title | None
        ) -> UserBuffs:
        """Считает общие баффы пользователя"""
        if title is None:
            return buffs

        buffs.luck += title.luck_boost or 0
        buffs.cooldown += title.time_skip or 0
        buffs.yen += title.yen_boost or 0
        buffs.duplicator = False

        return buffs