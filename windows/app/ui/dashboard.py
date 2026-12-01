"""Dashboard tab: status cards, capability cards, incoming instruction history."""
from __future__ import annotations

from datetime import datetime
from typing import Callable

import customtkinter as ctk

from ..capabilities import CAPABILITIES
from ..engine import ConnectionState
from ..instructions import Instruction
from ..pairing import Pairing
from ..timeutil import fmt_local
from .widgets import COLORS, CapabilityCard, InstructionRow, StatusCard

_STATE_COLOR = {
    ConnectionState.CONNECTED: "good", ConnectionState.CONNECTING: "warn", ConnectionState.RECONNECTING: "warn",
    ConnectionState.DISCONNECTED: "bad", ConnectionState.AUTH_FAILURE: "bad",
}


class DashboardTab(ctk.CTkFrame):
    def __init__(self, master, on_clear_history: Callable[[], None]) -> None:
        super().__init__(master, fg_color="transparent")
        self.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="c")
        self.grid_rowconfigure(4, weight=1)
        self.conn_card, self.pair_card = StatusCard(self, "Connection"), StatusCard(self, "Pairing")
        self.mobile_card, self.last_card = StatusCard(self, "Mobile device"), StatusCard(self, "Last communication")
        for col, card in enumerate((self.conn_card, self.pair_card, self.mobile_card, self.last_card)):
            card.grid(row=0, column=col, padx=4, pady=4, sticky="nsew")

        ctk.CTkLabel(self, text="PC capabilities — planned only; Stage 1 never executes instructions",
                     font=ctk.CTkFont(size=13, weight="bold")).grid(row=1, column=0, columnspan=4, sticky="w", padx=6, pady=(12, 2))
        caps = ctk.CTkFrame(self, fg_color="transparent")
        caps.grid(row=2, column=0, columnspan=4, sticky="ew")
        caps.grid_columnconfigure(tuple(range(len(CAPABILITIES))), weight=1, uniform="k")
        for i, capability in enumerate(CAPABILITIES):
            CapabilityCard(caps, capability).grid(row=0, column=i, padx=4, pady=4, sticky="nsew")

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(12, 0))
        ctk.CTkLabel(header, text="Incoming instructions", font=ctk.CTkFont(size=16, weight="bold")).pack(side="left", padx=6)
        ctk.CTkButton(header, text="Clear history", width=110, fg_color="#444", hover_color="#555",
                      command=on_clear_history).pack(side="right", padx=6)

        self._list = ctk.CTkScrollableFrame(self)
        self._list.grid(row=4, column=0, columnspan=4, sticky="nsew", pady=4)
        self._rows: list[InstructionRow] = []
        self._empty = ctk.CTkLabel(self._list, text="No instructions received yet.", text_color=COLORS["muted"])
        self._empty.pack(pady=20)

    def set_connection(self, state: ConnectionState, detail: str = "") -> None:
        self.conn_card.set(f"{state.value}" + (f" — {detail}" if detail else ""), _STATE_COLOR[state])

    def set_pairing(self, pairing: Pairing | None, now: datetime, online_threshold_s: int) -> None:
        if pairing is None:
            self.pair_card.set("Not paired", "muted")
            self.mobile_card.set("—", "muted")
        elif pairing.status == "pending":
            self.pair_card.set("Waiting for phone", "warn")
            self.mobile_card.set("—", "muted")
        elif pairing.status == "revoked":
            self.pair_card.set("Revoked", "bad")
            self.mobile_card.set("—", "muted")
        else:
            self.pair_card.set("Paired", "good")
            name = pairing.android_name or "Android device"
            seen = pairing.android_last_seen
            if seen is None:
                self.mobile_card.set(f"{name}: not seen yet", "muted")
            elif (now.astimezone() - seen).total_seconds() <= online_threshold_s:
                self.mobile_card.set(f"{name}: online", "good")
            else:
                self.mobile_card.set(f"{name}: offline (seen {fmt_local(seen)})", "warn")

    def set_last_communication(self, when: datetime | None) -> None:
        self.last_card.set(fmt_local(when) if when else "None yet", "good" if when else "muted")

    def add_instruction(self, instruction: Instruction) -> None:
        self._empty.pack_forget()
        row = InstructionRow(self._list, instruction, latest=True)
        options = {"fill": "x", "padx": 4, "pady": 4}
        if self._rows:
            self._rows[0].set_latest(False)
            options["before"] = self._rows[0]
        row.pack(**options)
        self._rows.insert(0, row)

    def set_history(self, items: list[Instruction]) -> None:
        for row in self._rows:
            row.destroy()
        self._rows.clear()
        if not items:
            self._empty.pack(pady=20)
            return
        self._empty.pack_forget()
        for index, item in enumerate(items):        # items arrive newest-first
            row = InstructionRow(self._list, item, latest=(index == 0))
            row.pack(fill="x", padx=4, pady=4)
            self._rows.append(row)
