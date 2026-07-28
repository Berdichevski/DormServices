import os

import pytest
from fastapi.testclient import TestClient

os.environ["DORMSERVICES_DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["DORMSERVICES_SECRET_KEY"] = "test-secret-key-with-at-least-32-bytes"
os.environ["DORMSERVICES_AUTO_CREATE_TABLES"] = "true"

from dormservices.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client
