from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import CheckResult, Monitor
from .monitoring import check_monitor, recent_results, run_due_checks
from .schemas import MonitorCreate, MonitorOut, ResultOut

scheduler = AsyncIOScheduler()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    scheduler.add_job(run_due_checks, "interval", seconds=5, id="health-checks")
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(title="Service Health Monitor", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


def serialize_monitor(db: Session, monitor: Monitor) -> dict:
    results = recent_results(db, monitor.id)
    latest = results[0] if results else None
    successful = sum(result.status == "healthy" for result in results)
    uptime = round(successful / len(results) * 100, 1) if results else None
    return {
        "id": monitor.id, "name": monitor.name, "url": monitor.url,
        "method": monitor.method, "expected_status": monitor.expected_status,
        "interval_seconds": monitor.interval_seconds, "timeout_seconds": monitor.timeout_seconds,
        "is_active": monitor.is_active, "current_status": monitor.current_status,
        "last_checked_at": monitor.last_checked_at, "created_at": monitor.created_at,
        "latest_result": ResultOut.model_validate(latest).model_dump() if latest else None,
        "uptime_percentage": uptime,
    }


@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.get("/api/summary")
def summary(db: Session = Depends(get_db)):
    monitors = db.scalars(select(Monitor)).all()
    return {
        "total": len(monitors),
        "healthy": sum(m.current_status == "healthy" for m in monitors),
        "degraded": sum(m.current_status == "degraded" for m in monitors),
        "down": sum(m.current_status == "down" for m in monitors),
        "paused": sum(not m.is_active for m in monitors),
    }


@app.get("/api/monitors", response_model=list[MonitorOut])
def list_monitors(db: Session = Depends(get_db)):
    monitors = db.scalars(select(Monitor).order_by(desc(Monitor.created_at))).all()
    return [serialize_monitor(db, monitor) for monitor in monitors]


@app.post("/api/monitors", response_model=MonitorOut, status_code=status.HTTP_201_CREATED)
async def create_monitor(payload: MonitorCreate, db: Session = Depends(get_db)):
    monitor = Monitor(name=payload.name, url=str(payload.url), method=payload.method,
                      expected_status=payload.expected_status, interval_seconds=payload.interval_seconds,
                      timeout_seconds=payload.timeout_seconds)
    db.add(monitor)
    db.commit()
    db.refresh(monitor)
    await check_monitor(monitor.id)
    db.refresh(monitor)
    return serialize_monitor(db, monitor)


@app.post("/api/monitors/{monitor_id}/check", response_model=MonitorOut)
async def run_manual_check(monitor_id: int, db: Session = Depends(get_db)):
    monitor = db.get(Monitor, monitor_id)
    if not monitor:
        raise HTTPException(404, "Monitor not found")
    if not monitor.is_active:
        raise HTTPException(400, "Resume this monitor before checking it")
    await check_monitor(monitor_id)
    db.refresh(monitor)
    return serialize_monitor(db, monitor)


@app.patch("/api/monitors/{monitor_id}/toggle", response_model=MonitorOut)
def toggle_monitor(monitor_id: int, db: Session = Depends(get_db)):
    monitor = db.get(Monitor, monitor_id)
    if not monitor:
        raise HTTPException(404, "Monitor not found")
    monitor.is_active = not monitor.is_active
    if not monitor.is_active:
        monitor.current_status = "paused"
    else:
        monitor.current_status = "unknown"
    db.commit()
    db.refresh(monitor)
    return serialize_monitor(db, monitor)


@app.delete("/api/monitors/{monitor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_monitor(monitor_id: int, db: Session = Depends(get_db)):
    monitor = db.get(Monitor, monitor_id)
    if not monitor:
        raise HTTPException(404, "Monitor not found")
    db.delete(monitor)
    db.commit()


@app.get("/api/monitors/{monitor_id}/results", response_model=list[ResultOut])
def monitor_results(monitor_id: int, db: Session = Depends(get_db)):
    if not db.get(Monitor, monitor_id):
        raise HTTPException(404, "Monitor not found")
    return recent_results(db, monitor_id)
