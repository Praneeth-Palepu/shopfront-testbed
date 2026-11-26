"""Shared request helpers: session cookie, current user, flash messages, rendering."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from shopfront.config import Settings
from shopfront.db import session_scope
from shopfront.models import User

SESSION_COOKIE = "shopfront_session"


def get_db(request: Request) -> Iterator[Session]:
    yield from session_scope(request.app.state.session_factory)


def get_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def read_session(request: Request) -> dict[str, Any]:
    return request.app.state.codec.decode(request.cookies.get(SESSION_COOKIE))  # type: ignore[no-any-return]


def write_session(request: Request, response: Response, data: dict[str, Any]) -> None:
    token = request.app.state.codec.encode(data)
    response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax")


def current_user(request: Request, db: Session) -> User | None:
    uid = read_session(request).get("uid")
    return db.get(User, int(uid)) if uid else None


def require_user(request: Request, db: Session) -> User:
    user = current_user(request, db)
    if user is None:
        raise HTTPException(status_code=401, detail="Login required")
    return user


def render(
    request: Request, db: Session, template: str, *, status_code: int = 200, **context: Any
) -> HTMLResponse:
    """Render a page with the data every page needs (user, cart count, flash message)."""
    session = read_session(request)
    flash = session.pop("flash", None)
    context.update(
        user=current_user(request, db),
        cart_count=sum(int(q) for q in session.get("cart", {}).values()),
        flash=flash,
    )
    response: HTMLResponse = request.app.state.templates.TemplateResponse(
        request, template, context, status_code=status_code
    )
    if flash:  # shown once, so clear it from the cookie
        write_session(request, response, session)
    return response


def redirect(
    request: Request, url: str, *, flash: str | None = None, **session_changes: Any
) -> RedirectResponse:
    """Redirect (303) while updating the session cookie."""
    session = read_session(request)
    session.update(session_changes)
    if flash:
        session["flash"] = flash
    response = RedirectResponse(url, status_code=303)
    write_session(request, response, session)
    return response
