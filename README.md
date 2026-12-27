# Office CV Analytics

Real-time room occupancy and activity analytics for office cameras. The service ingests RTSP (or a built-in demo stream), detects people, counts occupancy inside configured zones, tracks dwell time, and raises overcrowding alerts through a FastAPI dashboard and Telegram.

[![CI](https://github.com/ctbtwyk9wt-jpg/office-cv-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/ctbtwyk9wt-jpg/office-cv-analytics/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)
![OpenCV](https://img.shields.io/badge/vision-OpenCV-5C3EE8)

## Architecture

```mermaid
flowchart LR
    A[RTSP camera / video file / demo generator] --> B[OpenCV capture]
    B --> C[YOLOv8 or mock detector]
    C --> D[IoU tracker]
    D --> E[Zone occupancy tracker]
    E --> F[Rule engine]
    F --> G[FastAPI dashboard and metrics]
    F --> H[Telegram alerts]
```

Each room runs through the same path: resilient frame capture, person detection, ID assignment, polygon/rectangle ROI counting, dwell and peak occupancy, then rule evaluation. Demo mode uses a deterministic synthetic camera and mock detector so the full pipeline can run without a GPU, camera, or network.

## Engineering highlights

- Typed `pydantic-settings` configuration for cameras, YOLO thresholds, FPS throttle, occupancy limits, Telegram credentials, cooldowns, and API bind address.
- YAML room layouts with normalized rectangle and polygon zones.
- Capture wrapper with RTSP reconnect and exponential backoff, plus FPS sampling.
- Detector interface with lazy Ultralytics YOLOv8 import and a deterministic mock backend for CI.
- Occupancy uses the person's feet point against ROI zones; the tracker records current count, peak count, and dwell time.
- Rule engine emits activity, overcrowding, and clear events after a configurable hold window.
- Async Telegram notifier with per-room/event cooldown, retry handling, and dry-run logging when credentials are absent.
- Structured JSON logs with room and camera context.
- FastAPI `/health`, `/ready`, `/metrics`, `/api/rooms`, annotated JPEG frames, and a live status dashboard at `/`.
- Docker image that runs as a non-root user with a healthcheck.

## Quickstart (demo mode)

Demo mode needs no camera, Telegram bot, or YOLO weights.

### Local

```bash
git clone https://github.com/ctbtwyk9wt-jpg/office-cv-analytics.git
cd office-cv-analytics
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
python -m office_cv_analytics
```

Open [http://localhost:8000](http://localhost:8000) for the live dashboard.

### Docker

```bash
docker compose up --build
```

The compose file defaults to `APP_MODE=demo` and `DETECTOR_BACKEND=mock`. Override those variables, plus `RTSP_URL`, when a real camera is available.

## RTSP and YOLOv8

```bash
pip install -e ".[yolo]"
```

Set the following in `.env`:

```bash
APP_MODE=rtsp
DETECTOR_BACKEND=yolo
RTSP_URL=rtsp://username:password@192.168.1.100:554/Streaming/Channels/101
YOLO_MODEL_PATH=yolov8n.pt
YOLO_CONFIDENCE=0.40
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
TELEGRAM_DRY_RUN=false
```

Room zones live in `configs/rooms.yaml`. Coordinates may be normalized to the 0-1 range so the same layout works at different camera resolutions.

## API

| Endpoint | Purpose |
| --- | --- |
| `GET /` | Live occupancy dashboard |
| `GET /health` | Liveness probe |
| `GET /ready` | Readiness probe; 503 until the pipeline has processed frames |
| `GET /metrics` | Prometheus-style process and occupancy metrics |
| `GET /api/rooms` | Current occupancy, peak, dwell time, zones, and recent alerts |
| `GET /api/rooms/{room_id}` | Snapshot for one room |
| `GET /api/rooms/{room_id}/frame.jpg` | Latest annotated frame |

## Configuration

See `.env.example` for the full list. Common settings:

| Variable | Default | Meaning |
| --- | --- | --- |
| `APP_MODE` | `demo` | `demo`, `rtsp`, or `file` |
| `DETECTOR_BACKEND` | `mock` | `mock` or `yolo` |
| `FPS_THROTTLE` | `6` | Target processing rate |
| `OCCUPANCY_THRESHOLD` | `4` | Default overcrowding threshold |
| `ALERT_COOLDOWN_SECONDS` | `60` | Per-room alert cooldown |
| `API_PORT` | `8000` | HTTP port |

## Tests and lint

The test suite is deterministic and does not need a GPU, camera, or network:

```bash
ruff check .
ruff format --check .
pytest
```

GitHub Actions runs the same lint and test commands, then builds the Docker image.

## Project layout

```
src/office_cv_analytics/   Application package
configs/rooms.yaml         Room cameras and ROI zones
tests/                     Unit and API tests
Dockerfile                 Slim runtime image
docker-compose.yml         Demo or RTSP service
```
