"""Shared domain models for detections, zones, occupancy, and alerts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Literal


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class BBox:
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def width(self) -> float:
        return max(0.0, self.x2 - self.x1)

    @property
    def height(self) -> float:
        return max(0.0, self.y2 - self.y1)

    @property
    def feet(self) -> tuple[float, float]:
        """Bottom-center of the box, a stable proxy for where a person is standing."""
        return ((self.x1 + self.x2) / 2.0, self.y2)

    @property
    def centroid(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2.0, (self.y1 + self.y2) / 2.0)

    def as_int(self) -> tuple[int, int, int, int]:
        return (int(self.x1), int(self.y1), int(self.x2), int(self.y2))


@dataclass(frozen=True)
class Detection:
    bbox: BBox
    confidence: float
    class_id: int = 0
    label: str = "person"
    track_id: int | None = None


AlertType = Literal["activity_started", "overcrowding", "occupancy_cleared"]


@dataclass(frozen=True)
class AlertEvent:
    room_id: str
    room_name: str
    event_type: AlertType
    occupancy: int
    threshold: int
    message: str
    timestamp: datetime = field(default_factory=utc_now)

    @property
    def dedupe_key(self) -> tuple[str, str]:
        return (self.room_id, self.event_type)


@dataclass
class ZoneOccupancy:
    zone_id: str
    zone_name: str
    count: int
    track_ids: list[int] = field(default_factory=list)


@dataclass
class RoomSnapshot:
    room_id: str
    room_name: str
    occupancy: int
    peak_occupancy: int
    threshold: int
    overcrowded: bool
    average_dwell_seconds: float
    active_dwell_seconds: float
    zones: list[ZoneOccupancy]
    frames_processed: int
    last_frame_at: datetime | None
    camera_source: str
    reconnects: int
    recent_alerts: list[dict] = field(default_factory=list)
