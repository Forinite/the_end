"""Reusable GUI components. All instruction text is rendered as plain text labels."""
from __future__ import annotations

import customtkinter as ctk

from ..capabilities import Capability
from ..instructions import Instruction
from ..timeutil import fmt_local

COLORS = {"good": "#2ecc71", "warn": "#f1c40f", "bad": "#e74c3c", "muted": "#8a8f98"}
ACCENT = "#3b82f6"


class StatusCard(ctk.CTkFrame):
    def __init__(self, master, title: str) -> None:
        super().__init__(master, corner_radius=12)
        ctk.CTkLabel(self, text=title, text_color=COLORS["muted"], font=ctk.CTkFont(size=12)).pack(anchor="w", padx=14, pady=(10, 0))
        self._value = ctk.CTkLabel(self, text="—", font=ctk.CTkFont(size=14, weight="bold"), anchor="w", justify="left", wraplength=180)
        self._value.pack(anchor="w", padx=14, pady=(2, 12))

    def set(self, text: str, color: str = "muted") -> None:
        self._value.configure(text=f"●  {text}", text_color=COLORS[color])


class CapabilityCard(ctk.CTkFrame):
    def __init__(self, master, capability: Capability) -> None:
        super().__init__(master, corner_radius=12)
        ctk.CTkLabel(self, text=capability.icon, font=ctk.CTkFont(size=30)).pack(pady=(10, 0))
        ctk.CTkLabel(self, text=capability.name, font=ctk.CTkFont(size=14, weight="bold")).pack()
        ctk.CTkLabel(self, text=capability.description, wraplength=200, text_color=COLORS["muted"], font=ctk.CTkFont(size=12)).pack(padx=10)
        ctk.CTkLabel(self, text=capability.example_instruction, font=ctk.CTkFont(family="Consolas", size=12)).pack(pady=(4, 0))
        ctk.CTkLabel(self, text=capability.status, text_color=COLORS["warn"], font=ctk.CTkFont(size=11, weight="bold")).pack(pady=(2, 10))


class InstructionRow(ctk.CTkFrame):
    def __init__(self, master, instruction: Instruction, latest: bool = False) -> None:
        super().__init__(master, corner_radius=10)
        # Plain-text label: no markup, no evaluation of the content.
        ctk.CTkLabel(self, text=instruction.text, anchor="w", justify="left", wraplength=760,
                     font=ctk.CTkFont(family="Consolas", size=15, weight="bold")).pack(fill="x", padx=12, pady=(8, 2))
        acked = instruction.status == "received"
        when = f"Received {fmt_local(instruction.received_at)}" if acked else f"Sent {fmt_local(instruction.created_at)}"
        status = "✔ Acknowledged" if acked else "⏳ Pending"
        ctk.CTkLabel(self, text=f"{when}   •   ID {instruction.id}   •   {status}", anchor="w",
                     text_color=COLORS["muted"], font=ctk.CTkFont(size=11)).pack(fill="x", padx=12, pady=(0, 8))
        self.set_latest(latest)

    def set_latest(self, latest: bool) -> None:
        self.configure(border_width=2 if latest else 0, border_color=ACCENT)
