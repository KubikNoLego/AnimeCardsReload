"""FastAPI-приложение AnimeCards API."""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from animecards.backend.app.v1 import router as v1
from animecards.backend.config_reader import config
from animecards.database.models.paths import ASSETS_DIR
from animecards.database.session import create_engine, create_sessionmaker, init_db

logger = logging.getLogger(__name__)

engine: AsyncEngine | None = None
sessionmaker: async_sessionmaker[AsyncSession] | None = None


def _get_origins() -> list[str]:
    raw = (config.api_cors_origins or "").strip()
    if not raw:
        return []
    return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]


origins = _get_origins()
# "*" нельзя комбинировать с allow_credentials=True — браузер заблокирует.
_allow_credentials = "*" not in origins


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    global engine, sessionmaker
    engine = create_engine(config)
    sessionmaker = create_sessionmaker(engine)
    await init_db(engine)
    app.state.sessionmaker = sessionmaker
    logger.info("API запущен")
    yield
    await engine.dispose()
    logger.info("API остановлен")


app = FastAPI(lifespan=lifespan, description="AnimeCards API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=_allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)
if ASSETS_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")
else:
    logger.warning("Папка ассетов не найдена: %s — /assets не смонтирован", ASSETS_DIR)
app.include_router(v1)


def main() -> None:
    uvicorn.run(
        "animecards.backend.app.app:app",
        host=config.api_host,
        port=config.api_port,
        log_level="info",
        reload=True,
    )


if __name__ == "__main__":
    main()
