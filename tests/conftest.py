import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

TEST_API_KEY = "test-key"
# app.main calls create_app() at import time, which needs API_KEY in the environment.
os.environ.setdefault("API_KEY", TEST_API_KEY)
from app.main import create_app  # noqa: E402


@pytest.fixture
def app(tmp_path):
    """A fresh app with its own SQLite file per test, so tests never share data."""
    return create_app(f"sqlite:///{tmp_path / 'test.db'}", api_key=TEST_API_KEY)


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    """Authenticated client. Entering the context runs the lifespan hook (migrations)."""
    with TestClient(app, headers={"X-API-Key": TEST_API_KEY}) as test_client:
        yield test_client


@pytest.fixture
def anonymous_client(app) -> Iterator[TestClient]:
    """Client that sends no API key, for testing rejection."""
    with TestClient(app) as test_client:
        yield test_client
