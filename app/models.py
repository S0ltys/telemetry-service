from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class TelemetryRecord(Base):
    """One snapshot of a robot: which device, when, battery voltage and the 4 servo angles."""

    __tablename__ = "telemetry"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(String(64), index=True)
    # Always stored in UTC. SQLite drops tzinfo on read, so the schema re-attaches UTC on output.
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    voltage_v: Mapped[float] = mapped_column(Float)
    angles_deg: Mapped[list[float]] = mapped_column(JSON)
