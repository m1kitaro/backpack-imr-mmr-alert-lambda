from decimal import Decimal

from lambda_function import run_once


class _FakeClient:
    def __init__(self, *, positions, summary):
        self._positions = positions
        self._summary = summary

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return None

    def get_borrow_lend_positions(self):
        return self._positions

    def get_margin_account_summary(self):
        return self._summary


def test_run_once_sends_discord_when_risky():
    # IMR/MMR の閾値で通知（IMRを90%以上にする）
    client = _FakeClient(
        positions=[],
        summary={
            "netEquity": "100",
            "liabilitiesValue": "100",
            "imf": "1",
            "mmf": "0.01",
        },
    )
    calls = []

    def notify(**kwargs):
        calls.append(kwargs)

    out = run_once(client=client, webhook_url="https://discord.example/webhook", multiplier=Decimal("1.2"), notify=notify)
    assert out["ok"] is True
    assert out["notified"] is True
    assert len(calls) == 1
    assert "@here" in (calls[0]["message"].content or "")
    payload = calls[0]["message"].to_payload()
    assert "embeds" in payload
    assert payload["embeds"][0]["title"] == "Backpack Margin Alert"


def test_run_once_does_not_send_discord_when_safe():
    client = _FakeClient(
        positions=[],
        summary={
            "netEquity": "100",
            "liabilitiesValue": "1",
            "imf": "1",
            "mmf": "0.01",
        },
    )
    calls = []

    def notify(**kwargs):
        calls.append(kwargs)

    out = run_once(client=client, webhook_url="https://discord.example/webhook", multiplier=Decimal("1.2"), notify=notify)
    assert out["ok"] is True
    assert out["notified"] is False
    assert calls == []


