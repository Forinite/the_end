"""Protected local credential storage.

Uses the OS keyring, which on Windows is Credential Manager (encrypted with the user's
DPAPI key). Only the Supabase refresh token is stored; nothing is kept in plaintext files.
"""
from __future__ import annotations

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

_SERVICE = "RemotePCControl"
_ACCOUNT = "supabase-refresh-token"


class CredentialStoreError(RuntimeError):
    pass


class CredentialStore:
    def load_refresh_token(self) -> str | None:
        try:
            return keyring.get_password(_SERVICE, _ACCOUNT)
        except KeyringError as exc:
            raise CredentialStoreError(f"Cannot read the secure credential store: {exc}") from exc

    def save_refresh_token(self, token: str) -> None:
        try:
            keyring.set_password(_SERVICE, _ACCOUNT, token)
        except KeyringError as exc:
            raise CredentialStoreError(f"Cannot write the secure credential store: {exc}") from exc

    def clear_refresh_token(self) -> None:
        try:
            keyring.delete_password(_SERVICE, _ACCOUNT)
        except PasswordDeleteError:
            pass  # nothing stored
        except KeyringError as exc:
            raise CredentialStoreError(f"Cannot clear the secure credential store: {exc}") from exc
