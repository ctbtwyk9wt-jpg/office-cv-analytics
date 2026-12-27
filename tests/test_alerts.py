import httpx
import pytest

from office_cv_analytics.alerts import TelegramNotifier
from office_cv_analytics.models import AlertEvent


def _event(room_id: str = "lobby", event_type: str = "overcrowding") -> AlertEvent:
    return AlertEvent(
        room_id=room_id,
        room_name="Lobby",
        event_type=event_type,  # type: ignore[arg-type]
        occupancy=5,
        threshold=4,
        message="Lobby overcrowded",
    )


@pytest.mark.asyncio
async def test_dry_run_logs_without_http():
    notifier = TelegramNotifier(bot_token=None, chat_id=None, dry_run=True, cooldown_seconds=60)
    assert await notifier.send(_event()) is True
    assert notifier.dry_run_count == 1
    assert notifier.sent_count == 1


@pytest.mark.asyncio
async def test_cooldown_suppresses_duplicate_room_event():
    clock = {"now": 100.0}

    notifier = TelegramNotifier(
        bot_token=None,
        chat_id=None,
        dry_run=True,
        cooldown_seconds=30,
        clock=lambda: clock["now"],
    )
    assert await notifier.send(_event()) is True
    clock["now"] = 110.0
    assert await notifier.send(_event()) is False
    assert notifier.suppressed_count == 1
    clock["now"] = 141.0
    assert await notifier.send(_event()) is True
    assert notifier.sent_count == 2


@pytest.mark.asyncio
async def test_telegram_retries_then_succeeds():
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        if attempts["n"] < 3:
            return httpx.Response(503, json={"ok": False})
        return httpx.Response(200, json={"ok": True})

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    sleeps: list[float] = []

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    notifier = TelegramNotifier(
        bot_token="token",
        chat_id="123",
        dry_run=False,
        cooldown_seconds=0,
        max_retries=3,
        retry_backoff_seconds=0.1,
        client=client,
        sleeper=fake_sleep,
    )
    assert await notifier.send(_event()) is True
    assert attempts["n"] == 3
    assert sleeps == [0.1, 0.2]
    await client.aclose()


@pytest.mark.asyncio
async def test_telegram_client_error_does_not_retry():
    attempts = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["n"] += 1
        return httpx.Response(400, json={"ok": False})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    notifier = TelegramNotifier(
        bot_token="token",
        chat_id="123",
        dry_run=False,
        max_retries=3,
        client=client,
        retry_backoff_seconds=0,
    )
    assert await notifier.send(_event()) is False
    assert attempts["n"] == 1
    assert notifier.failed_count == 1
    await client.aclose()
