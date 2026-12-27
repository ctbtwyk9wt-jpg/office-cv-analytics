import threading

import numpy as np

from office_cv_analytics.capture import FpsThrottle, ResilientCapture, SyntheticCapture


class ScriptedBackend:
    def __init__(self, script: list[str]) -> None:
        self.script = list(script)
        self.opens = 0
        self.reads = 0

    def open(self) -> bool:
        self.opens += 1
        if not self.script:
            return False
        action = self.script.pop(0)
        return action != "fail_open"

    def read(self) -> tuple[bool, np.ndarray | None]:
        self.reads += 1
        if not self.script:
            return False, None
        action = self.script.pop(0)
        if action == "frame":
            return True, np.zeros((8, 8, 3), dtype=np.uint8)
        return False, None

    def release(self) -> None:
        return None


def test_synthetic_capture_returns_incrementing_frames():
    capture = SyntheticCapture("lobby", width=64, height=48)
    first = capture.read()
    second = capture.read()
    assert first is not None and second is not None
    assert first.shape == (48, 64, 3)
    assert capture.frame_index == 2


def test_resilient_capture_reconnects_after_open_and_read_failures():
    backends: list[ScriptedBackend] = []
    scripts = [
        ["fail_open"],
        ["ok", "fail_read"],
        ["ok", "frame"],
    ]

    def factory(source: str) -> ScriptedBackend:
        backend = ScriptedBackend(scripts[len(backends)])
        backends.append(backend)
        return backend

    sleeps: list[float] = []
    capture = ResilientCapture(
        "rtsp://example/stream",
        backend_factory=factory,
        initial_backoff=0.5,
        max_backoff=2.0,
        sleeper=sleeps.append,
        stop_event=threading.Event(),
        room_id="lobby",
    )
    frame = capture.read()
    assert frame is not None
    assert capture.reconnects >= 1
    assert sleeps[0] == 0.5
    assert sleeps[1] == 1.0
    capture.close()


def test_fps_throttle_sleeps_to_maintain_rate():
    timeline = {"now": 0.0}
    sleeps: list[float] = []

    def clock() -> float:
        return timeline["now"]

    def sleeper(delay: float) -> None:
        sleeps.append(delay)
        timeline["now"] += delay

    throttle = FpsThrottle(fps=10, clock=clock, sleeper=sleeper)
    throttle.wait()
    timeline["now"] += 0.02
    throttle.wait()
    assert sleeps
    assert sleeps[-1] > 0
