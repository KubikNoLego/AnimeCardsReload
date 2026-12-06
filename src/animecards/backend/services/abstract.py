from abc import ABC
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import TypeVar

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from animecards.database.repositories.base import Repository

R = TypeVar("R", bound=Repository)


class Service(ABC):
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self.sessionmaker = sessionmaker

    @asynccontextmanager
    async def session(self) -> AsyncGenerator[AsyncSession]:
        async with self.sessionmaker.begin() as session:
            yield session


class HTTPService(ABC):
    def __init__(self, base_url: str = "http://127.0.0.1:8000"):
        self.base_url = base_url
