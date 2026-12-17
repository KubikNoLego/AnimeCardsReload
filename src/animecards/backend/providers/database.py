from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
)

from animecards.backend.config_reader import Config
from animecards.database.session import (
    create_engine,
    create_sessionmaker,
)


class DatabaseProvider(Provider):
    @provide(scope=Scope.APP)
    async def get_engine(
        self,
        settings: Config,
    ) -> AsyncIterator[AsyncEngine]:
        engine = create_engine(
            settings,
            echo=settings.DB_ECHO,
        )

        try:
            yield engine
        finally:
            await engine.dispose()

    @provide(scope=Scope.APP)
    def get_sessionmaker(
        self,
        engine: AsyncEngine,
    ) -> async_sessionmaker[AsyncSession]:
        return create_sessionmaker(engine)
