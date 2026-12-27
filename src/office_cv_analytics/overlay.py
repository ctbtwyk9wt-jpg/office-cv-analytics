"""Draw detections and zone outlines onto frames for the live dashboard."""

from __future__ import annotations

import cv2
import numpy as np

from office_cv_analytics.config import RoomConfig
from office_cv_analytics.geometry import scale_point
from office_cv_analytics.models import Detection


def annotate_frame(
    frame: np.ndarray,
    room: RoomConfig,
    detections: list[Detection],
    occupancy: int,
) -> np.ndarray:
    canvas = frame.copy()
    height, width = canvas.shape[:2]

    for zone in room.zones:
        color = (90, 200, 255)
        if zone.kind == "rectangle" and zone.rectangle() is not None:
            x1, y1, x2, y2 = zone.rectangle() or (0, 0, 0, 0)
            p1 = scale_point(x1, y1, width, height, zone.normalized)
            p2 = scale_point(x2, y2, width, height, zone.normalized)
            cv2.rectangle(
                canvas,
                (int(p1[0]), int(p1[1])),
                (int(p2[0]), int(p2[1])),
                color,
                2,
            )
            cv2.putText(
                canvas,
                zone.name,
                (int(p1[0]) + 4, int(p1[1]) + 16),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                color,
                1,
                cv2.LINE_AA,
            )
        elif zone.kind == "polygon" and zone.points:
            pts = np.array(
                [scale_point(px, py, width, height, zone.normalized) for px, py in zone.points],
                dtype=np.int32,
            )
            cv2.polylines(canvas, [pts], isClosed=True, color=color, thickness=2)
            cv2.putText(
                canvas,
                zone.name,
                (int(pts[0][0]) + 4, int(pts[0][1]) + 16),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                color,
                1,
                cv2.LINE_AA,
            )

    for det in detections:
        x1, y1, x2, y2 = det.bbox.as_int()
        cv2.rectangle(canvas, (x1, y1), (x2, y2), (80, 220, 120), 2)
        label = f"ID {det.track_id}" if det.track_id is not None else det.label
        cv2.putText(
            canvas,
            label,
            (x1, max(12, y1 - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (80, 220, 120),
            1,
            cv2.LINE_AA,
        )

    cv2.putText(
        canvas,
        f"{room.name}  occupancy={occupancy}",
        (12, 24),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (240, 240, 240),
        2,
        cv2.LINE_AA,
    )
    return canvas
