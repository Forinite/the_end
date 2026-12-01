"""Background engine: owns the asyncio loop, Supabase session, Realtime subscription and reconnects.

The GUI never touches Supabase directly. It calls the public command methods (thread-safe)
and receives results as (kind, payload) tuples through the `emit` callback.

Design: Realtime events are used as a *wake-up signal*. The authoritative work is always a
query for the current state (`_refresh`), so a missed or malformed event cannot lose a
message. A slow periodic refresh is a safety net, not the primary mechanism.
"""
from __future__ import annotations

import asyncio
import inspect
import logging
import platform
import threading
import time
from datetime import datetime, timedelta
from enum import Enum
from typing import Callable

from supabase import AsyncClient

from .auth import AuthFailure, open_session
from .config import Config
from .credential_store import CredentialStore
from .instructions import Instruction, InstructionService
from .pairing import Pairing, create_pairing, fetch_current, revoke_pairing, send_heartbeat

log = logging.getLogger(__name__)


class ConnectionState(Enum):
    CONNECTED = "Connected"
    CONNECTING = "Connecting"
    DISCONNECTED = "Disconnected"
    RECONNECTING = "Reconnecting"
    AUTH_FAILURE = "Authentication failure"


class UserFacingError(RuntimeError):
    """Error whose message is safe and useful to show to the user as-is."""


class Engine:
    def __init__(self, cfg: Config, store: CredentialStore, emit: Callable[[str, object], None]) -> None:
        self._cfg, self._store, self._emit = cfg, store, emit
        self.pc_name = platform.node() or "Windows PC"
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._ready = threading.Event()
        self._client: AsyncClient | None = None
        self._instructions: InstructionService | None = None
        self._last_pairing: Pairing | None = None
        self._history_loaded_for: tuple[str, str] | None = None
        self._rt_error: str | None = None
        self._generate_after_connect = False

    # ───────────── lifecycle ─────────────
    def start(self) -> None:
        self._thread = threading.Thread(target=self._thread_main, name="engine", daemon=True)
        self._thread.start()
        self._ready.wait(5)

    def stop(self) -> None:
        if self._loop:
            self._loop.call_soon_threadsafe(self._stop.set)

    def _thread_main(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._stop, self._wake = asyncio.Event(), asyncio.Event()
        self._reconnect, self._rt_ok = asyncio.Event(), asyncio.Event()
        self._ready.set()
        try:
            self._loop.run_until_complete(self._run())
        except Exception:
            log.exception("Engine crashed")
            self._emit("error", "The background engine stopped unexpectedly. See the log file.")

    # ───────────── commands (called from the GUI thread) ─────────────
    def generate_code(self) -> None: self._submit(self._generate_code)
    def revoke_pairing(self) -> None: self._submit(self._revoke)
    def regenerate_credentials(self) -> None: self._submit(self._regenerate)
    def clear_history(self) -> None: self._submit(self._clear_history)

    def _submit(self, coro_fn) -> None:
        if not self._loop:
            raise RuntimeError("Engine not started")
        future = asyncio.run_coroutine_threadsafe(coro_fn(), self._loop)
        future.add_done_callback(self._report_failure)

    def _report_failure(self, future) -> None:
        if future.cancelled():
            return
        exc = future.exception()
        if exc is not None:
            log.error("Command failed: %s", exc, exc_info=exc)
            self._emit("error", str(exc) if isinstance(exc, UserFacingError) else f"Operation failed: {exc}")

    # ───────────── main connection loop ─────────────
    async def _run(self) -> None:
        backoff, first = 1.0, True
        while not self._stop.is_set():
            self._reconnect.clear()
            self._set_state(ConnectionState.CONNECTING if first else ConnectionState.RECONNECTING)
            first = False
            try:
                await self._session_cycle()
                backoff = 1.0
            except AuthFailure as exc:
                log.error("Authentication failure: %s", exc)
                self._set_state(ConnectionState.AUTH_FAILURE, str(exc))
                await self._sleep(60)
            except Exception as exc:  # network loss, timeouts, server errors
                log.warning("Connection cycle failed: %s", exc)
                self._set_state(ConnectionState.DISCONNECTED, "Network or server unreachable")
                await self._sleep(backoff)
                backoff = min(backoff * 2, 30.0)

    async def _sleep(self, seconds: float) -> None:
        """Sleep, but wake early on stop or an explicit reconnect request."""
        for _ in range(int(seconds * 2)):
            if self._stop.is_set() or self._reconnect.is_set():
                return
            await asyncio.sleep(0.5)

    async def _session_cycle(self) -> None:
        client = await open_session(self._cfg, self._store)
        self._client = client
        self._instructions = InstructionService(client, lambda i: self._emit("instruction", i))
        try:
            await self._set_realtime_token(client)
            await self._subscribe(client)
            await self._refresh(force_emit=True)
            self._set_state(ConnectionState.CONNECTED)
            if self._generate_after_connect:
                self._generate_after_connect = False
                await self._generate_code()
            await self._maintain()
        finally:
            self._client, self._instructions = None, None
            await self._close(client)

    async def _maintain(self) -> None:
        last_heartbeat = last_sync = time.monotonic()
        await send_heartbeat(self._client)
        while not (self._stop.is_set() or self._reconnect.is_set()):
            if self._rt_error:
                raise ConnectionError(self._rt_error)
            try:
                await asyncio.wait_for(self._wake.wait(), timeout=2)
                woke = True
            except asyncio.TimeoutError:
                woke = False
            now = time.monotonic()
            if now - last_heartbeat >= self._cfg.heartbeat_seconds:
                await send_heartbeat(self._client)
                last_heartbeat = now
            if woke or now - last_sync >= self._cfg.sync_poll_seconds:
                self._wake.clear()
                await self._refresh()
                last_sync = now

    # ───────────── realtime ─────────────
    async def _set_realtime_token(self, client: AsyncClient) -> None:
        session = await client.auth.get_session()
        if session is not None:
            result = client.realtime.set_auth(session.access_token)
            if inspect.isawaitable(result):
                await result

    async def _subscribe(self, client: AsyncClient) -> None:
        self._rt_error = None
        self._rt_ok.clear()
        channel = client.channel("pc-listener")

        def wake(_payload) -> None:   # payload content is ignored on purpose; we re-query state
            self._wake.set()

        channel.on_postgres_changes(event="*", callback=wake, table="messages", schema="public")
        channel.on_postgres_changes(event="*", callback=wake, table="pairings", schema="public")

        def on_status(status, err) -> None:
            value = getattr(status, "value", str(status))
            if value == "SUBSCRIBED":
                self._rt_ok.set()
            elif value in ("CHANNEL_ERROR", "TIMED_OUT", "CLOSED"):
                self._rt_error = f"Realtime channel {value.lower()}" + (f": {err}" if err else "")

        await channel.subscribe(on_status)
        try:
            await asyncio.wait_for(self._rt_ok.wait(), timeout=15)
        except asyncio.TimeoutError as exc:
            raise ConnectionError("Realtime subscription timed out") from exc

    @staticmethod
    async def _close(client: AsyncClient) -> None:
        try:
            await client.remove_all_channels()
        except Exception as exc:
            log.debug("Closing realtime channels failed: %s", exc)

    # ───────────── state synchronisation ─────────────
    async def _refresh(self, force_emit: bool = False) -> None:
        client = self._require_client()
        pairing = await fetch_current(client)
        if force_emit or pairing != self._last_pairing:
            self._last_pairing = pairing
            self._emit("pairing", pairing)
        if pairing and pairing.status == "active":
            key = (pairing.id, pairing.status)
            if self._history_loaded_for != key:
                history = await self._instructions.load_history(pairing.id, self._cfg.history_limit)
                self._history_loaded_for = key
                self._emit("history", history)
            await self._instructions.sync_pending(pairing.id)
        else:
            self._history_loaded_for = None

    # ───────────── command implementations ─────────────
    def _require_client(self) -> AsyncClient:
        if self._client is None:
            raise UserFacingError("Not connected to the server yet. Try again in a moment.")
        return self._client

    async def _generate_code(self) -> None:
        client = self._require_client()
        current = await fetch_current(client)
        if current and current.status == "active":
            raise UserFacingError("A phone is already paired. Revoke the pairing before generating a new code.")
        code = await create_pairing(client, self.pc_name)
        expires = datetime.now() + timedelta(minutes=self._cfg.pairing_code_ttl_minutes)
        self._emit("code", (code, expires))
        await self._refresh(force_emit=True)

    async def _revoke(self) -> None:
        await revoke_pairing(self._require_client())
        self._emit("code", None)
        await self._refresh(force_emit=True)

    async def _regenerate(self) -> None:
        """Revoke, discard this PC's identity, and start over with a new one and a fresh code."""
        client = self._require_client()
        await revoke_pairing(client)          # idempotent; raises (and aborts) if offline
        await client.auth.sign_out()
        self._store.clear_refresh_token()
        self._generate_after_connect = True
        self._last_pairing, self._history_loaded_for = None, None
        self._emit("code", None)
        self._emit("pairing", None)
        self._emit("history", [])
        self._reconnect.set()                 # _maintain exits; _run opens a fresh identity

    async def _clear_history(self) -> None:
        pairing = self._last_pairing
        if not pairing or pairing.status != "active":
            raise UserFacingError("There is no active pairing whose history can be cleared.")
        await self._instructions.clear_history(pairing.id)
        self._emit("history", [])

    def _set_state(self, state: ConnectionState, detail: str = "") -> None:
        self._emit("state", (state, detail))
