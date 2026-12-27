"""Frame ingestion for synthetic demo streams, video files, and RTSP cameras."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Protocol

import cv2
import numpy as np

from office_cv_analytics.demo_scene import FRAME_HEIGHT, FRAME_WIDTH, render_demo_frame
from office_cv_analytics.logging import get_logger

logger = get_logger(__name__)


class VideoBackend(Protocol):
    def open(self) -> bool: ...

    def read(self) -> tuple[bool, np.ndarray | None]: ...

    def release(self) -> None: ...


class OpenCVBackend:
    """Thin OpenCV VideoCapture wrapper for files, webcams, and RTSP URLs."""

    def __init__(self, source: str) -> None:
        self.source = source
        self._cap: cv2.VideoCapture | None = None

    def open(self) -> bool:
        self.release()
        capture_source: str | int = int(self.source) if self.source.isdigit() else self.source
        self._cap = cv2.VideoCapture(capture_source)
        if isinstance(capture_source, str) and capture_source.lower().startswith("rtsp"):
            self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return bool(self._cap is not None and self._cap.isOpened())

    def read(self) -> tuple[bool, np.ndarray | None]:
        if self._cap is None:
            return False, None
        ok, frame = self._cap.read()
        if not ok:
            return False, None
        return True, frame

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class SyntheticCapture:
    """Deterministic in-memory camera so the pipeline runs without hardware."""

    def __init__(
        self,
        room_id: str,
        width: int = FRAME_WIDTH,
        height: int = FRAME_HEIGHT,
    ) -> None:
        self.room_id = room_id
        self.width = width
        self.height = height
        self.frame_index = 0
        self.reconnects = 0

    def read(self) -> np.ndarray | None:
        frame = render_demo_frame(self.room_id, self.frame_index, self.width, self.height)
        self.frame_index += 1
        return frame

    def close(self) -> None:
        return None


class FpsThrottle:
    """Sleep so a processing loop stays near the configured frames-per-second."""

    def __init__(
        self,
        fps: float,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.min_interval = 1.0 / fps
        self._clock = clock
        self._sleeper = sleeper
        self._next_ts = clock()

    def wait(self) -> None:
        now = self._clock()
        delay = self._next_ts - now
        if delay > 0:
            self._sleeper(delay)
            now = self._clock()
        self._next_ts = max(self._next_ts + self.min_interval, now)


class ResilientCapture:
    """Reconnect with exponential backoff when an RTSP stream or file drops."""

    def __init__(
        self,
        source: str,
        *,
        backend_factory: Callable[[str], VideoBackend] | None = None,
        initial_backoff: float = 1.0,
        max_backoff: float = 30.0,
        loop_video: bool = True,
        sleeper: Callable[[float], None] = time.sleep,
        stop_event: threading.Event | None = None,
        room_id: str | None = None,
    ) -> None:
        self.source = source
        self._backend_factory = backend_factory or OpenCVBackend
        self.initial_backoff = initial_backoff
        self.max_backoff = max_backoff
        self.loop_video = loop_video
        self._sleeper = sleeper
        self._stop = stop_event or threading.Event()
        self.room_id = room_id
        self.reconnects = 0
        self.frames_read = 0
        self._backend: VideoBackend | None = None
        self._backoff = initial_backoff
        self._log = get_logger(__name__, room_id=room_id, camera=source)

    def _connect(self) -> bool:
        backend = self._backend_factory(self.source)
        opened = backend.open()
        if not opened:
            backend.release()
            self._log.warning("camera open failed", extra={"event": "camera_open_failed"})
            return False
        self._backend = backend
        self._log.info("camera connected", extra={"event": "camera_connected"})
        return True

    def _drop(self) -> None:
        if self._backend is not None:
            self._backend.release()
            self._backend = None
        self.reconnects += 1
        self._log.warning("camera disconnected; will retry", extra={"event": "camera_reconnect"})

    def _sleep_backoff(self) -> None:
        self._sleeper(self._backoff)
        self._backoff = min(self._backoff * 2.0, self.max_backoff)

    def read(self) -> np.ndarray | None:
        while not self._stop.is_set():
            if self._backend is None and not self._connect():
                self._sleep_backoff()
                continue
            assert self._backend is not None
            ok, frame = self._backend.read()
            if ok and frame is not None:
                self.frames_read += 1
                self._backoff = self.initial_backoff
                return frame
            self._drop()
            if not self.loop_video:
                return None
            self._sleep_backoff()
        return None

    def close(self) -> None:
        self._stop.set()
        if self._backend is not None:
            self._backend.release()
            self._backend = None


def build_capture(
    source: str,
    *,
    room_id: str,
    initial_backoff: float,
    max_backoff: float,
    stop_event: threading.Event,
    backend_factory: Callable[[str], VideoBackend] | None = None,
) -> SyntheticCapture | ResilientCapture:
    if source == "demo":
        return SyntheticCapture(room_id=room_id)
    return ResilientCapture(
        source,
        backend_factory=backend_factory,
        initial_backoff=initial_backoff,
        max_backoff=max_backoff,
        stop_event=stop_event,
        room_id=room_id,
    )
