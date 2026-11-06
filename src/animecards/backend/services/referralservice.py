from animecards.database.models.referrals import Referrals
from animecards.database.repositories.referral_repository import ReferralRepository

from .abstract import Service


class ReferralService(Service):
    def get_referral_link(self, bot_username: str, user_id: int) -> str:
        return f"https://t.me/{bot_username}?start=ref_{user_id}"

    async def _get_or_create_referral(
        self, referrer_id: int, referral_id: int
    ) -> Referrals:
        async with self.session() as session:
            repository = ReferralRepository(session)
            referrals = await repository.find_by_referrer(referrer_id)

            if referrals:
                return referrals[0]

            return await repository.create_referral(
                referrer_id, referral_id=referral_id
            )

    async def get_count_of_referrals(self, user_id: int) -> int:
        async with self.session() as session:
            referrals = await ReferralRepository(session).find_by_referrer(user_id)
        return len(referrals)

    async def get_rewards_stat(self, user_id: int) -> tuple[int, int]:
        async with self.session() as session:
            referrals = await ReferralRepository(session).find_by_referrer(user_id)

        rewards_claimed = sum(
            referral.reward for referral in referrals if referral.claimed
        )
        rewards_total = sum(referral.reward for referral in referrals)
        return rewards_claimed, rewards_total
