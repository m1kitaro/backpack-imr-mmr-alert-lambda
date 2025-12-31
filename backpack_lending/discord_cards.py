from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from .alert_levels import AlertLevel
from .discord import iso8601_utc_now


def _color_for_level(level: AlertLevel) -> int:
    """
    Discord Embed color is an integer (0xRRGGBB).
    """
    if level.kind == "IMR":
        mapping = {
            Decimal("70"): 0x57F287,  # green
            Decimal("80"): 0xFEE75C,  # yellow
            Decimal("90"): 0xF1A93B,  # orange
            Decimal("95"): 0xED4245,  # red
            Decimal("98"): 0x992D22,  # dark red
        }
        return mapping.get(level.threshold_pct, 0x5865F2)
    # MMR
    mapping = {
        Decimal("10"): 0x57F287,
        Decimal("20"): 0xFEE75C,
        Decimal("50"): 0xF1A93B,
        Decimal("80"): 0xED4245,
        Decimal("95"): 0x992D22,
    }
    return mapping.get(level.threshold_pct, 0x5865F2)


def _max_color(levels: list[AlertLevel]) -> int:
    if not levels:
        return 0x5865F2  # blurple
    # pick "most severe" by highest threshold among all levels
    best = max(levels, key=lambda lv: lv.threshold_pct)
    return _color_for_level(best)


@dataclass(frozen=True)
class MarginAlertCardInput:
    imr_pct: Decimal
    mmr_pct: Decimal
    positions_count: int
    net_equity: Decimal | None = None
    liabilities_value: Decimal | None = None
    imr_level: AlertLevel | None = None
    mmr_level: AlertLevel | None = None


def build_margin_alert_embed(inp: MarginAlertCardInput) -> dict[str, Any]:
    triggered_levels: list[AlertLevel] = [lv for lv in [inp.imr_level, inp.mmr_level] if lv is not None]
    color = _max_color(triggered_levels)

    fields: list[dict[str, Any]] = [
        {"name": "IMR (%)", "value": str(inp.imr_pct), "inline": True},
        {"name": "MMR (%)", "value": str(inp.mmr_pct), "inline": True},
    ]

    # Discord embed の inline フィールドは 3つ並ぶと同じ行になりやすい。
    # ここでは「上段: IMR/MMR」「下段: netEquity/liabilitiesValue」にしたいので、
    # 2つ目の後に改行用の空フィールドを挿入する。
    if inp.net_equity is not None or inp.liabilities_value is not None:
        fields.append({"name": "\u200b", "value": "\u200b", "inline": False})

    if inp.net_equity is not None:
        fields.append({"name": "netEquity", "value": str(inp.net_equity), "inline": True})
    if inp.liabilities_value is not None:
        fields.append({"name": "liabilitiesValue", "value": str(inp.liabilities_value), "inline": True})

    if inp.imr_level is not None:
        fields.append(
            {
                "name": f"IMR {inp.imr_level.emoji} {inp.imr_level.threshold_pct}%",
                "value": f"{inp.imr_level.title}\n{inp.imr_level.guidance}",
                "inline": False,
            }
        )
    if inp.mmr_level is not None:
        fields.append(
            {
                "name": f"MMR {inp.mmr_level.emoji} {inp.mmr_level.threshold_pct}%",
                "value": f"{inp.mmr_level.title}\n{inp.mmr_level.guidance}",
                "inline": False,
            }
        )

    return {
        "title": "Backpack Margin Alert",
        "color": color,
        "fields": fields,
        "timestamp": iso8601_utc_now(),
    }


