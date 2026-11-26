"""Shared fixtures: an application on a fresh in-memory database per test."""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest
from fastapi.testclient import TestClient

from shopfront.app import create_app
from shopfront.config import Settings
from shopfront.seed import SHOPPER_EMAIL, SHOPPER_PASSWORD

ClientFactory = Callable[..., TestClient]


@pytest.fixture
def make_client() -> Iterator[ClientFactory]:
    clients: list[TestClient] = []

    def factory(bugs: frozenset[str] = frozenset(), test_mode: bool = True) -> TestClient:
        settings = Settings(
            database_url="sqlite://", secret_key="test-key", test_mode=test_mode, bugs=bugs
        )
        client = TestClient(create_app(settings), follow_redirects=False)
        clients.append(client)
        return client

    yield factory
    for client in clients:
        client.close()


@pytest.fixture
def client(make_client: ClientFactory) -> TestClient:
    return make_client()


@pytest.fixture
def shopper(client: TestClient) -> TestClient:
    """A client that is logged in as the seeded shopper."""
    response = client.post("/login", data={"email": SHOPPER_EMAIL, "password": SHOPPER_PASSWORD})
    assert response.status_code == 303
    return client
