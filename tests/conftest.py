from __future__ import annotations

from pathlib import Path

import pytest

from office_cv_analytics.config import Settings, load_rooms

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def rooms_yaml(tmp_path: Path) -> Path:
    source = ROOT / "configs" / "rooms.yaml"
    target = tmp_path / "rooms.yaml"
    target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    return target


@pytest.fixture
def settings(rooms_yaml: Path) -> Settings:
    return Settings(
        _env_file=None,
        app_mode="demo",
        detector_backend="mock",
        rooms_config_path=str(rooms_yaml),
        fps_throttle=30,
        occupancy_threshold=4,
        overcrowd_hold_frames=2,
        alert_cooldown_seconds=60,
        telegram_dry_run=True,
        pipeline_autostart=False,
        log_format="text",
        reconnect_initial_backoff_seconds=0.01,
        reconnect_max_backoff_seconds=0.02,
    )


@pytest.fixture
def rooms(settings: Settings):
    return load_rooms(settings.rooms_config_path)
