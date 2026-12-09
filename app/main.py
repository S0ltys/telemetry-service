"""HTTP API for robot telemetry.

Run locally:   uvicorn app.main:app --reload
Swagger UI:    http://localhost:8000/docs
"""

import os
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .database import Base, make_engine, make_session_factory
from .models import TelemetryRecord
from .schemas import TelemetryIn, TelemetryOut

DEFAULT_DATABASE_URL = "sqlite:///./telemetry.db"


def create_app(database_url: str | None = None) -> FastAPI:
    url = database_url or os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
    engine = make_engine(url)
    SessionLocal = make_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        # create_all is a shortcut here. A production service would use Alembic migrations.
        Base.metadata.create_all(engine)
        yield
        engine.dispose()

    app = FastAPI(
        title="Robot Telemetry Service",
        version="1.0.0",
        lifespan=lifespan,
    )

    def get_db() -> Iterator[Session]:
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()

    # Annotated keeps Depends out of the default-value position (ruff B008) and reads better.
    DbSession = Annotated[Session, Depends(get_db)]

    @app.get("/health", tags=["ops"])
    def health(db: DbSession) -> JSONResponse:
        """Liveness and readiness in one check: the service answers and the database responds."""
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return JSONResponse(
                status_code=503,
                content={"status": "unavailable", "database": "down"},
            )
        return JSONResponse(status_code=200, content={"status": "ok", "database": "up"})

    @app.post("/telemetry", status_code=201, response_model=TelemetryOut, tags=["telemetry"])
    def create_telemetry(payload: TelemetryIn, db: DbSession) -> TelemetryOut:
        record = TelemetryRecord(**payload.model_dump())
        db.add(record)
        db.commit()
        db.refresh(record)
        return TelemetryOut.model_validate(record)

    @app.get("/telemetry", response_model=list[TelemetryOut], tags=["telemetry"])
    def list_telemetry(
        db: DbSession,
        device_id: str | None = Query(default=None, max_length=64),
        limit: int = Query(default=50, ge=1, le=500),
    ) -> list[TelemetryOut]:
        """Newest records first. Optionally filter by device."""
        stmt = select(TelemetryRecord).order_by(TelemetryRecord.recorded_at.desc()).limit(limit)
        if device_id:
            stmt = stmt.where(TelemetryRecord.device_id == device_id)
        return [TelemetryOut.model_validate(r) for r in db.scalars(stmt).all()]

    return app


app = create_app()
