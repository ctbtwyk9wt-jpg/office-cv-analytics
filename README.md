# Office CV Analytics (YOLOv8 + OpenCV + Telegram)

Real-time computer vision system for monitoring room occupancy via RTSP IP cameras. Detects entry/exit events, calculates dwell duration, saves short activity clips, and sends automated reports to Telegram.

## Tech Stack
- **Python 3.10+**
- **YOLOv8 (Ultralytics)** - person detection and tracking
- **OpenCV** - RTSP stream ingestion and video clip recording
- **Telegram Bot API** - automated event alerts and summaries

## Key Features
- Connects to Hikvision (or any standard) IP cameras over RTSP
- Logs entry/exit timestamps and total dwell time
- Automatically captures and exports short activity clips
- Sends real-time notifications and reports to a Telegram chat

## Setup & Usage

1. Clone the repository:
```bash
git clone https://github.com/ctbtwyk9wt-jpg/office-cv-analytics.git
cd office-cv-analytics
```

2. Create a virtual environment and install dependencies:
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

3. Configure environment variables:
```bash
copy .env.example .env
```
Fill in your RTSP_URL, TELEGRAM_BOT_TOKEN, and TELEGRAM_CHAT_ID inside .env.

4. Run the pipeline:
```bash
python main.py
```
