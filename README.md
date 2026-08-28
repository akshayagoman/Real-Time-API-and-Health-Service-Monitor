# Real-Time API & Service Health Monitor

A Python/FastAPI dashboard that checks HTTP services on a schedule and records their status, response time, and uptime.

## Features

- Add, pause, delete, and manually check HTTP monitors
- Configurable expected status code, timeout, and check interval
- Live health summary: healthy, degraded, down, and paused services
- SQLite persistence in `data/health_monitor.db` and recent check history
- Automatic background checks via APScheduler

## Run locally

1. Create and activate a virtual environment:

   ```powershell
   C:\path\to\python.exe -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install dependencies and start the server:

   ```powershell
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```

3. Open http://127.0.0.1:8000.

## API

- `GET /api/summary` — dashboard totals
- `GET /api/monitors` — monitors and their latest results
- `POST /api/monitors` — create a monitor
- `POST /api/monitors/{id}/check` — run a check immediately
- `PATCH /api/monitors/{id}/toggle` — pause/resume a monitor
- `DELETE /api/monitors/{id}` — remove a monitor
- `GET /api/monitors/{id}/results` — recent check history
