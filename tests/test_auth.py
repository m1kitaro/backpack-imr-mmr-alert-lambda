import base64

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from backpack_lending.auth import (
    build_signing_string,
    derive_public_key_b64,
    sign_ed25519_base64,
)


def test_build_signing_string_no_params():
    s = build_signing_string(instruction="borrowLendPositionQuery", params=None, timestamp_ms=123, window_ms=5000)
    assert s == "instruction=borrowLendPositionQuery&timestamp=123&window=5000"


def test_build_signing_string_with_params_sorted():
    s = build_signing_string(
        instruction="collateralQuery",
        params={"b": 2, "a": 1},
        timestamp_ms=123,
        window_ms=60000,
    )
    assert s == "instruction=collateralQuery&a=1&b=2&timestamp=123&window=60000"


def test_sign_ed25519_roundtrip_verify():
    seed = b"\x01" * 32
    seed_b64 = base64.b64encode(seed).decode()

    pub_b64 = derive_public_key_b64(seed_b64)
    pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(pub_b64))

    msg = "instruction=borrowLendPositionQuery&timestamp=1&window=5000"
    sig_b64 = sign_ed25519_base64(secret_seed_b64=seed_b64, message=msg)
    sig = base64.b64decode(sig_b64)

    # verify does not return anything; it raises on failure
    pub.verify(sig, msg.encode("utf-8"))


def test_derive_public_key_seed_must_be_32_bytes():
    bad_seed_b64 = base64.b64encode(b"\x01" * 31).decode()
    with pytest.raises(ValueError):
        derive_public_key_b64(bad_seed_b64)



