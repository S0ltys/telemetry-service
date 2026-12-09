"""HTTP API for robot telemetry.

Run locally:   API_KEY=dev-key uvicorn app.main:app --reload
Swagger UI:    http://localhost:8000/docs
"""

import os
import secrets
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from alembic.config import Config
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from alembic import command

from .database import make_engine, make_session_factory
from .models import TelemetryRecord
from .schemas import TelemetryIn, TelemetryOut

DEFAULT_DATABASE_URL = "sqlite:///./telemetry.db"
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def alembic_config(database_url: str) -> Config:
    """Alembic settings for the given database. Used by the app and by the migration tests."""
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    # Escape % so ConfigParser does not treat it as interpolation (URLs may contain it).
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    return config


def create_app(database_url: str | None = None, api_key: str | None = None) -> FastAPI:
    url = database_url or os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
    key = api_key if api_key is not None else os.getenv("API_KEY", "")
    if not key:
        # Fail closed: an API without a key would accept writes from anyone.
        raise RuntimeError("API_KEY must be set; the telemetry API refuses to start without it")

    engine = make_engine(url)
    SessionLocal = make_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        # Apply versioned migrations on startup. The schema comes from alembic/versions, not
        # from the models, so every change is recorded and can be downgraded.
        command.upgrade(alembic_config(url), "head")
        yield
        engine.dispose()

    app = FastAPI(
        title="Robot Telemetry Service",
        version="1.1.0",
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

    def require_api_key(x_api_key: Annotated[str | None, Header()] = None) -> None:
        # compare_digest takes time independent of where the strings differ, so the key
        # cannot be guessed one character at a time from response timing.
        if x_api_key is None or not secrets.compare_digest(
            x_api_key.encode(), key.encode()
        ):
            raise HTTPException(
                status_code=401,
                detail="missing or invalid X-API-Key header",
                headers={"WWW-Authenticate": "ApiKey"},
            )

    @app.get("/health", tags=["ops"])
    def health(db: DbSession) -> JSONResponse:
        """Liveness and readiness in one check. Also returns the image version, so a deploy
        script can confirm that the NEW container is the one answering."""
        version = os.getenv("APP_VERSION", "dev")
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return JSONResponse(
                status_code=503,
                content={"status": "unavailable", "database": "down", "version": version},
            )
        return JSONResponse(
            status_code=200,
            content={"status": "ok", "database": "up", "version": version},
        )

    @app.post(
        "/telemetry",
        status_code=201,
        response_model=TelemetryOut,
        tags=["telemetry"],
        dependencies=[Depends(require_api_key)],
    )
    def create_telemetry(payload: TelemetryIn, db: DbSession) -> TelemetryOut:
        record = TelemetryRecord(**payload.model_dump())
        db.add(record)
        db.commit()
        db.refresh(record)
        return TelemetryOut.model_validate(record)

    @app.get(
        "/telemetry",
        response_model=list[TelemetryOut],
        tags=["telemetry"],
        dependencies=[Depends(require_api_key)],
    )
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
