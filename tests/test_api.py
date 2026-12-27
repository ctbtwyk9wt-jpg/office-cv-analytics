import time

from fastapi.testclient import TestClient

from office_cv_analytics.api import create_app
from office_cv_analytics.config import Settings
from office_cv_analytics.pipeline import AnalyticsPipeline
from office_cv_analytics.state import AnalyticsState


def test_health_ready_metrics_and_dashboard(settings: Settings):
    settings = settings.model_copy(update={"pipeline_autostart": True, "fps_throttle": 20})
    app = create_app(settings, autostart=True)
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        deadline = time.time() + 5
        ready = client.get("/ready")
        while ready.status_code != 200 and time.time() < deadline:
            time.sleep(0.05)
            ready = client.get("/ready")
        assert ready.status_code == 200

        rooms = client.get("/api/rooms")
        assert rooms.status_code == 200
        payload = rooms.json()["rooms"]
        assert {room["room_id"] for room in payload} == {"lobby", "meeting"}
        lobby = next(room for room in payload if room["room_id"] == "lobby")
        assert "occupancy" in lobby
        assert "peak_occupancy" in lobby
        assert "average_dwell_seconds" in lobby

        frame = client.get("/api/rooms/lobby/frame.jpg")
        assert frame.status_code == 200
        assert frame.headers["content-type"] == "image/jpeg"

        metrics = client.get("/metrics")
        assert metrics.status_code == 200
        assert "office_cv_pipeline_up 1" in metrics.text
        assert "office_cv_occupancy" in metrics.text

        dashboard = client.get("/")
        assert dashboard.status_code == 200
        assert "Office CV Analytics" in dashboard.text

        missing = client.get("/api/rooms/unknown")
        assert missing.status_code == 404


def test_ready_is_503_before_pipeline_frames(settings: Settings):
    state = AnalyticsState()
    pipeline = AnalyticsPipeline(settings, state)
    app = create_app(settings, state=state, pipeline=pipeline, autostart=False)
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503
        assert client.get("/api/rooms").json() == {"rooms": []}
