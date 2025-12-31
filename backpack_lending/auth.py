from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any, Mapping

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def _b64decode(s: str) -> bytes:
    return base64.b64decode(s.encode("utf-8"))


def _b64encode(b: bytes) -> str:
    return base64.b64encode(b).decode("utf-8")


def derive_public_key_b64(secret_seed_b64: str) -> str:
    """
    `openapi.json` の説明に合わせ、secret(seed)から verifying key(公開鍵) を導出する。
    """
    seed = _b64decode(secret_seed_b64)
    if len(seed) != 32:
        raise ValueError("ED25519 seed must be 32 bytes after base64 decoding")
    priv = Ed25519PrivateKey.from_private_bytes(seed)
    pub = priv.public_key().public_bytes_raw()
    return _b64encode(pub)


def _stringify_value(v: Any) -> str:
    # 署名文字列は query string 形式。openapi.json の例に合わせてシンプルに文字列化する。
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return ""
    return str(v)


def build_param_query_string(params: Mapping[str, Any] | None) -> str:
    """
    openapi.json 記載:
    - key/value を key の辞書順で並べ、query string 形式にする
    """
    if not params:
        return ""
    parts: list[str] = []
    for k in sorted(params.keys()):
        parts.append(f"{k}={_stringify_value(params[k])}")
    return "&".join(parts)


def build_signing_string(
    *,
    instruction: str,
    params: Mapping[str, Any] | None,
    timestamp_ms: int,
    window_ms: int = 5000,
) -> str:
    """
    openapi.json 記載:
    - instruction を先頭に付与
    - params を key ソートして query string
    - 末尾に timestamp/window を追加（window省略時も5000を追加して署名）
    """
    base = f"instruction={instruction}"
    qs = build_param_query_string(params)
    if qs:
        base = f"{base}&{qs}"
    return f"{base}&timestamp={int(timestamp_ms)}&window={int(window_ms)}"


def sign_ed25519_base64(*, secret_seed_b64: str, message: str) -> str:
    seed = _b64decode(secret_seed_b64)
    if len(seed) != 32:
        raise ValueError("ED25519 seed must be 32 bytes after base64 decoding")
    priv = Ed25519PrivateKey.from_private_bytes(seed)
    sig = priv.sign(message.encode("utf-8"))
    return _b64encode(sig)


@dataclass(frozen=True)
class SignedHeaders:
    api_key_b64: str
    signature_b64: str
    timestamp_ms: int
    window_ms: int

    def as_http_headers(self) -> dict[str, str]:
        # OpenAPIの表記（大文字）に合わせる（HTTPヘッダは大文字小文字を区別しない）
        return {
            "X-API-KEY": self.api_key_b64,
            "X-SIGNATURE": self.signature_b64,
            "X-TIMESTAMP": str(int(self.timestamp_ms)),
            "X-WINDOW": str(int(self.window_ms)),
        }



