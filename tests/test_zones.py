from office_cv_analytics.config import CameraConfig, RoomConfig, ZoneConfig
from office_cv_analytics.models import BBox, Detection
from office_cv_analytics.zones import count_zone_occupancy


def _person(track_id: int, x: float, y: float) -> Detection:
    return Detection(bbox=BBox(x - 10, y - 40, x + 10, y), confidence=0.9, track_id=track_id)


def test_rectangle_zone_counts_feet_inside():
    room = RoomConfig(
        id="lobby",
        name="Lobby",
        camera=CameraConfig(source="demo"),
        zones=[
            ZoneConfig(
                id="left",
                name="Left",
                kind="rectangle",
                x1=0,
                y1=0,
                x2=50,
                y2=100,
                normalized=False,
            )
        ],
    )
    detections = [_person(1, 20, 80), _person(2, 80, 80)]
    occupancy, zones = count_zone_occupancy(room, detections, width=100, height=100)
    assert occupancy == 1
    assert zones[0].count == 1
    assert zones[0].track_ids == [1]


def test_polygon_zone_and_normalized_coordinates():
    room = RoomConfig(
        id="meeting",
        name="Meeting",
        zones=[
            ZoneConfig(
                id="table",
                name="Table",
                kind="polygon",
                normalized=True,
                points=[(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)],
            )
        ],
    )
    inside = _person(7, 50, 80)
    outside = _person(8, 2, 80)
    occupancy, zones = count_zone_occupancy(room, [inside, outside], width=100, height=100)
    assert occupancy == 1
    assert zones[0].track_ids == [7]


def test_person_in_two_zones_counted_once_for_room():
    room = RoomConfig(
        id="lobby",
        name="Lobby",
        zones=[
            ZoneConfig(
                id="a", name="A", kind="rectangle", x1=0, y1=0, x2=60, y2=100, normalized=False
            ),
            ZoneConfig(
                id="b", name="B", kind="rectangle", x1=40, y1=0, x2=100, y2=100, normalized=False
            ),
        ],
    )
    detections = [_person(1, 50, 80)]
    occupancy, zones = count_zone_occupancy(room, detections, width=100, height=100)
    assert occupancy == 1
    assert zones[0].count == 1
    assert zones[1].count == 1
