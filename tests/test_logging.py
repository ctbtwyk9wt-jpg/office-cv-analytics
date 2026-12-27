import json
import logging

from office_cv_analytics.logging import JsonFormatter, get_logger


def test_json_formatter_includes_room_context():
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="office_cv_analytics.pipeline",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="frame processed",
        args=(),
        exc_info=None,
    )
    record.room_id = "lobby"
    record.camera = "demo"
    record.occupancy = 3
    payload = json.loads(formatter.format(record))
    assert payload["msg"] == "frame processed"
    assert payload["room_id"] == "lobby"
    assert payload["camera"] == "demo"
    assert payload["occupancy"] == 3


def test_context_adapter_merges_extra():
    logger = get_logger("test.logger", room_id="meeting")
    assert logger.extra["room_id"] == "meeting"
