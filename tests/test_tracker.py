from office_cv_analytics.config import RoomConfig, ZoneConfig
from office_cv_analytics.models import BBox, Detection
from office_cv_analytics.tracker import RoomTracker


def test_peak_occupancy_and_dwell_time():
    room = RoomConfig(
        id="lobby",
        name="Lobby",
        zones=[
            ZoneConfig(
                id="floor",
                name="Floor",
                kind="rectangle",
                x1=0,
                y1=0,
                x2=200,
                y2=200,
                normalized=False,
            )
        ],
    )
    tracker = RoomTracker(room, miss_timeout_seconds=1.0)
    person = Detection(bbox=BBox(20, 20, 60, 120), confidence=0.9, track_id=1)

    tracker.update([person], 200, 200, timestamp=0.0)
    tracker.update([person], 200, 200, timestamp=1.5)
    assert tracker.occupancy == 1
    assert tracker.peak_occupancy == 1
    assert tracker.active_dwell_seconds(1.5) == 1.5

    tracker.update([], 200, 200, timestamp=3.0)
    assert tracker.occupancy == 0
    assert tracker.peak_occupancy == 1
    assert tracker.average_dwell_seconds == 1.5
