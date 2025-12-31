from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping


class ImrMmrError(ValueError):
    pass


def _to_decimal(v: Any, *, field: str) -> Decimal:
    if v is None:
        raise ImrMmrError(f"Missing required field: {field}")
    try:
        return Decimal(str(v))
    except (InvalidOperation, ValueError) as e:
        raise ImrMmrError(f"Invalid decimal for {field}: {v!r}") from e


@dataclass(frozen=True)
class ImrMmrResult:
    """
    IMR/MMR (%) を `MarginAccountSummary` から導出した結果。

    定義（ユーザー要件）:
      IMR = 初期証拠金残高 ÷ 純資産
      MMR = 維持証拠金残高 ÷ 純資産

    本実装（MVP）では、APIレスポンスから以下で近似する:
      初期証拠金残高 ~= liabilitiesValue * imf
      維持証拠金残高 ~= liabilitiesValue * mmf
      純資産 = netEquity

    よって:
      IMR% = (liabilitiesValue * imf / netEquity) * 100
      MMR% = (liabilitiesValue * mmf / netEquity) * 100
    """

    imr_pct: Decimal
    mmr_pct: Decimal
    net_equity: Decimal
    liabilities_value: Decimal
    imf: Decimal
    mmf: Decimal


def calculate_imr_mmr_pct(summary: Mapping[str, Any]) -> ImrMmrResult:
    """
    `GET /api/v1/capital/collateral` のレスポンス `MarginAccountSummary` から IMR/MMR(%) を計算する。
    """
    net_equity = _to_decimal(summary.get("netEquity"), field="netEquity")
    if net_equity <= 0:
        raise ImrMmrError(f"netEquity must be > 0 (got {net_equity})")

    liabilities_value = _to_decimal(summary.get("liabilitiesValue"), field="liabilitiesValue")
    imf = _to_decimal(summary.get("imf"), field="imf")
    mmf = _to_decimal(summary.get("mmf"), field="mmf")

    imr_pct = (liabilities_value * imf / net_equity) * Decimal("100")
    mmr_pct = (liabilities_value * mmf / net_equity) * Decimal("100")

    return ImrMmrResult(
        imr_pct=imr_pct,
        mmr_pct=mmr_pct,
        net_equity=net_equity,
        liabilities_value=liabilities_value,
        imf=imf,
        mmf=mmf,
    )



