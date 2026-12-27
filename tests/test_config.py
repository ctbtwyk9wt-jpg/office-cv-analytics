from pathlib import Path

import pytest
from pydantic import ValidationError

from office_cv_analytics.config import Settings, load_rooms


def test_settings_reject_invalid_confidence():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, yolo_confidence=1.5)


def test_settings_reject_invalid_port():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, api_port=0)


def test_empty_telegram_credentials_enable_dry_run():
    settings = Settings(
        _env_file=None, telegram_bot_token="", telegram_chat_id="", telegram_dry_run=False
    )
    assert settings.telegram_bot_token is None
    assert settings.telegram_dry_run_effective is True


def test_load_rooms_from_yaml(rooms_yaml: Path):
    rooms = load_rooms(rooms_yaml)
    assert {room.id for room in rooms} == {"lobby", "meeting"}
    lobby = next(room for room in rooms if room.id == "lobby")
    assert lobby.zones[0].kind == "rectangle"
    assert lobby.zones[1].kind == "polygon"


def test_demo_mode_forces_synthetic_sources(settings: Settings):
    rooms = settings.resolved_rooms()
    assert all(room.camera.source == "demo" for room in rooms)


def test_missing_rooms_config_raises(tmp_path: Path):
    missing = tmp_path / "missing.yaml"
    with pytest.raises(FileNotFoundError):
        load_rooms(missing)


def test_backoff_max_must_be_gte_initial():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            reconnect_initial_backoff_seconds=5,
            reconnect_max_backoff_seconds=1,
        )
