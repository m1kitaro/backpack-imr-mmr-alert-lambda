from __future__ import annotations

import json
from decimal import Decimal

from backpack_lending.client import BackpackClient
from backpack_lending.config import _getenv, get_str_env
from backpack_lending.discord import DiscordWebhookMessage, send_discord_webhook
from backpack_lending.alert_levels import IMR_LEVELS, MMR_LEVELS, pick_level
from backpack_lending.discord_cards import MarginAlertCardInput, build_margin_alert_embed
from backpack_lending.imr_mmr import calculate_imr_mmr_pct


def _get_decimal_env(name: str, default: str) -> Decimal:
    v = _getenv(name)
    if v is None:
        return Decimal(default)
    return Decimal(v)


def _format_alert_message(*, risk, summary: dict, positions: list[dict]) -> str:
    mf = risk.margin_fraction
    mmf = risk.maintenance_margin_fraction
    thr = risk.threshold
    borrow = risk.borrow_liability

    return "\n".join(
        [
            "Backpack liquidation risk threshold reached",
            f"- reason: {risk.reason}",
            f"- marginFraction: {mf}",
            f"- mmf: {mmf}",
            f"- threshold(mmf*multiplier): {thr} (multiplier={risk.multiplier})",
            f"- borrowLiability: {borrow}",
            f"- positionsCount: {len(positions)}",
        ]
    )


def run_once(
    *,
    client: BackpackClient,
    webhook_url: str | None,
    multiplier: Decimal,
    notify=send_discord_webhook,
) -> dict:
    with client:
        positions = client.get_borrow_lend_positions()
        summary = client.get_margin_account_summary()

    # 新要件: IMR/MMR(%) を計算し、閾値で通知する
    imr_mmr = calculate_imr_mmr_pct(summary)
    # 通知の最低閾値（スパム防止のため、デフォルトは高め）
    imr_notify_min = _get_decimal_env("IMR_NOTIFY_MIN_PCT", "80")
    mmr_notify_min = _get_decimal_env("MMR_NOTIFY_MIN_PCT", "20")

    imr_level = pick_level(imr_mmr.imr_pct, IMR_LEVELS) if imr_mmr.imr_pct >= imr_notify_min else None
    mmr_level = pick_level(imr_mmr.mmr_pct, MMR_LEVELS) if imr_mmr.mmr_pct >= mmr_notify_min else None

    # メンション条件（要件）: IMR>=90 または MMR>=20
    mention_text = get_str_env("DISCORD_MENTION_TEXT", "@here")
    mention_imr_pct = _get_decimal_env("DISCORD_MENTION_IMR_PCT", "90")
    mention_mmr_pct = _get_decimal_env("DISCORD_MENTION_MMR_PCT", "20")
    should_mention = (imr_mmr.imr_pct >= mention_imr_pct) or (imr_mmr.mmr_pct >= mention_mmr_pct)
    mention_prefix = f"{mention_text}\n" if should_mention and mention_text else ""

    should_notify = (imr_level is not None) or (mmr_level is not None)

    notified = False
    if should_notify and webhook_url:
        embed = build_margin_alert_embed(
            MarginAlertCardInput(
                imr_pct=imr_mmr.imr_pct,
                mmr_pct=imr_mmr.mmr_pct,
                positions_count=len(positions),
                net_equity=imr_mmr.net_equity,
                liabilities_value=imr_mmr.liabilities_value,
                imr_level=imr_level,
                mmr_level=mmr_level,
            )
        )
        # メンションは content に載せ、本文は embed に寄せる
        msg = DiscordWebhookMessage(content=mention_prefix.strip(), embeds=[embed])
        notify(webhook_url=webhook_url, message=msg)
        notified = True

    return {
        "ok": True,
        "notified": notified,
        "positionsCount": len(positions),
        "imrMmr": {
            "imrPct": str(imr_mmr.imr_pct),
            "mmrPct": str(imr_mmr.mmr_pct),
            "imrNotifyMinPct": str(imr_notify_min),
            "mmrNotifyMinPct": str(mmr_notify_min),
            "imrLevel": (str(imr_level.threshold_pct) if imr_level else None),
            "mmrLevel": (str(mmr_level.threshold_pct) if mmr_level else None),
            "shouldMention": should_mention,
        },
    }


def lambda_handler(event, context):  # noqa: ARG001
    """
    AWS Lambda entrypoint.
    - positions を取得
    - margin summary を取得
    - 閾値に達したら Discord 通知
    """
    client = BackpackClient.from_env()
    multiplier = _get_decimal_env("LIQUIDATION_MARGIN_MULTIPLIER", "1.2")
    webhook_url = get_str_env("DISCORD_WEBHOOK_URL", "")
    out = run_once(client=client, webhook_url=webhook_url or None, multiplier=multiplier)
    out["eventEcho"] = event if isinstance(event, dict) else {"raw": str(type(event))}
    return out


if __name__ == "__main__":
    # ローカル手動実行用
    print(json.dumps(lambda_handler({}, None), indent=2, ensure_ascii=False))


