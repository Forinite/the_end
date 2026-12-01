"""Pairing: code generation, RPC calls, and the pairing record."""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime

from supabase import AsyncClient

from .timeutil import parse_ts


@dataclass(frozen=True)
class Pairing:
    id: str
    status: str                       # pending | active | revoked
    pc_name: str
    android_name: str | None
    paired_at: datetime | None
    android_last_seen: datetime | None

    @classmethod
    def from_row(cls, row: dict) -> "Pairing":
        return cls(
            id=row["id"], status=row["status"], pc_name=row["pc_name"],
            android_name=row.get("android_name"),
            paired_at=parse_ts(row.get("paired_at")),
            android_last_seen=parse_ts(row.get("android_last_seen")),
        )


def generate_pairing_code() -> str:
    """Cryptographically random 10-digit code."""
    return "".join(secrets.choice("0123456789") for _ in range(10))


def hash_code(code: str) -> str:
    # Matches encode(sha256(convert_to(code,'UTF8')),'hex') in claim_pairing().
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


async def fetch_current(client: AsyncClient) -> Pairing | None:
    """Newest pairing visible to this identity (RLS limits rows to our own)."""
    res = await client.table("pairings").select("*").order("created_at", desc=True).limit(1).execute()
    return Pairing.from_row(res.data[0]) if res.data else None


async def create_pairing(client: AsyncClient, pc_name: str) -> str:
    """Create a pending pairing and return the plaintext code. Only its hash is sent to the server."""
    code = generate_pairing_code()
    await client.rpc("create_pairing", {"p_code_hash": hash_code(code), "p_pc_name": pc_name}).execute()
    return code


async def revoke_pairing(client: AsyncClient) -> None:
    await client.rpc("revoke_pairing").execute()


async def send_heartbeat(client: AsyncClient) -> None:
    await client.rpc("heartbeat").execute()
