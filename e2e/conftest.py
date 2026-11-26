"""End-to-end fixtures: run the real app on a free port and reset it before every test.

Set SHOPFRONT_E2E_URL to point the tests at an already running instance instead
(for example the hosted testbed). That instance must have SHOPFRONT_TEST_MODE=1.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator

import httpx
import pytest


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="session")
def base_url() -> Iterator[str]:
    external = os.environ.get("SHOPFRONT_E2E_URL")
    if external:
        yield external.rstrip("/")
        return
    port = _free_port()
    env = {
        **os.environ,
        "SHOPFRONT_DATABASE_URL": "sqlite:///./e2e.db",
        "SHOPFRONT_TEST_MODE": "1",
        "SHOPFRONT_SECRET_KEY": "e2e-key",
    }
    command = [
        sys.executable,
        "-m",
        "uvicorn",
        "shopfront.main:app",
        "--port",
        str(port),
        "--log-level",
        "warning",
    ]
    process = subprocess.Popen(command, env=env)
    url = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            if httpx.get(f"{url}/health", timeout=1).status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.2)
    else:
        process.terminate()
        raise RuntimeError("the app did not start")
    yield url
    process.terminate()
    process.wait(timeout=10)


@pytest.fixture(autouse=True)
def fresh_data(base_url: str) -> None:
    """Every test starts from the seed data."""
    httpx.post(f"{base_url}/api/v1/test/reset", timeout=10).raise_for_status()
