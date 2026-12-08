"""Shared pytest fixtures for GramaKart API tests."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient using an isolated app instance."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
