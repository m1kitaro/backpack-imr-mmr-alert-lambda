import httpx
from httpx import Response, Request

from backpack_lending.discord import DiscordWebhookMessage, send_discord_webhook_with_client


def test_send_discord_webhook_posts_content():
    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        if request.method == "POST" and str(request.url) == "https://discord.example/webhook":
            return Response(204)
        return Response(500)

    client = httpx.Client(transport=httpx.MockTransport(handler))

    send_discord_webhook_with_client(
        client=client,
        webhook_url="https://discord.example/webhook",
        message=DiscordWebhookMessage(content="hello", embeds=[{"title": "t"}]),
    )

    assert len(seen) == 1
    req = seen[0]
    assert b'"content":"hello"' in req.content
    assert b'"embeds"' in req.content

    client.close()


