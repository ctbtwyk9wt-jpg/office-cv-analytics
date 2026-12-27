from office_cv_analytics.geometry import iou, point_in_polygon, point_in_rectangle
from office_cv_analytics.models import BBox


def test_point_in_rectangle_includes_edges():
    assert point_in_rectangle(0, 0, 0, 0, 10, 10)
    assert point_in_rectangle(10, 10, 0, 0, 10, 10)
    assert not point_in_rectangle(11, 5, 0, 0, 10, 10)


def test_point_in_polygon_square():
    square = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
    assert point_in_polygon(5, 5, square)
    assert not point_in_polygon(15, 5, square)


def test_iou_identical_and_disjoint():
    a = BBox(0, 0, 10, 10)
    b = BBox(0, 0, 10, 10)
    c = BBox(20, 20, 30, 30)
    assert iou(a, b) == 1.0
    assert iou(a, c) == 0.0
