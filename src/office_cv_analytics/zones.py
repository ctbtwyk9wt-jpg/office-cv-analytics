"""ROI zone occupancy counting for a single camera frame."""

from __future__ import annotations

from office_cv_analytics.config import RoomConfig, ZoneConfig
from office_cv_analytics.geometry import bbox_in_zone
from office_cv_analytics.models import Detection, ZoneOccupancy


def detection_in_zone(detection: Detection, zone: ZoneConfig, width: int, height: int) -> bool:
    return bbox_in_zone(
        detection.bbox,
        kind=zone.kind,
        width=width,
        height=height,
        normalized=zone.normalized,
        rectangle=zone.rectangle(),
        points=zone.points,
    )


def count_zone_occupancy(
    room: RoomConfig,
    detections: list[Detection],
    width: int,
    height: int,
) -> tuple[int, list[ZoneOccupancy]]:
    """Count unique tracked people whose feet fall inside any configured zone."""
    zone_stats: list[ZoneOccupancy] = []

    if not room.zones:
        ids = [det.track_id for det in detections if det.track_id is not None]
        return len(detections), [
            ZoneOccupancy(
                zone_id="frame", zone_name="Full Frame", count=len(detections), track_ids=ids
            )
        ]

    for zone in room.zones:
        track_ids: list[int] = []
        count = 0
        for det in detections:
            if detection_in_zone(det, zone, width, height):
                count += 1
                if det.track_id is not None:
                    track_ids.append(det.track_id)
        zone_stats.append(
            ZoneOccupancy(zone_id=zone.id, zone_name=zone.name, count=count, track_ids=track_ids)
        )

    # Unique people in the room: anyone standing in at least one zone.
    unique = 0
    seen: set[int] = set()
    for det in detections:
        in_any = any(detection_in_zone(det, zone, width, height) for zone in room.zones)
        if not in_any:
            continue
        key = det.track_id if det.track_id is not None else id(det)
        if key not in seen:
            seen.add(key)
            unique += 1
    return unique, zone_stats
