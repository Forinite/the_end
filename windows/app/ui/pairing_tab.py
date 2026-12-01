"""Pairing & settings tab."""
from __future__ import annotations

from datetime import datetime
from typing import Callable

import customtkinter as ctk

from ..config import APP_NAME, APP_VERSION
from ..pairing import Pairing
from ..timeutil import fmt_local
from .widgets import COLORS


class PairingTab(ctk.CTkFrame):
    def __init__(self, master, on_generate: Callable, on_revoke: Callable, on_regenerate: Callable) -> None:
        super().__init__(master, fg_color="transparent")
        self._code: str | None = None
        self._expires: datetime | None = None
        self._pairing: Pairing | None = None

        ctk.CTkLabel(self, text="Pairing", font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w", padx=8, pady=(8, 4))
        self._status = ctk.CTkLabel(self, text="Not paired", anchor="w", justify="left")
        self._status.pack(anchor="w", padx=8)
        self._device = ctk.CTkLabel(self, text="Paired device: —", anchor="w", text_color=COLORS["muted"])
        self._device.pack(anchor="w", padx=8, pady=(0, 12))

        self._code_label = ctk.CTkLabel(self, text="", font=ctk.CTkFont(family="Consolas", size=44, weight="bold"))
        self._code_label.pack(pady=(4, 0))
        self._code_hint = ctk.CTkLabel(self, text="", text_color=COLORS["muted"])
        self._code_hint.pack(pady=(0, 12))

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(pady=4)
        self._generate = ctk.CTkButton(buttons, text="Generate pairing code", command=on_generate)
        self._revoke = ctk.CTkButton(buttons, text="Revoke pairing", fg_color="#b33", hover_color="#c44", command=on_revoke)
        self._regenerate = ctk.CTkButton(buttons, text="Regenerate credentials", fg_color="#555", hover_color="#666", command=on_regenerate)
        for button in (self._generate, self._revoke, self._regenerate):
            button.pack(side="left", padx=6)

        ctk.CTkLabel(self, text="Regenerate credentials revokes the pairing, discards this PC's stored identity and issues a new one with a fresh code.",
                     wraplength=700, justify="left", text_color=COLORS["muted"]).pack(padx=8, pady=(8, 20))
        ctk.CTkLabel(self, text=f"{APP_NAME} {APP_VERSION}\nStage 1: instructions are received, displayed and acknowledged — never executed.",
                     justify="left", text_color=COLORS["muted"]).pack(anchor="w", padx=8)

    def set_pairing(self, pairing: Pairing | None) -> None:
        self._pairing = pairing
        status = pairing.status if pairing else None
        text = {"active": "Status: paired", "pending": "Status: waiting for the phone to enter the code",
                "revoked": "Status: pairing was revoked — generate a new code to pair again"}.get(status, "Status: not paired")
        self._status.configure(text=text)
        if status == "active":
            self._device.configure(text=f"Paired device: {pairing.android_name or 'Android device'} (since {fmt_local(pairing.paired_at)})")
            self.clear_code()
        else:
            self._device.configure(text="Paired device: —")
        self._generate.configure(state="disabled" if status == "active" else "normal")
        self._revoke.configure(state="normal" if status in ("active", "pending") else "disabled")

    def show_code(self, code: str, expires: datetime) -> None:
        self._code, self._expires = code, expires
        self._code_label.configure(text=f"{code[:5]} {code[5:]}")
        self.tick(datetime.now())

    def clear_code(self) -> None:
        self._code = self._expires = None
        self._code_label.configure(text="")
        self._code_hint.configure(text="")

    def tick(self, now: datetime) -> None:
        if self._code and self._expires:
            remaining = int((self._expires - now).total_seconds())
            if remaining > 0:
                self._code_hint.configure(text=f"Enter this code on the phone. Expires in {remaining // 60}:{remaining % 60:02d}.")
            else:
                self._code_label.configure(text="")
                self._code_hint.configure(text="Code expired. Generate a new one.")
                self._code = None
