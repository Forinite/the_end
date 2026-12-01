"""Entry point: python main.py"""
from __future__ import annotations

import logging
import queue
import sys
import tkinter
from tkinter import messagebox

from app.config import APP_NAME, ConfigError, load_config
from app.credential_store import CredentialStore
from app.engine import Engine
from app.logging_setup import setup_logging
from app.ui.main_window import MainWindow


def main() -> int:
    setup_logging()
    log = logging.getLogger("main")
    try:
        cfg = load_config()
    except ConfigError as exc:
        root = tkinter.Tk()
        root.withdraw()
        messagebox.showerror(APP_NAME, str(exc))
        return 1

    events: "queue.Queue[tuple[str, object]]" = queue.Queue()
    engine = Engine(cfg, CredentialStore(), emit=lambda kind, payload: events.put((kind, payload)))
    window = MainWindow(cfg, engine, events)
    engine.start()
    log.info("Application started")
    window.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
