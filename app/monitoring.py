from datetime import datetime, timedelta
from time import perf_counter

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import CheckResult, Monitor


async def check_monitor(monitor_id: int) -> None:
    """Run one HTTP check and persist its result."""
    db: Session = SessionLocal()
    try:
        monitor = db.get(Monitor, monitor_id)
        if not monitor or not monitor.is_active:
            return

        started = perf_counter()
        status = "down"
        status_code = None
        error_message = None
        response_time_ms = None
        try:
            async with httpx.AsyncClient(follow_redirects=True) as client:
                response = await client.request(
                    monitor.method, monitor.url, timeout=monitor.timeout_seconds
                )
            response_time_ms = round((perf_counter() - started) * 1000, 2)
            status_code = response.status_code
            status = "healthy" if status_code == monitor.expected_status else "degraded"
            if status != "healthy":
                error_message = f"Expected HTTP {monitor.expected_status}, got HTTP {status_code}."
        except httpx.HTTPError as exc:
            response_time_ms = round((perf_counter() - started) * 1000, 2)
            error_message = str(exc) or exc.__class__.__name__

        monitor.current_status = status
        monitor.last_checked_at = datetime.utcnow()
        db.add(CheckResult(
            monitor_id=monitor.id,
            status=status,
            status_code=status_code,
            response_time_ms=response_time_ms,
            error_message=error_message,
        ))
        db.commit()
    finally:
        db.close()


async def run_due_checks() -> None:
    """Called by the scheduler; checks monitors whose interval has elapsed."""
    db: Session = SessionLocal()
    try:
        monitors = db.scalars(select(Monitor).where(Monitor.is_active.is_(True))).all()
        due_ids = [
            monitor.id for monitor in monitors
            if monitor.last_checked_at is None
            or datetime.utcnow() - monitor.last_checked_at >= timedelta(seconds=monitor.interval_seconds)
        ]
    finally:
        db.close()

    for monitor_id in due_ids:
        await check_monitor(monitor_id)


def recent_results(db: Session, monitor_id: int, limit: int = 30) -> list[CheckResult]:
    return list(db.scalars(
        select(CheckResult)
        .where(CheckResult.monitor_id == monitor_id)
        .order_by(desc(CheckResult.checked_at))
        .limit(limit)
    ))

