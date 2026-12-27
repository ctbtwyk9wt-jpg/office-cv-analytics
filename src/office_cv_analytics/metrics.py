"""Prometheus-style metrics exposition."""

from __future__ import annotations

from office_cv_analytics.state import AnalyticsState


def render_prometheus(state: AnalyticsState) -> str:
    snap = state.metrics_snapshot()
    lines = [
        "# HELP office_cv_pipeline_up 1 if the analytics pipeline thread is running.",
        "# TYPE office_cv_pipeline_up gauge",
        f"office_cv_pipeline_up {1 if snap['pipeline_running'] else 0}",
        "# HELP office_cv_frames_processed_total Frames processed across all rooms.",
        "# TYPE office_cv_frames_processed_total counter",
        f"office_cv_frames_processed_total {snap['frames_processed_total']}",
        "# HELP office_cv_alerts_emitted_total Alerts recorded by the rule engine.",
        "# TYPE office_cv_alerts_emitted_total counter",
        f"office_cv_alerts_emitted_total {snap['alerts_emitted_total']}",
        "# HELP office_cv_occupancy Current people count per room.",
        "# TYPE office_cv_occupancy gauge",
        "# HELP office_cv_peak_occupancy Peak people count per room.",
        "# TYPE office_cv_peak_occupancy gauge",
        "# HELP office_cv_reconnects_total Camera reconnect attempts per room.",
        "# TYPE office_cv_reconnects_total counter",
    ]
    for room_id, room in snap["rooms"].items():
        labels = f'room="{room_id}"'
        lines.append(f"office_cv_occupancy{{{labels}}} {room['occupancy']}")
        lines.append(f"office_cv_peak_occupancy{{{labels}}} {room['peak_occupancy']}")
        lines.append(f"office_cv_reconnects_total{{{labels}}} {room['reconnects']}")
        lines.append(
            f"office_cv_room_frames_processed_total{{{labels}}} {room['frames_processed']}"
        )
    return "\n".join(lines) + "\n"
