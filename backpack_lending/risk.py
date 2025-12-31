from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping


class RiskEvalError(ValueError):
    pass


def _to_decimal(v: Any, *, field: str) -> Decimal:
    if v is None:
        raise RiskEvalError(f"Missing required field for risk evaluation: {field}")
    try:
        return Decimal(str(v))
    except (InvalidOperation, ValueError) as e:
        raise RiskEvalError(f"Invalid decimal for {field}: {v!r}") from e


@dataclass(frozen=True)
class MarginRiskResult:
    is_risky: bool
    margin_fraction: Decimal | None
    maintenance_margin_fraction: Decimal | None
    threshold: Decimal | None
    multiplier: Decimal
    borrow_liability: Decimal | None
    reason: str


def evaluate_margin_liquidation_risk(
    summary: Mapping[str, Any],
    *,
    multiplier: Decimal,
) -> MarginRiskResult:
    """
    `MarginAccountSummary` の `marginFraction` と `mmf` を使った単純な閾値判定。

    危険判定:
      marginFraction <= mmf * multiplier

    marginFraction が無い（openapi上 required ではない）場合は判定できないため安全側（通知しない）。
    """
    borrow_liability = None
    if "borrowLiability" in summary:
        try:
            borrow_liability = _to_decimal(summary.get("borrowLiability"), field="borrowLiability")
        except RiskEvalError:
            # borrowLiabilityは必須だが、ここでは壊れていても通知判定を止める（安全側）
            borrow_liability = None

    # 借りが無ければ清算リスク通知の対象外（MVP方針）
    if borrow_liability is not None and borrow_liability <= 0:
        return MarginRiskResult(
            is_risky=False,
            margin_fraction=None,
            maintenance_margin_fraction=None,
            threshold=None,
            multiplier=multiplier,
            borrow_liability=borrow_liability,
            reason="borrowLiability <= 0",
        )

    if "marginFraction" not in summary or summary.get("marginFraction") is None:
        return MarginRiskResult(
            is_risky=False,
            margin_fraction=None,
            maintenance_margin_fraction=None,
            threshold=None,
            multiplier=multiplier,
            borrow_liability=borrow_liability,
            reason="marginFraction missing",
        )

    margin_fraction = _to_decimal(summary.get("marginFraction"), field="marginFraction")
    mmf = _to_decimal(summary.get("mmf"), field="mmf")
    threshold = mmf * multiplier
    is_risky = margin_fraction <= threshold

    return MarginRiskResult(
        is_risky=is_risky,
        margin_fraction=margin_fraction,
        maintenance_margin_fraction=mmf,
        threshold=threshold,
        multiplier=multiplier,
        borrow_liability=borrow_liability,
        reason="marginFraction <= mmf * multiplier" if is_risky else "ok",
    )



