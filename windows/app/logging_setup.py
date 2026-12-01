"""File + console logging. Credentials are never passed to the logger."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from .config import app_data_dir


def setup_logging() -> None:
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    file_handler = RotatingFileHandler(app_data_dir() / "app.log", maxBytes=512_000, backupCount=2, encoding="utf-8")
    file_handler.setFormatter(fmt)
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    logging.basicConfig(level=logging.INFO, handlers=[file_handler, console])
    for noisy in ("httpx", "httpcore", "websockets", "hpack"):
        logging.getLogger(noisy).setLevel(logging.WARNING)   # request URLs/headers can be verbose
