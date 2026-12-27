"""Deterministic demo scene shared by the synthetic camera and mock detector."""

from __future__ import annotations

import math

import numpy as np

from office_cv_analytics.models import BBox, Detection

FRAME_WIDTH = 640
FRAME_HEIGHT = 480

# Occupancy oscillates so the dashboard and overcrowding rules are visible without a camera.
_ROOM_PROFILES: dict[str, dict[str, float]] = {
    "lobby": {"min_count": 1, "max_count": 6, "period": 48},
    "meeting": {"min_count": 0, "max_count": 4, "period": 36},
}


def demo_occupancy(room_id: str, frame_index: int) -> int:
    profile = _ROOM_PROFILES.get(room_id, {"min_count": 1, "max_count": 3, "period": 40})
    min_count = int(profile["min_count"])
    max_count = int(profile["max_count"])
    period = max(1, int(profile["period"]))
    span = max_count - min_count
    if span <= 0:
        return min_count
    phase = (frame_index % period) / period
    wave = 0.5 - 0.5 * math.cos(2 * math.pi * phase)
    return min_count + int(round(wave * span))


def demo_boxes(room_id: str, frame_index: int, width: int, height: int) -> list[BBox]:
    count = demo_occupancy(room_id, frame_index)
    boxes: list[BBox] = []
    for i in range(count):
        col = i % 3
        row = i // 3
        drift = 8 * math.sin((frame_index + i * 7) / 9.0)
        x1 = 70 + col * 180 + drift
        y1 = 90 + row * 160
        x2 = x1 + 70
        y2 = y1 + 150
        x1 = float(np.clip(x1, 4, width - 80))
        y1 = float(np.clip(y1, 4, height - 160))
        x2 = float(np.clip(x2, x1 + 20, width - 4))
        y2 = float(np.clip(y2, y1 + 40, height - 4))
        boxes.append(BBox(x1=x1, y1=y1, x2=x2, y2=y2))
    return boxes


def demo_detections(room_id: str, frame_index: int, width: int, height: int) -> list[Detection]:
    detections: list[Detection] = []
    for index, box in enumerate(demo_boxes(room_id, frame_index, width, height), start=1):
        detections.append(
            Detection(
                bbox=box,
                confidence=0.91,
                class_id=0,
                label="person",
                track_id=index,
            )
        )
    return detections


def render_demo_frame(room_id: str, frame_index: int, width: int, height: int) -> np.ndarray:
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    frame[:, :] = (36, 40, 48)
    # Floor band
    frame[int(height * 0.72) :, :] = (48, 54, 62)
    # Door / window accents so the synthetic stream looks like a room, not noise
    frame[20:140, 20:90] = (70, 90, 110)
    frame[20:80, width - 160 : width - 20] = (90, 110, 80)

    palette = [
        (80, 180, 255),
        (90, 210, 140),
        (240, 180, 70),
        (200, 120, 240),
        (80, 90, 240),
        (240, 120, 120),
    ]
    for i, box in enumerate(demo_boxes(room_id, frame_index, width, height)):
        x1, y1, x2, y2 = box.as_int()
        color = palette[i % len(palette)]
        frame[y1:y2, x1:x2] = color
        head_y2 = min(y2, y1 + 28)
        frame[y1:head_y2, x1:x2] = tuple(min(255, c + 30) for c in color)
    return frame
