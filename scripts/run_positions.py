from __future__ import annotations

import json
from decimal import Decimal
import sys
from pathlib import Path

import httpx

# `python scripts/run_positions.py` で実行した場合でもパッケージを import できるようにする
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backpack_lending.client import BackpackClient
from backpack_lending.config import ConfigError, _getenv
from backpack_lending.discord import DiscordWebhookMessage, send_discord_webhook
from backpack_lending.alert_levels import IMR_LEVELS, MMR_LEVELS, pick_level
from backpack_lending.discord_cards import MarginAlertCardInput, build_margin_alert_embed
from backpack_lending.imr_mmr import calculate_imr_mmr_pct


def _maybe_run_estimated_liquidation_price(*, client: BackpackClient, positions: list[dict], summary: dict) -> None:
    """
    /api/v1/borrowLend/position/liquidationPrice を任意で試す。

    openapi.json:
      - query `borrow` は base64(json(BorrowLendExecutePayload))
      - BorrowLendExecutePayload: { quantity, side, symbol }

    instruction は openapi.json に明記が無いため env で指定する（既定: borrowLendExecute）。
    """
    # openapi.json に instruction が書かれていないため、複数候補を試せるようにする。
    # 既定は「Borrow/Lendの参照系」である borrowLendPositionQuery を先に試す。
    instructions_env = _getenv("BL_LIQ_INSTRUCTIONS")
    if instructions_env:
        instructions = [s.strip() for s in instructions_env.split(",") if s.strip()]
    else:
        instructions = [_getenv("BL_LIQ_INSTRUCTION") or "borrowLendPositionQuery", "borrowLendExecute"]

    # Mode A: 明示指定で1回だけ試す
    symbol = _getenv("BL_LIQ_SYMBOL")
    quantity = _getenv("BL_LIQ_QUANTITY")
    side = _getenv("BL_LIQ_SIDE") or "Borrow"
    if symbol and quantity:
        payload = {"quantity": quantity, "side": side, "symbol": symbol}
        for inst in instructions:
            try:
                out = client.get_borrow_lend_estimated_liquidation_price(execute_payload=payload, instruction=inst)
                print(f"estimatedLiquidationPrice(single): instruction={inst} -> {out}")
                return
            except httpx.HTTPStatusError as e:
                body = e.response.text
                try:
                    body_json = e.response.json()
                except Exception:
                    body_json = None
                print(
                    "estimatedLiquidationPrice(single): "
                    f"instruction={inst} -> HTTP {e.response.status_code} body={body_json or body}"
                )
            except Exception as e:
                print(f"estimatedLiquidationPrice(single): instruction={inst} -> ERROR: {e}")
        return

    # Mode B: positions から推定して全部試す（明示的にONにした場合のみ）
    if (_getenv("BL_LIQ_FROM_POSITIONS") or "").lower() not in {"1", "true", "yes"}:
        return

    print("estimatedLiquidationPrice(fromPositions): enabled")
    for p in positions:
        sym = p.get("symbol")
        netq = str(p.get("netQuantity", ""))
        if not sym or not netq:
            continue

        # NOTE: Borrow/Lend positions の side がレスポンスに無いので、符号から推定する
        # - netQuantity が '-' で始まる場合: Borrow
        # - それ以外: Lend
        inferred_side = "Borrow" if netq.startswith("-") else "Lend"
        qty = netq[1:] if netq.startswith("-") else netq
        payload = {"quantity": qty, "side": inferred_side, "symbol": sym}
        for inst in instructions:
            try:
                out = client.get_borrow_lend_estimated_liquidation_price(execute_payload=payload, instruction=inst)
                print(f"  {sym} side={inferred_side} quantity={qty} instruction={inst} -> {out}")
                break
            except httpx.HTTPStatusError as e:
                body = e.response.text
                try:
                    body_json = e.response.json()
                except Exception:
                    body_json = None
                print(
                    f"  {sym} side={inferred_side} quantity={qty} instruction={inst} -> "
                    f"HTTP {e.response.status_code} body={body_json or body}"
                )
            except Exception as e:
                print(f"  {sym} side={inferred_side} quantity={qty} instruction={inst} -> ERROR: {e}")


def main() -> int:
    try:
        client = BackpackClient.from_env()
    except ConfigError as e:
        print("Config error:", e)
        print("")
        print("Set required env vars in the SAME terminal session, then rerun.")
        print("")
        print("Windows CMD example:")
        print('  set BACKPACK_API_SECRET_B64="(your_base64_secret_seed)"')
        print('  set BACKPACK_API_KEY_B64="(your_base64_public_key)"   (optional)')
        print('  set DISCORD_WEBHOOK_URL="(your_discord_webhook_url)"  (optional)')
        print("  python -m scripts.run_positions")
        print("")
        print("PowerShell example:")
        print('  $env:BACKPACK_API_SECRET_B64="(your_base64_secret_seed)"')
        print('  $env:BACKPACK_API_KEY_B64="(your_base64_public_key)"   # optional')
        print('  $env:DISCORD_WEBHOOK_URL="(your_discord_webhook_url)"  # optional')
        print("  python -m scripts.run_positions")
        return 2

    with client:
        positions = client.get_borrow_lend_positions()
        summary = client.get_margin_account_summary()

    # IMR/MMR を計算して表示（ユーザー要件）
    imr_mmr = calculate_imr_mmr_pct(summary)
    print("IMR%:", imr_mmr.imr_pct)
    print("MMR%:", imr_mmr.mmr_pct)

    print("positionsCount:", len(positions))

    webhook_url = _getenv("DISCORD_WEBHOOK_URL")
    imr_notify_min = Decimal(_getenv("IMR_NOTIFY_MIN_PCT") or "80")
    mmr_notify_min = Decimal(_getenv("MMR_NOTIFY_MIN_PCT") or "20")
    imr_level = pick_level(imr_mmr.imr_pct, IMR_LEVELS) if imr_mmr.imr_pct >= imr_notify_min else None
    mmr_level = pick_level(imr_mmr.mmr_pct, MMR_LEVELS) if imr_mmr.mmr_pct >= mmr_notify_min else None

    mention_text = _getenv("DISCORD_MENTION_TEXT") or "@here"
    mention_imr_pct = Decimal(_getenv("DISCORD_MENTION_IMR_PCT") or "90")
    mention_mmr_pct = Decimal(_getenv("DISCORD_MENTION_MMR_PCT") or "20")
    should_mention = (imr_mmr.imr_pct >= mention_imr_pct) or (imr_mmr.mmr_pct >= mention_mmr_pct)
    mention_prefix = f"{mention_text}\n" if should_mention and mention_text else ""

    should_notify = (imr_level is not None) or (mmr_level is not None)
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
        send_discord_webhook(
            webhook_url=webhook_url,
            message=DiscordWebhookMessage(
                content=mention_prefix.strip(),
                embeds=[embed],
            ),
        )

    _maybe_run_estimated_liquidation_price(client=client, positions=positions, summary=summary)

    print(json.dumps({"positions": positions, "summary": summary}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


