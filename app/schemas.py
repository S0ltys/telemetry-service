"""Request and response contracts. Validation lives here, so bad data never reaches the database."""

from datetime import UTC, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

DeviceId = Annotated[
    str,
    Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$"),
]
# Angles are checked per item: a servo cannot be outside 0..180 degrees.
ServoAngle = Annotated[float, Field(ge=0, le=180, allow_inf_nan=False)]


class TelemetryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unknown fields are an error, not silently ignored

    device_id: DeviceId
    recorded_at: datetime
    voltage_v: Annotated[float, Field(ge=0, le=15, allow_inf_nan=False)]
    angles_deg: list[ServoAngle] = Field(min_length=4, max_length=4)

    @field_validator("recorded_at")
    @classmethod
    def require_timezone_and_normalise(cls, value: datetime) -> datetime:
        # A naive timestamp is ambiguous (which zone?), so it is rejected instead of guessed.
        if value.utcoffset() is None:
            raise ValueError("recorded_at must include a timezone, e.g. 2026-11-27T12:00:00Z")
        return value.astimezone(UTC)


class TelemetryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    device_id: str
    recorded_at: datetime
    voltage_v: float
    angles_deg: list[float]

    @field_validator("recorded_at")
    @classmethod
    def ensure_utc(cls, value: datetime) -> datetime:
        # SQLite returns naive datetimes (stored as UTC), so label them as UTC.
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        # PostgreSQL returns aware datetimes in the session's local zone. Convert to UTC so the
        # API contract is the same no matter which database is used.
        return value.astimezone(UTC)
