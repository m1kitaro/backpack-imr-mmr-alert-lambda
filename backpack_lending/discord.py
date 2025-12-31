from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import httpx


class DiscordNotifyError(RuntimeError):
    pass


def _truncate_discord_content(content: str, *, limit: int = 1900) -> str:
    # Discordはcontentに上限があるため、最低限の安全策として短くする
    if len(content) <= limit:
        return content
    return content[: limit - 3] + "..."


@dataclass(frozen=True)
class DiscordWebhookMessage:
    content: str = ""
    embeds: list[dict[str, Any]] | None = None

    def to_payload(self) -> dict[str, str]:
        payload: dict[str, Any] = {}
        if self.content:
            payload["content"] = _truncate_discord_content(self.content)
        if self.embeds:
            payload["embeds"] = self.embeds
        return payload


def iso8601_utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def send_discord_webhook(*, webhook_url: str, message: DiscordWebhookMessage, timeout_s: float = 10.0) -> None:
    """
    Discord webhook に通知する（Webhook URL はシークレット扱い）。

    429 等のレート制限の厳密対応は後続で拡張可能だが、MVPでは失敗を例外として扱う。
    """
    client = httpx.Client(timeout=timeout_s)
    close_client = True
    try:
        resp = client.post(webhook_url, json=message.to_payload())
        if 200 <= resp.status_code < 300:
            return

        # 失敗時はレスポンスを短く付けて例外化（Webhook URLは含めない）
        body_preview = resp.text
        if len(body_preview) > 500:
            body_preview = body_preview[:500] + "..."
        raise DiscordNotifyError(
            f"Discord webhook failed: status={resp.status_code}, body={json.dumps(body_preview)}"
        )
    finally:
        if close_client:
            client.close()


def send_discord_webhook_with_client(
    *,
    client: httpx.Client,
    webhook_url: str,
    message: DiscordWebhookMessage,
) -> None:
    """
    テストや注入用: 外部で作った httpx.Client を使って webhook を叩く。
    """
    resp = client.post(webhook_url, json=message.to_payload())
    if 200 <= resp.status_code < 300:
        return
    body_preview = resp.text
    if len(body_preview) > 500:
        body_preview = body_preview[:500] + "..."
    raise DiscordNotifyError(f"Discord webhook failed: status={resp.status_code}, body={json.dumps(body_preview)}")


