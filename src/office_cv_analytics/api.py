"""FastAPI application: health, metrics, room analytics, and live dashboard."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import cv2
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response

from office_cv_analytics.config import Settings, load_settings
from office_cv_analytics.logging import configure_logging
from office_cv_analytics.metrics import render_prometheus
from office_cv_analytics.models import RoomSnapshot
from office_cv_analytics.pipeline import AnalyticsPipeline
from office_cv_analytics.state import AnalyticsState

DASHBOARD_PATH = Path(__file__).with_name("dashboard.html")


def snapshot_to_dict(snapshot: RoomSnapshot) -> dict:
    return {
        "room_id": snapshot.room_id,
        "room_name": snapshot.room_name,
        "occupancy": snapshot.occupancy,
        "peak_occupancy": snapshot.peak_occupancy,
        "threshold": snapshot.threshold,
        "overcrowded": snapshot.overcrowded,
        "average_dwell_seconds": snapshot.average_dwell_seconds,
        "active_dwell_seconds": snapshot.active_dwell_seconds,
        "frames_processed": snapshot.frames_processed,
        "last_frame_at": snapshot.last_frame_at.isoformat() if snapshot.last_frame_at else None,
        "camera_source": snapshot.camera_source,
        "reconnects": snapshot.reconnects,
        "zones": [
            {
                "zone_id": zone.zone_id,
                "zone_name": zone.zone_name,
                "count": zone.count,
                "track_ids": zone.track_ids,
            }
            for zone in snapshot.zones
        ],
        "recent_alerts": snapshot.recent_alerts,
    }


def create_app(
    settings: Settings | None = None,
    *,
    state: AnalyticsState | None = None,
    pipeline: AnalyticsPipeline | None = None,
    autostart: bool | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    configure_logging(settings.log_level, settings.log_format)
    state = state or AnalyticsState()
    pipeline = pipeline or AnalyticsPipeline(settings, state)
    should_start = settings.pipeline_autostart if autostart is None else autostart

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if should_start:
            pipeline.start()
        try:
            yield
        finally:
            if should_start:
                pipeline.stop()

    app = FastAPI(
        title="Office CV Analytics",
        description="Room occupancy and activity analytics API",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.analytics = state
    app.state.pipeline = pipeline

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> JSONResponse:
        if state.ready():
            return JSONResponse({"status": "ready"})
        return JSONResponse({"status": "not_ready"}, status_code=503)

    @app.get("/metrics")
    def metrics() -> PlainTextResponse:
        return PlainTextResponse(render_prometheus(state), media_type="text/plain; version=0.0.4")

    @app.get("/api/rooms")
    def list_rooms() -> dict:
        return {"rooms": [snapshot_to_dict(room) for room in state.list_rooms()]}

    @app.get("/api/rooms/{room_id}")
    def get_room(room_id: str) -> dict:
        snapshot = state.get_room(room_id)
        if snapshot is None:
            raise HTTPException(status_code=404, detail="room not found")
        return snapshot_to_dict(snapshot)

    @app.get("/api/rooms/{room_id}/frame.jpg")
    def room_frame(room_id: str) -> Response:
        frame = state.get_frame(room_id)
        if frame is None:
            raise HTTPException(status_code=404, detail="frame not available")
        ok, encoded = cv2.imencode(".jpg", frame)
        if not ok:
            raise HTTPException(status_code=500, detail="failed to encode frame")
        return Response(content=encoded.tobytes(), media_type="image/jpeg")

    @app.get("/", response_class=HTMLResponse)
    def dashboard() -> HTMLResponse:
        html = DASHBOARD_PATH.read_text(encoding="utf-8")
        return HTMLResponse(html)

    return app
