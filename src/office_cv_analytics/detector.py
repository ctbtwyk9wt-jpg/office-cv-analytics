"""Person detector interface with a lazy YOLOv8 backend and a deterministic mock."""

from __future__ import annotations

from typing import Protocol

import numpy as np

from office_cv_analytics.demo_scene import demo_detections
from office_cv_analytics.geometry import iou
from office_cv_analytics.logging import get_logger
from office_cv_analytics.models import BBox, Detection

logger = get_logger(__name__)


class Detector(Protocol):
    def detect(self, frame: np.ndarray, frame_index: int, room_id: str) -> list[Detection]: ...


class MockDetector:
    """Deterministic people generator used by demo mode and the test suite."""

    def detect(self, frame: np.ndarray, frame_index: int, room_id: str) -> list[Detection]:
        height, width = frame.shape[:2]
        return demo_detections(room_id, frame_index, width, height)


class YoloDetector:
    """Ultralytics YOLOv8 person detector. Import is deferred until construction."""

    def __init__(
        self,
        model_path: str,
        confidence: float = 0.4,
        iou_threshold: float = 0.45,
    ) -> None:
        try:
            from ultralytics import YOLO
        except ImportError as exc:  # pragma: no cover - exercised only without extra
            raise RuntimeError(
                "ultralytics is not installed. Install with: pip install -e '.[yolo]'"
            ) from exc

        self.model = YOLO(model_path)
        self.confidence = confidence
        self.iou_threshold = iou_threshold
        logger.info("loaded YOLO model", extra={"event": "yolo_loaded", "camera": model_path})

    def detect(self, frame: np.ndarray, frame_index: int, room_id: str) -> list[Detection]:
        del frame_index, room_id
        results = self.model.predict(
            frame,
            conf=self.confidence,
            iou=self.iou_threshold,
            classes=[0],
            verbose=False,
        )
        detections: list[Detection] = []
        if not results:
            return detections
        boxes = results[0].boxes
        if boxes is None:
            return detections
        xyxy = boxes.xyxy.cpu().numpy()
        confs = boxes.conf.cpu().numpy()
        for box, conf in zip(xyxy, confs, strict=False):
            x1, y1, x2, y2 = (float(v) for v in box)
            detections.append(
                Detection(
                    bbox=BBox(x1=x1, y1=y1, x2=x2, y2=y2),
                    confidence=float(conf),
                    class_id=0,
                    label="person",
                )
            )
        return detections


class IoUTracker:
    """Greedy IoU tracker that assigns stable IDs when the detector has none."""

    def __init__(self, iou_threshold: float = 0.3, max_missed: int = 8) -> None:
        self.iou_threshold = iou_threshold
        self.max_missed = max_missed
        self._next_id = 1
        self._tracks: dict[int, tuple[BBox, int]] = {}

    def update(self, detections: list[Detection]) -> list[Detection]:
        if detections and all(det.track_id is not None for det in detections):
            return detections

        unmatched_tracks = set(self._tracks)
        assigned: list[Detection] = []
        used_detections: set[int] = set()

        pairs: list[tuple[float, int, int]] = []
        track_items = list(self._tracks.items())
        for det_idx, det in enumerate(detections):
            for track_id, (bbox, _missed) in track_items:
                score = iou(det.bbox, bbox)
                if score >= self.iou_threshold:
                    pairs.append((score, track_id, det_idx))
        pairs.sort(reverse=True)

        matched_tracks: set[int] = set()
        for _score, track_id, det_idx in pairs:
            if track_id in matched_tracks or det_idx in used_detections:
                continue
            det = detections[det_idx]
            assigned.append(
                Detection(
                    bbox=det.bbox,
                    confidence=det.confidence,
                    class_id=det.class_id,
                    label=det.label,
                    track_id=track_id,
                )
            )
            self._tracks[track_id] = (det.bbox, 0)
            matched_tracks.add(track_id)
            used_detections.add(det_idx)
            unmatched_tracks.discard(track_id)

        for det_idx, det in enumerate(detections):
            if det_idx in used_detections:
                continue
            track_id = self._next_id
            self._next_id += 1
            assigned.append(
                Detection(
                    bbox=det.bbox,
                    confidence=det.confidence,
                    class_id=det.class_id,
                    label=det.label,
                    track_id=track_id,
                )
            )
            self._tracks[track_id] = (det.bbox, 0)

        for track_id in list(unmatched_tracks):
            bbox, missed = self._tracks[track_id]
            missed += 1
            if missed > self.max_missed:
                del self._tracks[track_id]
            else:
                self._tracks[track_id] = (bbox, missed)

        assigned.sort(key=lambda item: item.track_id or 0)
        return assigned


def build_detector(
    backend: str, model_path: str, confidence: float, iou_threshold: float
) -> Detector:
    if backend == "yolo":
        return YoloDetector(model_path, confidence=confidence, iou_threshold=iou_threshold)
    return MockDetector()
