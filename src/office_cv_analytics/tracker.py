"""Per-room occupancy, peak, and dwell-time tracking."""

from __future__ import annotations

from dataclasses import dataclass, field

from office_cv_analytics.config import RoomConfig
from office_cv_analytics.models import Detection, ZoneOccupancy
from office_cv_analytics.zones import count_zone_occupancy, detection_in_zone


@dataclass
class TrackDwell:
    track_id: int
    entered_at: float
    last_seen_at: float


@dataclass
class RoomTracker:
    room: RoomConfig
    miss_timeout_seconds: float = 2.0
    peak_occupancy: int = 0
    frames_processed: int = 0
    occupancy: int = 0
    zones: list[ZoneOccupancy] = field(default_factory=list)
    active: dict[int, TrackDwell] = field(default_factory=dict)
    closed_dwells: list[float] = field(default_factory=list)

    def update(
        self,
        detections: list[Detection],
        width: int,
        height: int,
        timestamp: float,
    ) -> None:
        occupancy, zones = count_zone_occupancy(self.room, detections, width, height)
        self.occupancy = occupancy
        self.zones = zones
        self.peak_occupancy = max(self.peak_occupancy, occupancy)
        self.frames_processed += 1

        visible: set[int] = set()
        for det in detections:
            if det.track_id is None:
                continue
            in_room = (not self.room.zones) or any(
                detection_in_zone(det, zone, width, height) for zone in self.room.zones
            )
            if not in_room:
                continue
            visible.add(det.track_id)
            session = self.active.get(det.track_id)
            if session is None:
                self.active[det.track_id] = TrackDwell(
                    track_id=det.track_id,
                    entered_at=timestamp,
                    last_seen_at=timestamp,
                )
            else:
                session.last_seen_at = timestamp

        expired = [
            track_id
            for track_id, session in self.active.items()
            if track_id not in visible
            and (timestamp - session.last_seen_at) >= self.miss_timeout_seconds
        ]
        for track_id in expired:
            session = self.active.pop(track_id)
            self.closed_dwells.append(max(0.0, session.last_seen_at - session.entered_at))

    @property
    def average_dwell_seconds(self) -> float:
        samples = list(self.closed_dwells)
        if not samples:
            return 0.0
        return sum(samples) / len(samples)

    def active_dwell_seconds(self, now: float) -> float:
        if not self.active:
            return 0.0
        values = [max(0.0, now - session.entered_at) for session in self.active.values()]
        return sum(values) / len(values)
