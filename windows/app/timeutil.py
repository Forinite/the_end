"""Small timestamp helpers."""
from __future__ import annotations

from datetime import datetime


def parse_ts(value: str | None) -> datetime | None:
    """Parse a Supabase ISO-8601 timestamp into an aware datetime (None if absent)."""
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def fmt_local(value: datetime | None) -> str:
    return value.astimezone().strftime("%Y-%m-%d %H:%M:%S") if value else "—"
