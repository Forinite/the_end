"""Incoming instruction handling (Stage 1: receive, de-duplicate, acknowledge, display. NEVER execute).

Instruction text is untrusted data. It is carried as a plain `str` and only ever handed to
the UI for display. There is deliberately no eval/exec/subprocess/os.system/shell anywhere.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from supabase import AsyncClient

from .timeutil import parse_ts

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Instruction:
    id: str
    text: str
    created_at: datetime
    received_at: datetime | None
    status: str                 # sent | received
    sender_device: str

    @classmethod
    def from_row(cls, row: dict) -> "Instruction":
        return cls(
            id=row["id"], text=row["instruction"], created_at=parse_ts(row["created_at"]),
            received_at=parse_ts(row.get("received_at")), status=row["status"],
            sender_device=row.get("sender_device_name") or "Android device",
        )


class InstructionService:
    def __init__(self, client: AsyncClient, on_received: Callable[[Instruction], None]) -> None:
        self._client = client
        self._on_received = on_received
        self._seen: set[str] = set()   # in-process guard; the DB update below is the real guard

    async def load_history(self, pairing_id: str, limit: int) -> list[Instruction]:
        res = (await self._client.table("messages").select("*").eq("pairing_id", pairing_id)
               .order("created_at", desc=True).limit(limit).execute())
        items = [Instruction.from_row(r) for r in res.data]
        self._seen.update(i.id for i in items if i.status == "received")
        return items

    async def sync_pending(self, pairing_id: str) -> int:
        """Acknowledge and surface every message still in 'sent' state (also catches missed Realtime events)."""
        res = (await self._client.table("messages").select("id").eq("pairing_id", pairing_id)
               .eq("status", "sent").order("created_at").execute())
        handled = 0
        for row in res.data:
            if await self._acknowledge(row["id"]):
                handled += 1
        return handled

    async def _acknowledge(self, message_id: str) -> bool:
        if message_id in self._seen:
            return False
        # Conditional update: only one writer can move sent -> received, so a message is
        # processed at most once even across restarts or overlapping Realtime/poll syncs.
        res = (await self._client.table("messages").update({"status": "received"})
               .eq("id", message_id).eq("status", "sent").execute())
        if not res.data:
            return False
        self._seen.add(message_id)
        self._on_received(Instruction.from_row(res.data[0]))
        return True

    async def clear_history(self, pairing_id: str) -> None:
        """Delete acknowledged messages only; unprocessed ones are kept. Pairing is untouched."""
        await self._client.table("messages").delete().eq("pairing_id", pairing_id).eq("status", "received").execute()
        self._seen.clear()
