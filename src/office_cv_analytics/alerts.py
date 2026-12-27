"""Async Telegram notifier with cooldown, deduplication, retries, and dry-run."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from typing import Any

import httpx

from office_cv_analytics.logging import get_logger
from office_cv_analytics.models import AlertEvent

logger = get_logger(__name__)


class TelegramNotifier:
    def __init__(
        self,
        *,
        bot_token: str | None,
        chat_id: str | None,
        cooldown_seconds: float = 60.0,
        dry_run: bool = True,
        max_retries: int = 3,
        retry_backoff_seconds: float = 0.5,
        client: httpx.AsyncClient | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], Any] | None = None,
    ) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.cooldown_seconds = cooldown_seconds
        self.dry_run = dry_run or not (bot_token and chat_id)
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds
        self._client = client
        self._owns_client = client is None
        self._clock = clock
        self._sleeper = sleeper or asyncio.sleep
        self._last_sent: dict[tuple[str, str], float] = {}
        self.sent_count = 0
        self.suppressed_count = 0
        self.failed_count = 0
        self.dry_run_count = 0

    async def aclose(self) -> None:
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None

    def _client_or_create(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=10.0)
        return self._client

    def should_suppress(self, event: AlertEvent) -> bool:
        last = self._last_sent.get(event.dedupe_key)
        if last is None:
            return False
        return (self._clock() - last) < self.cooldown_seconds

    def _mark_sent(self, event: AlertEvent) -> None:
        self._last_sent[event.dedupe_key] = self._clock()

    async def send(self, event: AlertEvent) -> bool:
        log = get_logger(
            __name__,
            room_id=event.room_id,
            room_name=event.room_name,
            alert_type=event.event_type,
            occupancy=event.occupancy,
        )
        if self.should_suppress(event):
            self.suppressed_count += 1
            log.info("alert suppressed by cooldown", extra={"event": "alert_suppressed"})
            return False

        if self.dry_run:
            self.dry_run_count += 1
            self.sent_count += 1
            self._mark_sent(event)
            log.info(
                f"dry-run telegram alert: {event.message}",
                extra={"event": "alert_dry_run", "dry_run": True},
            )
            return True

        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": event.message,
            "disable_web_page_preview": True,
        }
        client = self._client_or_create()
        last_error: str | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response = await client.post(url, json=payload)
                if response.status_code == 200:
                    self.sent_count += 1
                    self._mark_sent(event)
                    log.info("telegram alert sent", extra={"event": "alert_sent"})
                    return True
                last_error = f"status {response.status_code}"
                if response.status_code < 500 and response.status_code != 429:
                    break
            except httpx.HTTPError as exc:
                last_error = str(exc)
            if attempt < self.max_retries:
                await self._sleeper(self.retry_backoff_seconds * (2 ** (attempt - 1)))

        self.failed_count += 1
        log.error(
            f"telegram alert failed: {last_error}",
            extra={"event": "alert_failed"},
        )
        return False
