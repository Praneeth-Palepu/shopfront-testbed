"""Product search, filtering, sorting and paging."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from shopfront.bugs import is_on
from shopfront.config import Settings
from shopfront.models import Product

PAGE_SIZE = 8
SORT_OPTIONS = {
    "name": "Name (A to Z)",
    "price_asc": "Price, low to high",
    "price_desc": "Price, high to low",
}


@dataclass(frozen=True)
class ProductPage:
    items: list[Product]
    total: int
    page: int
    pages: int


def _filtered(query: str, category: str) -> Select[Any]:
    stmt = select(Product).where(Product.active.is_(True))
    if query:
        like = f"%{query.lower()}%"
        stmt = stmt.where(
            func.lower(Product.name).like(like) | func.lower(Product.description).like(like)
        )
    if category:
        stmt = stmt.where(Product.category == category)
    return stmt


def search(
    session: Session,
    settings: Settings,
    *,
    query: str = "",
    category: str = "",
    sort: str = "name",
    page: int = 1,
) -> ProductPage:
    """Return one page of active products."""
    if is_on(settings, "slow_search") and query:
        time.sleep(2)
    stmt = _filtered(query.strip(), category)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    descending_bug = is_on(settings, "sort_price_desc")
    if sort == "price_asc" or (sort == "price_desc" and descending_bug):
        stmt = stmt.order_by(Product.price_cents.asc(), Product.id)
    elif sort == "price_desc":
        stmt = stmt.order_by(Product.price_cents.desc(), Product.id)
    else:
        stmt = stmt.order_by(Product.name, Product.id)

    pages = max(1, -(-total // PAGE_SIZE))
    page = min(max(page, 1), pages)
    items = list(session.scalars(stmt.limit(PAGE_SIZE).offset((page - 1) * PAGE_SIZE)).all())
    return ProductPage(items=items, total=total, page=page, pages=pages)


def categories(session: Session) -> list[str]:
    stmt = (
        select(Product.category)
        .where(Product.active.is_(True))
        .distinct()
        .order_by(Product.category)
    )
    return list(session.scalars(stmt))
