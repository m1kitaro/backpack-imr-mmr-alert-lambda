import base64

import httpx
from httpx import Response, Request

from backpack_lending.auth import build_signing_string, derive_public_key_b64, sign_ed25519_base64
from backpack_lending.client import BackpackClient


def test_get_borrow_lend_positions_sends_signed_headers():
    seed = b"\x02" * 32
    seed_b64 = base64.b64encode(seed).decode()
    pub_b64 = derive_public_key_b64(seed_b64)

    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        if request.method == "GET" and str(request.url) == "https://api.backpack.exchange/api/v1/borrowLend/positions":
            return Response(200, json=[])
        return Response(500, json={"error": "unexpected"})

    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(base_url="https://api.backpack.exchange", transport=transport)

    client = BackpackClient(
        secret_seed_b64=seed_b64,
        api_key_b64=pub_b64,
        base_url="https://api.backpack.exchange",
        window_ms=5000,
        now_ms=lambda: 1700000000000,
        _client=http_client,
    )
    with client:
        data = client.get_borrow_lend_positions()

    assert data == []
    assert len(seen) == 1

    req = seen[0]
    assert req.headers["X-API-KEY"] == pub_b64
    assert req.headers["X-TIMESTAMP"] == "1700000000000"
    assert req.headers["X-WINDOW"] == "5000"

    signing = build_signing_string(
        instruction="borrowLendPositionQuery", params=None, timestamp_ms=1700000000000, window_ms=5000
    )
    expected_sig = sign_ed25519_base64(secret_seed_b64=seed_b64, message=signing)
    assert req.headers["X-SIGNATURE"] == expected_sig


def test_get_margin_account_summary_includes_query_param_in_signature():
    seed = b"\x03" * 32
    seed_b64 = base64.b64encode(seed).decode()
    pub_b64 = derive_public_key_b64(seed_b64)

    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        if request.method == "GET" and str(request.url).startswith(
            "https://api.backpack.exchange/api/v1/capital/collateral"
        ):
            return Response(200, json={"borrowLiability": "1", "mmf": "0.1", "marginFraction": "0.2"})
        return Response(500, json={"error": "unexpected"})

    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(base_url="https://api.backpack.exchange", transport=transport)

    client = BackpackClient(
        secret_seed_b64=seed_b64,
        api_key_b64=pub_b64,
        base_url="https://api.backpack.exchange",
        window_ms=5000,
        now_ms=lambda: 1700000000001,
        _client=http_client,
    )
    with client:
        data = client.get_margin_account_summary(subaccount_id=7)

    assert data["borrowLiability"] == "1"
    assert len(seen) == 1

    req = seen[0]
    assert req.url.params.get("subaccountId") == "7"

    signing = build_signing_string(
        instruction="collateralQuery",
        params={"subaccountId": 7},
        timestamp_ms=1700000000001,
        window_ms=5000,
    )
    expected_sig = sign_ed25519_base64(secret_seed_b64=seed_b64, message=signing)
    assert req.headers["X-SIGNATURE"] == expected_sig


def test_get_borrow_lend_estimated_liquidation_price_signs_borrow_query():
    seed = b"\x06" * 32
    seed_b64 = base64.b64encode(seed).decode()
    pub_b64 = derive_public_key_b64(seed_b64)

    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        if request.method == "GET" and str(request.url).startswith(
            "https://api.backpack.exchange/api/v1/borrowLend/position/liquidationPrice"
        ):
            return Response(200, json={"liquidationPrice": "100", "markPrice": "125"})
        return Response(500, json={"error": "unexpected"})

    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(base_url="https://api.backpack.exchange", transport=transport)

    client = BackpackClient(
        secret_seed_b64=seed_b64,
        api_key_b64=pub_b64,
        base_url="https://api.backpack.exchange",
        window_ms=5000,
        now_ms=lambda: 1700000000002,
        _client=http_client,
    )

    payload = {"quantity": "1.23", "side": "Borrow", "symbol": "SOL"}
    borrow_b64 = BackpackClient.encode_borrow_lend_execute_payload_b64(payload)

    with client:
        out = client.get_borrow_lend_estimated_liquidation_price(
            execute_payload=payload,
            instruction="borrowLendExecute",
        )

    assert out["liquidationPrice"] == "100"
    assert len(seen) == 1
    req = seen[0]
    assert req.url.params.get("borrow") == borrow_b64

    signing = build_signing_string(
        instruction="borrowLendExecute",
        params={"borrow": borrow_b64},
        timestamp_ms=1700000000002,
        window_ms=5000,
    )
    expected_sig = sign_ed25519_base64(secret_seed_b64=seed_b64, message=signing)
    assert req.headers["X-SIGNATURE"] == expected_sig


