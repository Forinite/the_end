"""Capabilities the PC is intended to expose. Stage 1: descriptive metadata only.

Each entry owns an `instruction_prefix` so a later stage can route incoming text to a
per-capability function without restructuring the app. Nothing here executes anything.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Capability:
    key: str
    name: str
    icon: str
    description: str
    example_instruction: str
    instruction_prefix: str
    status: str = "Planned — not executable yet"


CAPABILITIES: tuple[Capability, ...] = (
    Capability("screenshot", "Screenshot capture", "📷", "Capture the PC display and send it to the phone.",
               "screenshot", "screenshot"),
    Capability("volume", "Volume control", "🔊", "Set the PC's master volume from the phone.",
               "volume:50", "volume"),
    Capability("display", "Display information", "🖥", "Report connected monitors and resolutions.",
               "display:info", "display"),
)
