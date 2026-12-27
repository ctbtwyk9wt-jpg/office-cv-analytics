import numpy as np

from office_cv_analytics.demo_scene import demo_occupancy
from office_cv_analytics.detector import IoUTracker, MockDetector
from office_cv_analytics.models import BBox, Detection


def test_mock_detector_is_deterministic():
    detector = MockDetector()
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    first = detector.detect(frame, 10, "lobby")
    second = detector.detect(frame, 10, "lobby")
    assert [d.track_id for d in first] == [d.track_id for d in second]
    assert len(first) == demo_occupancy("lobby", 10)


def test_iou_tracker_assigns_stable_ids():
    tracker = IoUTracker(iou_threshold=0.3)
    det_a = Detection(bbox=BBox(10, 10, 40, 80), confidence=0.9)
    det_b = Detection(bbox=BBox(12, 12, 42, 82), confidence=0.9)
    first = tracker.update([det_a])
    second = tracker.update([det_b])
    assert first[0].track_id == second[0].track_id
