"""Application factory."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import inspect

from shopfront import __version__
from shopfront.config import Settings
from shopfront.db import Base, make_engine, make_session_factory
from shopfront.security import SessionCodec
from shopfront.seed import reset_database
from shopfront.services.pricing import format_money

_HERE = Path(__file__).parent


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application: engine, templates, routes and (on first run) seed data."""
    from shopfront.routes import admin, api, web

    settings = settings or Settings.from_env()
    app = FastAPI(title="Shopfront Testbed", version=__version__)
    engine = make_engine(settings.database_url)
    templates = Jinja2Templates(directory=str(_HERE / "templates"))
    templates.env.filters["money"] = format_money

    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.templates = templates
    app.state.codec = SessionCodec(settings.secret_key)

    if not inspect(engine).has_table("products"):
        Base.metadata.create_all(engine)
        with app.state.session_factory() as session:
            reset_database(session)

    app.mount("/static", StaticFiles(directory=str(_HERE / "static")), name="static")
    app.include_router(web.router)
    app.include_router(admin.router)
    app.include_router(api.router)
    return app
