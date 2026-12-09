from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.schemas import TelemetryOut

VALID = {
    "device_id": "turtle-01",
    "recorded_at": "2026-11-27T12:00:00Z",
    "voltage_v": 6.1,
    "angles_deg": [90.0, 45.0, 120.0, 10.0],
}


# ---------- health ----------

def test_health_reports_ok_when_database_is_up(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "up", "version": "dev"}


def test_health_returns_503_when_database_is_unreachable():
    # Nothing listens on port 1, so the connection fails. The client is not entered as a
    # context manager, so the lifespan hook (which needs the database) does not run.
    app = create_app("postgresql+psycopg://nobody:wrong@127.0.0.1:1/none", api_key="test-key")
    r = TestClient(app).get("/health")
    assert r.status_code == 503
    assert r.json() == {"status": "unavailable", "database": "down", "version": "dev"}


# ---------- create ----------

def test_create_returns_201_and_the_stored_record(client):
    r = client.post("/telemetry", json=VALID)
    assert r.status_code == 201
    body = r.json()
    assert body["id"] >= 1
    assert body["device_id"] == "turtle-01"
    assert body["angles_deg"] == [90.0, 45.0, 120.0, 10.0]


def test_timestamp_with_offset_is_normalised_to_utc(client):
    payload = {**VALID, "recorded_at": "2026-11-27T14:00:00+02:00"}
    r = client.post("/telemetry", json=payload)
    assert r.status_code == 201
    assert r.json()["recorded_at"].startswith("2026-11-27T12:00:00")


def test_output_timestamp_is_utc_even_if_database_returns_local_time():
    # PostgreSQL returns aware datetimes in the session zone (e.g. +02:00); the API must say UTC.
    local_time = datetime(2026, 11, 27, 14, 0, tzinfo=timezone(timedelta(hours=2)))
    out = TelemetryOut(
        id=1, device_id="turtle-01", recorded_at=local_time, voltage_v=6.0, angles_deg=[1, 2, 3, 4]
    )
    assert out.recorded_at.utcoffset() == timedelta(0)
    assert out.recorded_at.hour == 12


@pytest.mark.parametrize(
    "field, value",
    [
        ("voltage_v", -1),                        # below range
        ("voltage_v", 16),                        # above range
        ("angles_deg", [1, 2, 3]),                # too few servos
        ("angles_deg", [1, 2, 3, 4, 5]),          # too many servos
        ("angles_deg", [1, 2, 3, 181]),           # angle above 180 degrees
        ("angles_deg", [1, 2, 3, -0.5]),          # angle below 0 degrees
        ("device_id", ""),                        # empty id
        ("device_id", "bad id!"),                 # characters outside the allowed set
        ("recorded_at", "2026-11-27T12:00:00"),   # no timezone: ambiguous, so rejected
    ],
)
def test_invalid_payload_is_rejected_with_422(client, field, value):
    r = client.post("/telemetry", json={**VALID, field: value})
    assert r.status_code == 422


def test_unknown_field_is_rejected(client):
    r = client.post("/telemetry", json={**VALID, "firmware": "9.9"})
    assert r.status_code == 422


def test_missing_field_is_rejected(client):
    payload = {k: v for k, v in VALID.items() if k != "voltage_v"}
    r = client.post("/telemetry", json=payload)
    assert r.status_code == 422


# ---------- list ----------

def test_list_returns_newest_first(client):
    client.post("/telemetry", json={**VALID, "recorded_at": "2026-11-27T10:00:00Z"})
    client.post("/telemetry", json={**VALID, "recorded_at": "2026-11-27T11:00:00Z"})
    stamps = [item["recorded_at"] for item in client.get("/telemetry").json()]
    assert stamps == sorted(stamps, reverse=True)


def test_list_filters_by_device(client):
    client.post("/telemetry", json=VALID)
    client.post("/telemetry", json={**VALID, "device_id": "arm-07"})
    r = client.get("/telemetry", params={"device_id": "arm-07"})
    assert r.status_code == 200
    assert [item["device_id"] for item in r.json()] == ["arm-07"]


def test_list_respects_limit(client):
    for minute in range(5):
        client.post("/telemetry", json={**VALID, "recorded_at": f"2026-11-27T12:0{minute}:00Z"})
    assert len(client.get("/telemetry", params={"limit": 3}).json()) == 3


def test_list_on_empty_database_returns_empty_list(client):
    r = client.get("/telemetry")
    assert r.status_code == 200
    assert r.json() == []


@pytest.mark.parametrize("limit", [0, 501])
def test_limit_outside_allowed_range_is_rejected(client, limit):
    assert client.get("/telemetry", params={"limit": limit}).status_code == 422



def test_health_reports_image_version(client, monkeypatch):
    # The deploy script compares this value with the tag it just started.
    monkeypatch.setenv("APP_VERSION", "sha-1234567")
    assert client.get("/health").json()["version"] == "sha-1234567"
