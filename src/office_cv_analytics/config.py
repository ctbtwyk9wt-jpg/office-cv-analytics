"""Typed application configuration loaded from environment, .env, and YAML."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class CameraConfig(BaseModel):
    source: str = "demo"


class ZoneConfig(BaseModel):
    id: str
    name: str
    kind: Literal["rectangle", "polygon"] = "rectangle"
    normalized: bool = True
    x1: float | None = None
    y1: float | None = None
    x2: float | None = None
    y2: float | None = None
    points: list[tuple[float, float]] | None = None

    @model_validator(mode="after")
    def validate_shape(self) -> ZoneConfig:
        if self.kind == "rectangle":
            missing = [name for name in ("x1", "y1", "x2", "y2") if getattr(self, name) is None]
            if missing:
                raise ValueError(f"rectangle zone '{self.id}' missing coordinates: {missing}")
        elif self.kind == "polygon" and (not self.points or len(self.points) < 3):
            raise ValueError(f"polygon zone '{self.id}' needs at least 3 points")
        return self

    def rectangle(self) -> tuple[float, float, float, float] | None:
        if self.kind != "rectangle":
            return None
        assert self.x1 is not None and self.y1 is not None
        assert self.x2 is not None and self.y2 is not None
        return (self.x1, self.y1, self.x2, self.y2)


class RoomConfig(BaseModel):
    id: str
    name: str
    camera: CameraConfig = Field(default_factory=CameraConfig)
    zones: list[ZoneConfig] = Field(default_factory=list)
    occupancy_threshold: int | None = Field(default=None, ge=1)


class RoomsFile(BaseModel):
    rooms: list[RoomConfig]

    @field_validator("rooms")
    @classmethod
    def unique_room_ids(cls, rooms: list[RoomConfig]) -> list[RoomConfig]:
        ids = [room.id for room in rooms]
        if len(ids) != len(set(ids)):
            raise ValueError("room ids must be unique")
        if not rooms:
            raise ValueError("at least one room is required")
        return rooms


def default_rooms() -> list[RoomConfig]:
    return RoomsFile.model_validate(
        {
            "rooms": [
                {
                    "id": "lobby",
                    "name": "Lobby",
                    "occupancy_threshold": 4,
                    "camera": {"source": "demo"},
                    "zones": [
                        {
                            "id": "entrance",
                            "name": "Entrance",
                            "kind": "rectangle",
                            "x1": 0.02,
                            "y1": 0.08,
                            "x2": 0.38,
                            "y2": 0.96,
                        },
                        {
                            "id": "floor",
                            "name": "Open Floor",
                            "kind": "polygon",
                            "points": [[0.40, 0.10], [0.98, 0.10], [0.98, 0.96], [0.40, 0.96]],
                        },
                    ],
                },
                {
                    "id": "meeting",
                    "name": "Meeting Room",
                    "occupancy_threshold": 3,
                    "camera": {"source": "demo"},
                    "zones": [
                        {
                            "id": "table",
                            "name": "Conference Table",
                            "kind": "rectangle",
                            "x1": 0.12,
                            "y1": 0.18,
                            "x2": 0.88,
                            "y2": 0.90,
                        }
                    ],
                },
            ]
        }
    ).rooms


def load_rooms(path: str | Path | None) -> list[RoomConfig]:
    if path is None:
        return default_rooms()
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"rooms config not found: {file_path}")
    raw: Any = yaml.safe_load(file_path.read_text(encoding="utf-8")) or {}
    return RoomsFile.model_validate(raw).rooms


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_mode: Literal["demo", "rtsp", "file"] = "demo"
    detector_backend: Literal["mock", "yolo"] = "mock"
    api_host: str = "0.0.0.0"
    api_port: int = Field(default=8000, ge=1, le=65535)

    rooms_config_path: str = "configs/rooms.yaml"
    rtsp_url: str | None = None

    yolo_model_path: str = "yolov8n.pt"
    yolo_confidence: float = Field(default=0.40, ge=0.0, le=1.0)
    yolo_iou: float = Field(default=0.45, ge=0.0, le=1.0)

    fps_throttle: float = Field(default=6.0, gt=0.0)
    occupancy_threshold: int = Field(default=4, ge=1)
    overcrowd_hold_frames: int = Field(default=3, ge=1)
    track_miss_timeout_seconds: float = Field(default=2.0, gt=0.0)

    reconnect_initial_backoff_seconds: float = Field(default=1.0, gt=0.0)
    reconnect_max_backoff_seconds: float = Field(default=30.0, gt=0.0)

    telegram_bot_token: str | None = None
    telegram_chat_id: str | None = None
    telegram_dry_run: bool = True
    alert_cooldown_seconds: float = Field(default=60.0, ge=0.0)
    telegram_max_retries: int = Field(default=3, ge=1)

    log_level: str = "INFO"
    log_format: Literal["json", "text"] = "json"
    pipeline_autostart: bool = True

    @field_validator("telegram_bot_token", "telegram_chat_id", "rtsp_url", mode="before")
    @classmethod
    def empty_str_to_none(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def validate_backoff(self) -> Settings:
        if self.reconnect_max_backoff_seconds < self.reconnect_initial_backoff_seconds:
            raise ValueError("reconnect_max_backoff_seconds must be >= initial backoff")
        return self

    @property
    def telegram_configured(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    @property
    def telegram_dry_run_effective(self) -> bool:
        return self.telegram_dry_run or not self.telegram_configured

    def resolved_rooms(self) -> list[RoomConfig]:
        rooms = load_rooms(self.rooms_config_path)
        resolved: list[RoomConfig] = []
        for index, room in enumerate(rooms):
            camera = room.camera
            source = camera.source
            if self.app_mode == "demo":
                source = "demo"
            elif (self.app_mode == "rtsp" and index == 0 and self.rtsp_url) or (
                self.app_mode == "file" and source == "demo" and self.rtsp_url
            ):
                source = self.rtsp_url
            resolved.append(room.model_copy(update={"camera": CameraConfig(source=source)}))
        return resolved

    def threshold_for(self, room: RoomConfig) -> int:
        return room.occupancy_threshold or self.occupancy_threshold


def load_settings(**overrides: Any) -> Settings:
    return Settings(**overrides)
