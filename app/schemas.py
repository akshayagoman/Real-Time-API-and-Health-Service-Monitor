from datetime import datetime

from pydantic import BaseModel, Field, HttpUrl


class MonitorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    url: HttpUrl
    method: str = Field(default="GET", pattern="^(GET|HEAD|POST)$")
    expected_status: int = Field(default=200, ge=100, le=599)
    interval_seconds: int = Field(default=60, ge=15, le=86400)
    timeout_seconds: int = Field(default=10, ge=1, le=120)


class ResultOut(BaseModel):
    id: int
    status: str
    status_code: int | None
    response_time_ms: float | None
    error_message: str | None
    checked_at: datetime

    class Config:
        from_attributes = True


class MonitorOut(BaseModel):
    id: int
    name: str
    url: str
    method: str
    expected_status: int
    interval_seconds: int
    timeout_seconds: int
    is_active: bool
    current_status: str
    last_checked_at: datetime | None
    created_at: datetime
    latest_result: ResultOut | None = None
    uptime_percentage: float | None = None

