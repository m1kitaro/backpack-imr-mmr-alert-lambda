from __future__ import annotations

from dataclasses import dataclass
import base64
import json
from typing import Any, Callable, Mapping

import httpx

from . import config
from .auth import SignedHeaders, build_signing_string, derive_public_key_b64, sign_ed25519_base64


def _default_now_ms() -> int:
    # 過度な依存を避けるため標準ライブラリのみで取得
    import time

    return int(time.time() * 1000)


@dataclass
class BackpackClient:
    secret_seed_b64: str
    api_key_b64: str | None = None
    base_url: str = "https://api.backpack.exchange"
    window_ms: int = 5000
    now_ms: Callable[[], int] = _default_now_ms
    _client: httpx.Client | None = None

    @classmethod
    def from_env(cls) -> "BackpackClient":
        secret = config.require_env("BACKPACK_API_SECRET_B64")
        api_key = config._getenv("BACKPACK_API_KEY_B64")
        base_url = config.get_str_env("BACKPACK_BASE_URL", "https://api.backpack.exchange")
        window_ms = config.get_int_env("BACKPACK_WINDOW_MS", 5000)
        return cls(secret_seed_b64=secret, api_key_b64=api_key, base_url=base_url, window_ms=window_ms)

    def __enter__(self) -> "BackpackClient":
        if self._client is None:
            self._client = httpx.Client(base_url=self.base_url, timeout=20.0)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    def _get_http(self) -> httpx.Client:
        # 明示的に with を使わなくても動くようにする（ローカルスクリプトの利便性）
        if self._client is None:
            self._client = httpx.Client(base_url=self.base_url, timeout=20.0)
        return self._client

    def _resolved_api_key_b64(self) -> str:
        if self.api_key_b64:
            return self.api_key_b64
        return derive_public_key_b64(self.secret_seed_b64)

    def _sign_headers(self, *, instruction: str, params: Mapping[str, Any] | None) -> SignedHeaders:
        ts = int(self.now_ms())
        window = int(self.window_ms)
        msg = build_signing_string(instruction=instruction, params=params, timestamp_ms=ts, window_ms=window)
        sig = sign_ed25519_base64(secret_seed_b64=self.secret_seed_b64, message=msg)
        return SignedHeaders(
            api_key_b64=self._resolved_api_key_b64(),
            signature_b64=sig,
            timestamp_ms=ts,
            window_ms=window,
        )

    def get_borrow_lend_positions(self) -> list[dict[str, Any]]:
        """
        GET /api/v1/borrowLend/positions
        Instruction: borrowLendPositionQuery
        """
        headers = self._sign_headers(instruction="borrowLendPositionQuery", params=None).as_http_headers()
        resp = self._get_http().get("/api/v1/borrowLend/positions", headers=headers)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, list):
            raise TypeError("Expected list JSON response for borrowLend positions")
        # OpenAPI上は配列アイテムが BorrowLendPositionWithMargin
        return data

    def get_margin_account_summary(self, *, subaccount_id: int | None = None) -> dict[str, Any]:
        """
        GET /api/v1/capital/collateral
        Instruction: collateralQuery
        """
        params: dict[str, Any] | None = None
        query: dict[str, Any] | None = None
        if subaccount_id is not None:
            params = {"subaccountId": int(subaccount_id)}
            query = {"subaccountId": int(subaccount_id)}

        headers = self._sign_headers(instruction="collateralQuery", params=params).as_http_headers()
        resp = self._get_http().get("/api/v1/capital/collateral", headers=headers, params=query)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, dict):
            raise TypeError("Expected object JSON response for margin account summary")
        return data

    @staticmethod
    def encode_borrow_lend_execute_payload_b64(payload: Mapping[str, Any]) -> str:
        """
        openapi.json:
          - `borrow` query param は「BorrowLendExecutePayload を standard base64 encoded json」にしたもの
        """
        raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        return base64.b64encode(raw).decode("utf-8")

    def get_borrow_lend_estimated_liquidation_price(
        self,
        *,
        execute_payload: Mapping[str, Any],
        instruction: str,
        subaccount_id: int | None = None,
    ) -> dict[str, Any]:
        """
        GET /api/v1/borrowLend/position/liquidationPrice

        openapi.json 上は query:
          - borrow: base64(json(BorrowLendExecutePayload)) (required)
          - subaccountId (optional)

        返却: PositionEstimatedLiquidationPrice { liquidationPrice, markPrice }

        NOTE:
        - このエンドポイントは openapi.json に instruction の記載が無いので、呼び出し側で instruction を指定する。
        """
        borrow_b64 = self.encode_borrow_lend_execute_payload_b64(execute_payload)
        query: dict[str, Any] = {"borrow": borrow_b64}
        params_for_sign: dict[str, Any] = {"borrow": borrow_b64}
        if subaccount_id is not None:
            query["subaccountId"] = int(subaccount_id)
            params_for_sign["subaccountId"] = int(subaccount_id)

        headers = self._sign_headers(instruction=instruction, params=params_for_sign).as_http_headers()
        resp = self._get_http().get("/api/v1/borrowLend/position/liquidationPrice", headers=headers, params=query)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, dict):
            raise TypeError("Expected object JSON response for estimated liquidation price")
        return data


