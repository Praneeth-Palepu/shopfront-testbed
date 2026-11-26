"""ASGI entry point: `uvicorn shopfront.main:app`."""

from shopfront.app import create_app

app = create_app()
