"""Thread-safe analytics state shared by the pipeline and FastAPI."""

from __future__ import annotations

import threading
from collections import deque
from datetime import datetime

import numpy as np

from office_cv_analytics.models import AlertEvent, RoomSnapshot, utc_now


class AnalyticsState:
    def __init__(self, alert_history: int = 50) -> None:
        self._lock = threading.Lock()
        self._rooms: dict[str, RoomSnapshot] = {}
        self._frames: dict[str, np.ndarray] = {}
        self._alerts: dict[str, deque[dict]] = {}
        self._alert_history = alert_history
        self.started_at: datetime = utc_now()
        self.pipeline_running = False
        self.last_error: str | None = None
        self.frames_processed_total = 0
        self.alerts_emitted_total = 0

    def set_running(self, running: bool) -> None:
        with self._lock:
            self.pipeline_running = running

    def set_error(self, message: str | None) -> None:
        with self._lock:
            self.last_error = message

    def update_room(self, snapshot: RoomSnapshot, frame: np.ndarray | None = None) -> None:
        with self._lock:
            self._rooms[snapshot.room_id] = snapshot
            self.frames_processed_total += 1
            if frame is not None:
                self._frames[snapshot.room_id] = frame.copy()

    def record_alert(self, event: AlertEvent) -> None:
        payload = {
            "room_id": event.room_id,
            "room_name": event.room_name,
            "event_type": event.event_type,
            "occupancy": event.occupancy,
            "threshold": event.threshold,
            "message": event.message,
            "timestamp": event.timestamp.isoformat(),
        }
        with self._lock:
            bucket = self._alerts.setdefault(event.room_id, deque(maxlen=self._alert_history))
            bucket.appendleft(payload)
            self.alerts_emitted_total += 1
            snapshot = self._rooms.get(event.room_id)
            if snapshot is not None:
                snapshot.recent_alerts = list(bucket)

    def room_ids(self) -> list[str]:
        with self._lock:
            return list(self._rooms)

    def get_room(self, room_id: str) -> RoomSnapshot | None:
        with self._lock:
            snapshot = self._rooms.get(room_id)
            if snapshot is None:
                return None
            alerts = list(self._alerts.get(room_id, []))
            snapshot.recent_alerts = alerts
            return snapshot

    def list_rooms(self) -> list[RoomSnapshot]:
        with self._lock:
            rooms = []
            for room_id, snapshot in self._rooms.items():
                snapshot.recent_alerts = list(self._alerts.get(room_id, []))
                rooms.append(snapshot)
            return rooms

    def get_frame(self, room_id: str) -> np.ndarray | None:
        with self._lock:
            frame = self._frames.get(room_id)
            return None if frame is None else frame.copy()

    def ready(self) -> bool:
        with self._lock:
            return self.pipeline_running and bool(self._rooms) and self.frames_processed_total > 0

    def metrics_snapshot(self) -> dict:
        with self._lock:
            rooms = {
                room_id: {
                    "occupancy": snap.occupancy,
                    "peak_occupancy": snap.peak_occupancy,
                    "frames_processed": snap.frames_processed,
                    "reconnects": snap.reconnects,
                    "overcrowded": snap.overcrowded,
                }
                for room_id, snap in self._rooms.items()
            }
            return {
                "pipeline_running": self.pipeline_running,
                "frames_processed_total": self.frames_processed_total,
                "alerts_emitted_total": self.alerts_emitted_total,
                "rooms": rooms,
            }
