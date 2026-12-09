from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(tmp_path) -> Iterator[TestClient]:
    """A fresh app with its own SQLite file per test, so tests never share data."""
    app = create_app(f"sqlite:///{tmp_path / 'test.db'}")
    # Entering the context manager runs the lifespan hook, which creates the tables.
    with TestClient(app) as test_client:
        yield test_client
