"""Main window: wires the engine's events to the dashboard and pairing tabs."""
from __future__ import annotations

import logging
import queue
from datetime import datetime
from tkinter import messagebox

import customtkinter as ctk

from ..config import APP_NAME, Config
from ..engine import Engine
from ..instructions import Instruction
from ..pairing import Pairing
from .dashboard import DashboardTab
from .pairing_tab import PairingTab
from .tray import TrayController

log = logging.getLogger(__name__)


class MainWindow(ctk.CTk):
    def __init__(self, cfg: Config, engine: Engine, events: "queue.Queue[tuple[str, object]]") -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.title(APP_NAME)
        self.geometry("960x720")
        self.minsize(900, 640)
        self._cfg, self._engine, self._events = cfg, engine, events
        self._pairing: Pairing | None = None
        self._last_instruction_time: datetime | None = None

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(10, 0))
        ctk.CTkLabel(top, text=f"🖥  {APP_NAME}", font=ctk.CTkFont(size=22, weight="bold")).pack(side="left")
        ctk.CTkButton(top, text="Minimize to tray", width=130, fg_color="#444", hover_color="#555",
                      command=self.hide_window).pack(side="right")

        tabs = ctk.CTkTabview(self)
        tabs.pack(fill="both", expand=True, padx=12, pady=8)
        self.dashboard = DashboardTab(tabs.add("Dashboard"), self._confirm_clear_history)
        self.dashboard.pack(fill="both", expand=True)
        self.pairing_tab = PairingTab(tabs.add("Pairing & Settings"), self._engine.generate_code,
                                      self._confirm_revoke, self._confirm_regenerate)
        self.pairing_tab.pack(fill="both", expand=True)

        self._tray = TrayController(lambda: events.put(("tray_show", None)), lambda: events.put(("tray_quit", None)))
        self._tray_ok = self._tray.start()
        self.protocol("WM_DELETE_WINDOW", self.hide_window)   # the X button keeps the app running

        self.dashboard.set_last_communication(None)
        self.after(100, self._drain_events)
        self.after(1000, self._tick)

    # ───────────── window visibility ─────────────
    def hide_window(self) -> None:
        if self._tray_ok:
            self.withdraw()
        else:
            self.iconify()

    def show_window(self) -> None:
        self.deiconify()
        self.lift()
        self.focus_force()

    def quit_app(self) -> None:
        self._engine.stop()
        self._tray.stop()
        self.destroy()

    # ───────────── confirmations ─────────────
    def _confirm_revoke(self) -> None:
        if messagebox.askyesno("Revoke pairing", "Revoke the current pairing? The phone will stop working until you pair again."):
            self._engine.revoke_pairing()

    def _confirm_regenerate(self) -> None:
        if messagebox.askyesno("Regenerate credentials", "This revokes the pairing and replaces this PC's stored credentials. Continue?"):
            self._engine.regenerate_credentials()

    def _confirm_clear_history(self) -> None:
        if messagebox.askyesno("Clear history", "Delete the acknowledged instruction history? Pairing is not affected."):
            self._engine.clear_history()

    # ───────────── event pump (engine thread -> GUI thread) ─────────────
    def _drain_events(self) -> None:
        try:
            while True:
                kind, payload = self._events.get_nowait()
                self._handle(kind, payload)
        except queue.Empty:
            pass
        self.after(100, self._drain_events)

    def _handle(self, kind: str, payload) -> None:
        if kind == "state":
            self.dashboard.set_connection(*payload)
        elif kind == "pairing":
            self._pairing = payload
            self._render_pairing()
        elif kind == "code":
            if payload is None:
                self.pairing_tab.clear_code()
            else:
                self.pairing_tab.show_code(*payload)
        elif kind == "instruction":
            self._note_instruction(payload)
            self.dashboard.add_instruction(payload)
        elif kind == "history":
            if payload:
                self._note_instruction(payload[0])
            self.dashboard.set_history(payload)
        elif kind == "error":
            messagebox.showerror(APP_NAME, str(payload))
        elif kind == "tray_show":
            self.show_window()
        elif kind == "tray_quit":
            self.quit_app()

    def _note_instruction(self, instruction: Instruction) -> None:
        when = instruction.received_at or instruction.created_at
        if self._last_instruction_time is None or when > self._last_instruction_time:
            self._last_instruction_time = when
            self._render_pairing()

    def _render_pairing(self) -> None:
        now = datetime.now()
        self.dashboard.set_pairing(self._pairing, now, self._cfg.online_threshold_seconds)
        self.pairing_tab.set_pairing(self._pairing)
        candidates = [t for t in (self._last_instruction_time, self._pairing.android_last_seen if self._pairing else None) if t]
        self.dashboard.set_last_communication(max(candidates) if candidates else None)

    def _tick(self) -> None:
        self.pairing_tab.tick(datetime.now())
        self._render_pairing()            # online/offline depends on elapsed time, not only events
        self.after(5000, self._tick)
