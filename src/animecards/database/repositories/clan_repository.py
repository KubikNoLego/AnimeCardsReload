from datetime import datetime, timezone

from sqlalchemy import select, update

from ..models import Clan, ClanInvitation, ClanMember

from .base import Repository


class ClanRepository(Repository):
    model = Clan

    async def find_by_id(self, clan_id: int) -> Clan | None:
        clans = await self.filter(self.model.id == clan_id)
        return clans[0] if clans else None

    async def find_by_name(self, name: str) -> Clan | None:
        clans = await self.filter(self.model.name == name)
        return clans[0] if clans else None

    async def create_clan(
        self, name: str, leader_id: int, description: str = ""
    ) -> Clan:
        clan = self.model(
            name=name,
            description=description,
            leader_id=leader_id,
            created_at=datetime.now(timezone.utc),
        )
        self.session.add(clan)
        await self.session.flush()
        return clan

    async def add_balance(self, clan_id: int, amount: int) -> int:
        if amount < 0:
            raise ValueError("Сумма для начисления не может быть отрицательной")

        stmt = (
            update(self.model)
            .where(self.model.id == clan_id)
            .values(balance=self.model.balance + amount)
            .returning(self.model.balance)
        )
        result = await self.session.execute(stmt)
        balance = result.scalar_one_or_none()

        if balance is None:
            raise LookupError(f"Клан с id={clan_id} не найден")

        return balance

    async def update_clan(
        self, clan_id: int, name: str | None = None, description: str | None = None
    ) -> Clan:
        values: dict = {}

        if name is not None:
            values["name"] = name

        if description is not None:
            values["description"] = description

        stmt = (
            update(self.model)
            .where(self.model.id == clan_id)
            .values(**values)
            .returning(self.model)
        )
        result = await self.session.execute(stmt)
        clan = result.scalar_one_or_none()

        if clan is None:
            raise LookupError(f"Клан с id={clan_id} не найден")

        return clan


class ClanMemberRepository(Repository):
    model = ClanMember

    async def find_member(
        self, user_id: int, clan_id: int
    ) -> ClanMember | None:
        stmt = select(self.model).where(
            self.model.user_id == user_id,
            self.model.clan_id == clan_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_by_user(self, user_id: int) -> ClanMember | None:
        members = await self.filter(self.model.user_id == user_id)
        return members[0] if members else None

    async def find_by_clan(self, clan_id: int) -> list[ClanMember]:
        return await self.filter(self.model.clan_id == clan_id)

    async def add_member(
        self, user_id: int, clan_id: int, is_leader: bool = False
    ) -> ClanMember:
        member = self.model(
            user_id=user_id,
            clan_id=clan_id,
            joined_at=datetime.now(timezone.utc),
            is_leader=is_leader,
        )
        self.session.add(member)
        await self.session.flush()
        return member

    async def remove_member(self, user_id: int, clan_id: int) -> None:
        member = await self.find_member(user_id, clan_id)

        if member is None:
            raise LookupError(
                f"Пользователь с id={user_id} не состоит в клане с id={clan_id}"
            )

        await self.session.delete(member)
        await self.session.flush()

    async def add_contribution(
        self, user_id: int, clan_id: int, amount: int
    ) -> ClanMember:
        if amount < 0:
            raise ValueError("Вклад не может быть отрицательным")

        stmt = (
            update(self.model)
            .where(
                self.model.user_id == user_id,
                self.model.clan_id == clan_id,
            )
            .values(
                contribution=self.model.contribution + amount,
                season_contribution=self.model.season_contribution + amount,
            )
            .returning(self.model)
        )
        result = await self.session.execute(stmt)
        member = result.scalar_one_or_none()

        if member is None:
            raise LookupError(
                f"Пользователь с id={user_id} не состоит в клане с id={clan_id}"
            )

        return member


class ClanInvitationRepository(Repository):
    model = ClanInvitation

    async def find_by_id(self, invitation_id: int) -> ClanInvitation | None:
        invitations = await self.filter(self.model.id == invitation_id)
        return invitations[0] if invitations else None

    async def find_by_receiver(self, receiver_id: int) -> list[ClanInvitation]:
        return await self.filter(self.model.receiver_id == receiver_id)

    async def find_by_clan(self, clan_id: int) -> list[ClanInvitation]:
        return await self.filter(self.model.clan_id == clan_id)

    async def create_invitation(
        self, clan_id: int, sender_id: int, receiver_id: int
    ) -> ClanInvitation:
        invitation = self.model(
            clan_id=clan_id,
            sender_id=sender_id,
            receiver_id=receiver_id,
            sent_at=datetime.now(timezone.utc),
        )
        self.session.add(invitation)
        await self.session.flush()
        return invitation

    async def remove_invitation(self, invitation_id: int) -> None:
        invitation = await self.find_by_id(invitation_id)

        if invitation is None:
            raise LookupError(f"Приглашение с id={invitation_id} не найдено")

        await self.session.delete(invitation)
        await self.session.flush()
