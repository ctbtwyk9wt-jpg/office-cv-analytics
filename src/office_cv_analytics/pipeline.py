"""Multi-room analytics pipeline: capture, detect, track, evaluate, alert."""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Callable

import numpy as np

from office_cv_analytics.alerts import TelegramNotifier
from office_cv_analytics.capture import FpsThrottle, VideoBackend, build_capture
from office_cv_analytics.config import RoomConfig, Settings
from office_cv_analytics.detector import Detector, IoUTracker, build_detector
from office_cv_analytics.logging import get_logger
from office_cv_analytics.models import RoomSnapshot, utc_now
from office_cv_analytics.overlay import annotate_frame
from office_cv_analytics.rules import RuleEngine
from office_cv_analytics.state import AnalyticsState
from office_cv_analytics.tracker import RoomTracker

logger = get_logger(__name__)


class AnalyticsPipeline:
    def __init__(
        self,
        settings: Settings,
        state: AnalyticsState,
        detector: Detector | None = None,
        notifier: TelegramNotifier | None = None,
        backend_factory: Callable[[str], VideoBackend] | None = None,
        rooms: list[RoomConfig] | None = None,
    ) -> None:
        self.settings = settings
        self.state = state
        self.rooms = rooms or settings.resolved_rooms()
        self.detector = detector or build_detector(
            settings.detector_backend,
            settings.yolo_model_path,
            settings.yolo_confidence,
            settings.yolo_iou,
        )
        self.notifier = notifier or TelegramNotifier(
            bot_token=settings.telegram_bot_token,
            chat_id=settings.telegram_chat_id,
            cooldown_seconds=settings.alert_cooldown_seconds,
            dry_run=settings.telegram_dry_run_effective,
            max_retries=settings.telegram_max_retries,
        )
        self.backend_factory = backend_factory
        self.rules = RuleEngine(hold_frames=settings.overcrowd_hold_frames)
        self.trackers = {
            room.id: RoomTracker(room, miss_timeout_seconds=settings.track_miss_timeout_seconds)
            for room in self.rooms
        }
        self.id_trackers = {room.id: IoUTracker() for room in self.rooms}
        self.frame_index = {room.id: 0 for room in self.rooms}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._captures = {}

    def process_frame(
        self,
        room: RoomConfig,
        frame: np.ndarray,
        *,
        timestamp: float | None = None,
        reconnects: int = 0,
    ) -> tuple[RoomSnapshot, list]:
        now = time.monotonic() if timestamp is None else timestamp
        index = self.frame_index[room.id]
        detections = self.detector.detect(frame, index, room.id)
        tracked = self.id_trackers[room.id].update(detections)
        tracker = self.trackers[room.id]
        height, width = frame.shape[:2]
        tracker.update(tracked, width, height, now)
        threshold = self.settings.threshold_for(room)
        events = self.rules.evaluate(
            room_id=room.id,
            room_name=room.name,
            occupancy=tracker.occupancy,
            threshold=threshold,
        )
        annotated = annotate_frame(frame, room, tracked, tracker.occupancy)
        snapshot = RoomSnapshot(
            room_id=room.id,
            room_name=room.name,
            occupancy=tracker.occupancy,
            peak_occupancy=tracker.peak_occupancy,
            threshold=threshold,
            overcrowded=self.rules.is_overcrowded(room.id),
            average_dwell_seconds=round(tracker.average_dwell_seconds, 2),
            active_dwell_seconds=round(tracker.active_dwell_seconds(now), 2),
            zones=tracker.zones,
            frames_processed=tracker.frames_processed,
            last_frame_at=utc_now(),
            camera_source=room.camera.source,
            reconnects=reconnects,
        )
        self.state.update_room(snapshot, annotated)
        self.frame_index[room.id] = index + 1
        get_logger(__name__, room_id=room.id, camera=room.camera.source).debug(
            "frame processed",
            extra={"event": "frame_processed", "occupancy": tracker.occupancy},
        )
        return snapshot, events

    async def handle_events(self, events: list) -> None:
        for event in events:
            self.state.record_alert(event)
            await self.notifier.send(event)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self.state.set_running(True)
        self._thread = threading.Thread(
            target=self._run_thread, name="analytics-pipeline", daemon=True
        )
        self._thread.start()
        logger.info("pipeline started", extra={"event": "pipeline_started"})

    def stop(self) -> None:
        self._stop.set()
        for capture in self._captures.values():
            close = getattr(capture, "close", None)
            if callable(close):
                close()
        if self._thread is not None:
            self._thread.join(timeout=5)
        self.state.set_running(False)
        logger.info("pipeline stopped", extra={"event": "pipeline_stopped"})

    def _run_thread(self) -> None:
        loop = asyncio.new_event_loop()
        self._loop = loop
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self._run_async())
        except Exception as exc:  # pragma: no cover - defensive
            self.state.set_error(str(exc))
            logger.exception("pipeline crashed", extra={"event": "pipeline_crash"})
        finally:
            loop.run_until_complete(self.notifier.aclose())
            loop.close()

    async def _run_async(self) -> None:
        throttle = FpsThrottle(self.settings.fps_throttle)
        for room in self.rooms:
            self._captures[room.id] = build_capture(
                room.camera.source,
                room_id=room.id,
                initial_backoff=self.settings.reconnect_initial_backoff_seconds,
                max_backoff=self.settings.reconnect_max_backoff_seconds,
                stop_event=self._stop,
                backend_factory=self.backend_factory,
            )

        while not self._stop.is_set():
            for room in self.rooms:
                if self._stop.is_set():
                    break
                capture = self._captures[room.id]
                frame = await asyncio.to_thread(capture.read)
                if frame is None:
                    continue
                reconnects = getattr(capture, "reconnects", 0)
                _snapshot, events = self.process_frame(room, frame, reconnects=reconnects)
                if events:
                    await self.handle_events(events)
            throttle.wait()
