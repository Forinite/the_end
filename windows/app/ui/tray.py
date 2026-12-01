"""System tray icon. Callbacks run on the tray thread, so they only enqueue GUI events."""
from __future__ import annotations

import logging
from typing import Callable

import pystray
from PIL import Image, ImageDraw

from ..config import APP_NAME

log = logging.getLogger(__name__)


def _icon_image() -> Image.Image:
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((4, 4, 60, 60), radius=14, fill=(59, 130, 246, 255))
    draw.rectangle((16, 18, 48, 40), outline="white", width=3)
    draw.rectangle((26, 44, 38, 48), fill="white")
    return image


class TrayController:
    def __init__(self, on_show: Callable[[], None], on_quit: Callable[[], None]) -> None:
        menu = pystray.Menu(
            pystray.MenuItem("Open", lambda icon, item: on_show(), default=True),
            pystray.MenuItem("Quit", lambda icon, item: on_quit()),
        )
        self._icon = pystray.Icon("RemotePCControl", _icon_image(), APP_NAME, menu)

    def start(self) -> bool:
        try:
            self._icon.run_detached()
            return True
        except Exception:
            log.exception("System tray unavailable; falling back to normal minimize")
            return False

    def stop(self) -> None:
        try:
            self._icon.stop()
        except Exception:
            log.debug("Tray stop failed", exc_info=True)
