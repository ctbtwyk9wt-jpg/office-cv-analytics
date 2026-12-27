import numpy as np

from office_cv_analytics.alerts import TelegramNotifier
from office_cv_analytics.config import Settings
from office_cv_analytics.pipeline import AnalyticsPipeline
from office_cv_analytics.state import AnalyticsState


def test_pipeline_process_frame_updates_state_and_emits_rules(settings: Settings, rooms):
    state = AnalyticsState()
    notifier = TelegramNotifier(bot_token=None, chat_id=None, dry_run=True, cooldown_seconds=0)
    pipeline = AnalyticsPipeline(settings, state, notifier=notifier, rooms=rooms)
    lobby = next(room for room in rooms if room.id == "lobby")
    frame = np.zeros((480, 640, 3), dtype=np.uint8)

    snapshot, events = pipeline.process_frame(lobby, frame, timestamp=0.0)
    assert snapshot.frames_processed == 1
    assert snapshot.occupancy >= 0
    stored = state.get_room("lobby")
    assert stored is not None
    assert stored.room_id == "lobby"
    assert state.get_frame("lobby") is not None
    # First occupied frame should raise activity_started for the demo lobby scene.
    assert (
        any(event.event_type == "activity_started" for event in events) or snapshot.occupancy == 0
    )


def test_demo_scene_eventually_crosses_lobby_threshold(settings: Settings, rooms):
    state = AnalyticsState()
    pipeline = AnalyticsPipeline(settings, state, rooms=rooms)
    lobby = next(room for room in rooms if room.id == "lobby")
    frame = np.zeros((480, 640, 3), dtype=np.uint8)
    seen_overcrowd = False
    peak = 0
    for i in range(60):
        snapshot, events = pipeline.process_frame(lobby, frame, timestamp=float(i))
        peak = max(peak, snapshot.occupancy)
        if any(event.event_type == "overcrowding" for event in events):
            seen_overcrowd = True
            break
    assert peak >= lobby.occupancy_threshold
    assert seen_overcrowd
