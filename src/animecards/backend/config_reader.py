from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent / ".env"


class Config(BaseSettings):
    BOT_TOKEN: SecretStr
    DB_URL: SecretStr
    DB_ECHO: bool = False
    REDIS_URL: str = "redis://localhost:6379/0"

    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_cors_origins: str = ""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )


config = Config()
