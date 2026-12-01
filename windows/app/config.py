"""Application configuration. Environment-specific values come from .env / environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

APP_NAME = "Remote PC Control"
APP_VERSION = "0.1.0 (Stage 1)"


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


def app_data_dir() -> Path:
    """Per-user folder for logs and an optional .env (Windows: %LOCALAPPDATA%\\RemotePCControl)."""
    base = Path(os.environ.get("LOCALAPPDATA", Path.home()))
    folder = base / "RemotePCControl"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


@dataclass(frozen=True)
class Config:
    supabase_url: str
    supabase_anon_key: str
    heartbeat_seconds: int = 30          # presence ping interval
    sync_poll_seconds: int = 20          # safety-net catch-up; Realtime is the primary path
    online_threshold_seconds: int = 90   # a device is "online" if seen within this window
    pairing_code_ttl_minutes: int = 10   # must match the SQL function
    history_limit: int = 200


def load_config() -> Config:
    load_dotenv(Path.cwd() / ".env")
    load_dotenv(app_data_dir() / ".env")
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    key = os.environ.get("SUPABASE_ANON_KEY", "").strip()
    if not url.startswith("https://"):
        raise ConfigError("SUPABASE_URL is missing or is not an https:// URL. See .env.example.")
    if not key:
        raise ConfigError("SUPABASE_ANON_KEY is missing. See .env.example.")
    return Config(supabase_url=url, supabase_anon_key=key)
