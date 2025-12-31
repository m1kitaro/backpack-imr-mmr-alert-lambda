from __future__ import annotations

import os


class ConfigError(RuntimeError):
    pass


def _getenv(name: str) -> str | None:
    v = os.getenv(name)
    if v is None:
        return None
    v = v.strip()
    return v or None


def require_env(name: str) -> str:
    v = _getenv(name)
    if v is None:
        raise ConfigError(f"Missing required environment variable: {name}")
    return v


def get_int_env(name: str, default: int) -> int:
    v = _getenv(name)
    if v is None:
        return default
    return int(v)


def get_str_env(name: str, default: str) -> str:
    v = _getenv(name)
    if v is None:
        return default
    return v



