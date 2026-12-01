"""Device identity: an anonymous Supabase user whose refresh token lives in the credential store."""
from __future__ import annotations

import logging

from supabase import AsyncClient, create_async_client

try:  # package was renamed across supabase-py releases
    from supabase_auth.errors import AuthApiError
except ImportError:  # pragma: no cover
    from gotrue.errors import AuthApiError

from .config import Config
from .credential_store import CredentialStore

log = logging.getLogger(__name__)


class AuthFailure(RuntimeError):
    """The server rejected this device's credentials (as opposed to a network problem)."""


async def open_session(cfg: Config, store: CredentialStore) -> AsyncClient:
    """Create a client and restore (or, on first run, create) this device's identity.

    Network errors propagate unchanged so the caller retries. If stored credentials are
    rejected we do NOT silently mint a new identity (that would orphan the pairing);
    we raise AuthFailure and let the user choose "Regenerate credentials".
    """
    client = await create_async_client(cfg.supabase_url, cfg.supabase_anon_key)
    token = store.load_refresh_token()
    try:
        if token:
            response = await client.auth.refresh_session(token)
        else:
            log.info("First run: creating a new device identity")
            response = await client.auth.sign_in_anonymously()
    except AuthApiError as exc:
        raise AuthFailure(f"Authentication was rejected by the server ({exc.message}).") from exc

    if response.session is None:
        raise AuthFailure("The server did not return a session.")
    store.save_refresh_token(response.session.refresh_token)

    def persist_rotated_token(event, session) -> None:  # refresh tokens rotate; keep ours current
        if session is not None and session.refresh_token:
            store.save_refresh_token(session.refresh_token)

    client.auth.on_auth_state_change(persist_rotated_token)
    return client
