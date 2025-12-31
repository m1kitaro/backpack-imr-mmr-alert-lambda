from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable


@dataclass(frozen=True)
class AlertLevel:
    kind: str  # "IMR" or "MMR"
    threshold_pct: Decimal
    emoji: str
    title: str
    guidance: str


IMR_LEVELS: list[AlertLevel] = [
    AlertLevel(kind="IMR", threshold_pct=Decimal("98"), emoji="🔥", title="クリティカル通知（全額返済）", guidance="今すぐ全額返済を検討してください。"),
    AlertLevel(kind="IMR", threshold_pct=Decimal("95"), emoji="🚨", title="危険通知（一部緊急返済）", guidance="速やかに一部緊急返済を検討してください。"),
    AlertLevel(kind="IMR", threshold_pct=Decimal("90"), emoji="⚠️", title="警戒通知（一部返済推奨）", guidance="一部返済を推奨します（最重要）。"),
    AlertLevel(kind="IMR", threshold_pct=Decimal("80"), emoji="🟡", title="注意通知（返済準備）", guidance="返済準備を開始してください。"),
    AlertLevel(kind="IMR", threshold_pct=Decimal("70"), emoji="🟢", title="情報通知（監視開始）", guidance="監視を開始します。"),
]

MMR_LEVELS: list[AlertLevel] = [
    AlertLevel(kind="MMR", threshold_pct=Decimal("95"), emoji="🔥🔥", title="清算直前（最終警告）", guidance="最終警告です。直ちに全額対応してください。"),
    AlertLevel(kind="MMR", threshold_pct=Decimal("80"), emoji="🔥", title="清算接近（全額対応）", guidance="清算に接近しています。全額対応を検討してください。"),
    AlertLevel(kind="MMR", threshold_pct=Decimal("50"), emoji="🚨", title="緊急警告（大量返済）", guidance="大量返済を検討してください。"),
    AlertLevel(kind="MMR", threshold_pct=Decimal("20"), emoji="⚠️", title="早期警告（部分返済検討）", guidance="部分返済を検討してください。"),
    AlertLevel(kind="MMR", threshold_pct=Decimal("10"), emoji="🟢", title="情報通知", guidance="監視を継続します。"),
]


def pick_level(current_pct: Decimal, levels: Iterable[AlertLevel]) -> AlertLevel | None:
    """
    current_pct が threshold_pct 以上のもののうち、threshold_pct が最大のレベルを返す。
    """
    best: AlertLevel | None = None
    for lv in levels:
        if current_pct >= lv.threshold_pct and (best is None or lv.threshold_pct > best.threshold_pct):
            best = lv
    return best



