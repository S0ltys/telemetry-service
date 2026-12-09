import pytest

from app.main import create_app

VALID = {
    "device_id": "turtle-01",
    "recorded_at": "2026-11-27T12:00:00Z",
    "voltage_v": 6.1,
    "angles_deg": [90.0, 45.0, 120.0, 10.0],
}


def test_write_without_api_key_is_rejected(anonymous_client):
    r = anonymous_client.post("/telemetry", json=VALID)
    assert r.status_code == 401
    assert r.headers["WWW-Authenticate"] == "ApiKey"


def test_write_with_wrong_api_key_is_rejected(anonymous_client):
    r = anonymous_client.post("/telemetry", json=VALID, headers={"X-API-Key": "wrong"})
    assert r.status_code == 401


def test_read_without_api_key_is_rejected(anonymous_client):
    assert anonymous_client.get("/telemetry").status_code == 401


def test_read_with_api_key_is_allowed(client):
    assert client.get("/telemetry").status_code == 200


def test_health_stays_public(anonymous_client):
    # Monitoring and the Docker healthcheck must work without a key.
    assert anonymous_client.get("/health").status_code == 200


def test_app_refuses_to_start_without_api_key(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="API_KEY must be set"):
        create_app("sqlite:///:memory:")


def test_empty_api_key_is_treated_as_missing(monkeypatch):
    monkeypatch.setenv("API_KEY", "")
    with pytest.raises(RuntimeError):
        create_app("sqlite:///:memory:")

