"""Zone geometry helpers for rectangle and polygon occupancy tests."""

from __future__ import annotations

from office_cv_analytics.models import BBox


def point_in_rectangle(x: float, y: float, x1: float, y1: float, x2: float, y2: float) -> bool:
    left, right = (x1, x2) if x1 <= x2 else (x2, x1)
    top, bottom = (y1, y2) if y1 <= y2 else (y2, y1)
    return left <= x <= right and top <= y <= bottom


def point_in_polygon(x: float, y: float, points: list[tuple[float, float]]) -> bool:
    """Ray-casting point-in-polygon test. Points may be in either winding order."""
    if len(points) < 3:
        return False

    inside = False
    j = len(points) - 1
    for i, (xi, yi) in enumerate(points):
        xj, yj = points[j]
        intersects = ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def scale_point(
    x: float, y: float, width: int, height: int, normalized: bool
) -> tuple[float, float]:
    if not normalized:
        return (x, y)
    return (x * width, y * height)


def bbox_in_zone(
    bbox: BBox,
    *,
    kind: str,
    width: int,
    height: int,
    normalized: bool,
    rectangle: tuple[float, float, float, float] | None = None,
    points: list[tuple[float, float]] | None = None,
) -> bool:
    """Return True when the person's feet (bottom-center) lie inside the zone."""
    feet_x, feet_y = bbox.feet
    if kind == "rectangle":
        if rectangle is None:
            return False
        x1, y1, x2, y2 = rectangle
        sx1, sy1 = scale_point(x1, y1, width, height, normalized)
        sx2, sy2 = scale_point(x2, y2, width, height, normalized)
        return point_in_rectangle(feet_x, feet_y, sx1, sy1, sx2, sy2)

    if kind == "polygon":
        if not points:
            return False
        scaled = [scale_point(px, py, width, height, normalized) for px, py in points]
        return point_in_polygon(feet_x, feet_y, scaled)

    return False


def iou(a: BBox, b: BBox) -> float:
    inter_x1 = max(a.x1, b.x1)
    inter_y1 = max(a.y1, b.y1)
    inter_x2 = min(a.x2, b.x2)
    inter_y2 = min(a.y2, b.y2)
    inter_w = max(0.0, inter_x2 - inter_x1)
    inter_h = max(0.0, inter_y2 - inter_y1)
    inter = inter_w * inter_h
    if inter <= 0:
        return 0.0
    union = a.width * a.height + b.width * b.height - inter
    if union <= 0:
        return 0.0
    return inter / union
