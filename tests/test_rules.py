from office_cv_analytics.rules import RuleEngine


def test_activity_started_when_room_becomes_occupied():
    engine = RuleEngine(hold_frames=2)
    events = engine.evaluate(room_id="lobby", room_name="Lobby", occupancy=1, threshold=4)
    assert [event.event_type for event in events] == ["activity_started"]


def test_overcrowding_requires_hold_frames_then_clears():
    engine = RuleEngine(hold_frames=3)
    kwargs = {"room_id": "lobby", "room_name": "Lobby", "threshold": 3}

    assert engine.evaluate(occupancy=3, **kwargs)[0].event_type == "activity_started"
    assert engine.evaluate(occupancy=3, **kwargs) == []
    events = engine.evaluate(occupancy=4, **kwargs)
    assert [event.event_type for event in events] == ["overcrowding"]
    assert engine.is_overcrowded("lobby")

    cleared = engine.evaluate(occupancy=1, **kwargs)
    assert [event.event_type for event in cleared] == ["occupancy_cleared"]
    assert not engine.is_overcrowded("lobby")


def test_overcrowding_does_not_repeat_while_still_over_threshold():
    engine = RuleEngine(hold_frames=1)
    kwargs = {"room_id": "meeting", "room_name": "Meeting", "threshold": 2}
    first = engine.evaluate(occupancy=2, **kwargs)
    second = engine.evaluate(occupancy=3, **kwargs)
    assert any(event.event_type == "overcrowding" for event in first)
    assert second == []
