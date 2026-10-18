"""Настройка логирования приложения."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


_FORMAT = "%(asctime)s.%(msecs)03d %(levelname)s [%(name)s] %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_HANDLER_MARKER = "_animecards_handler"


def setup_logger(
    level: int = logging.INFO,
    *,
    file_level: int = logging.DEBUG,
    log_file: str | Path | None = None,
) -> None:
    log_path = (
        Path(log_file)
        if log_file
        else Path(__file__).resolve().parents[4] / "logs" / "animecards.log"
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(_FORMAT, datefmt=_DATE_FORMAT)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    setattr(console_handler, _HANDLER_MARKER, True)

    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(file_level)
    file_handler.setFormatter(formatter)
    setattr(file_handler, _HANDLER_MARKER, True)

    root_logger = logging.getLogger()
    root_logger.setLevel(min(level, file_level))
    for handler in root_logger.handlers[:]:
        if getattr(handler, _HANDLER_MARKER, False):
            root_logger.removeHandler(handler)
            handler.close()

    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
