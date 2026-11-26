"""Admin pages: manage products and orders."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from shopfront.models import Order, Product
from shopfront.routes.deps import current_user, get_db, redirect, render

router = APIRouter(prefix="/admin")
Db = Annotated[Session, Depends(get_db)]

ORDER_STATUSES = ("paid", "shipped", "delivered", "cancelled")


def _guard(request: Request, db: Session) -> Response | None:
    user = current_user(request, db)
    if user is None:
        return redirect(request, "/login", flash="Please log in.")
    if not user.is_admin:
        return render(request, db, "message.html", status_code=403, title="Admins only")
    return None


@router.get("", response_model=None)
def dashboard(request: Request, db: Db) -> Response:
    if (blocked := _guard(request, db)) is not None:
        return blocked
    products = list(db.scalars(select(Product).order_by(Product.sku)))
    orders = list(db.scalars(select(Order).order_by(Order.id.desc())))
    return render(
        request, db, "admin.html", products=products, orders=orders, statuses=ORDER_STATUSES
    )


@router.post("/products", response_model=None)
def create_product(
    request: Request,
    db: Db,
    sku: Annotated[str, Form()],
    name: Annotated[str, Form()],
    category: Annotated[str, Form()],
    price: Annotated[float, Form()],
    stock: Annotated[int, Form()],
) -> Response:
    if (blocked := _guard(request, db)) is not None:
        return blocked
    if price <= 0 or stock < 0 or not sku.strip() or not name.strip():
        return redirect(request, "/admin", flash="Product not saved: check the values.")
    if db.scalar(select(Product).where(Product.sku == sku.strip())):
        return redirect(request, "/admin", flash=f"SKU {sku.strip()} already exists.")
    db.add(
        Product(
            sku=sku.strip(),
            name=name.strip(),
            category=category.strip() or "General",
            price_cents=round(price * 100),
            stock=stock,
        )
    )
    db.commit()
    return redirect(request, "/admin", flash=f"Product {name.strip()} created.")


@router.post("/products/{product_id}/stock", response_model=None)
def set_stock(request: Request, product_id: int, db: Db, stock: Annotated[int, Form()]) -> Response:
    if (blocked := _guard(request, db)) is not None:
        return blocked
    product = db.get(Product, product_id)
    if product is None or stock < 0:
        return redirect(request, "/admin", flash="Stock not changed.")
    product.stock = stock
    db.commit()
    return redirect(request, "/admin", flash=f"Stock for {product.name} set to {stock}.")


@router.post("/orders/{order_id}/status", response_model=None)
def set_order_status(
    request: Request, order_id: int, db: Db, status: Annotated[str, Form()]
) -> Response:
    if (blocked := _guard(request, db)) is not None:
        return blocked
    order = db.get(Order, order_id)
    if order is None or status not in ORDER_STATUSES:
        return redirect(request, "/admin", flash="Order not changed.")
    order.status = status
    db.commit()
    return redirect(request, "/admin", flash=f"Order #{order.id} is now {status}.")
