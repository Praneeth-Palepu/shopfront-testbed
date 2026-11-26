"""JSON API under /api/v1 (documented at /docs)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from shopfront import bugs
from shopfront.config import Settings
from shopfront.models import Order, Product
from shopfront.routes.deps import (
    current_user,
    get_db,
    get_settings,
    read_session,
    require_user,
    write_session,
)
from shopfront.security import verify_password
from shopfront.seed import reset_database
from shopfront.services import catalog, checkout, pricing

router = APIRouter(prefix="/api/v1", tags=["api"])
Db = Annotated[Session, Depends(get_db)]
Config = Annotated[Settings, Depends(get_settings)]


class ItemIn(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=checkout.MAX_QTY_PER_LINE)


class QuoteIn(BaseModel):
    items: list[ItemIn]
    coupon: str | None = None


class ShippingIn(BaseModel):
    name: str
    address: str
    city: str
    postcode: str


class OrderIn(QuoteIn):
    shipping: ShippingIn
    card_number: str


class LoginIn(BaseModel):
    email: str
    password: str


def _product_json(product: Product) -> dict[str, Any]:
    return {
        "id": product.id,
        "sku": product.sku,
        "name": product.name,
        "description": product.description,
        "category": product.category,
        "price_cents": product.price_cents,
        "stock": product.stock,
    }


def _order_json(order: Order) -> dict[str, Any]:
    return {
        "id": order.id,
        "status": order.status,
        "subtotal_cents": order.subtotal_cents,
        "discount_cents": order.discount_cents,
        "shipping_cents": order.shipping_cents,
        "tax_cents": order.tax_cents,
        "total_cents": order.total_cents,
        "coupon_code": order.coupon_code,
        "items": [
            {
                "product_id": i.product_id,
                "name": i.product_name,
                "unit_price_cents": i.unit_price_cents,
                "quantity": i.quantity,
            }
            for i in order.items
        ],
    }


def _cart_from(items: list[ItemIn]) -> dict[str, int]:
    cart: dict[str, int] = {}
    for item in items:
        cart[str(item.product_id)] = cart.get(str(item.product_id), 0) + item.quantity
    return cart


@router.get("/products")
def list_products(
    db: Db,
    settings: Config,
    q: str = "",
    category: str = "",
    sort: str = "name",
    page: int = Query(1, ge=1),
) -> dict[str, Any]:
    result = catalog.search(db, settings, query=q, category=category, sort=sort, page=page)
    return {
        "items": [_product_json(p) for p in result.items],
        "total": result.total,
        "page": result.page,
        "pages": result.pages,
    }


@router.get("/products/{product_id}")
def get_product(product_id: int, db: Db) -> dict[str, Any]:
    product = db.get(Product, product_id)
    if product is None or not product.active:
        raise HTTPException(status_code=404, detail="Product not found")
    return _product_json(product)


@router.post("/cart/quote")
def cart_quote(body: QuoteIn, db: Db, settings: Config) -> dict[str, int]:
    lines = checkout.load_lines(db, _cart_from(body.items))
    if not lines:
        raise HTTPException(status_code=422, detail="Cart is empty")
    try:
        terms = checkout.find_coupon(db, body.coupon) if body.coupon else None
        bill = pricing.quote(checkout.subtotal(lines), terms, settings)
    except pricing.CouponError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "subtotal_cents": bill.subtotal_cents,
        "discount_cents": bill.discount_cents,
        "shipping_cents": bill.shipping_cents,
        "tax_cents": bill.tax_cents,
        "total_cents": bill.total_cents,
    }


@router.post("/auth/login")
def api_login(body: LoginIn, request: Request, response: Response, db: Db) -> dict[str, Any]:
    from shopfront.models import User

    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    session = read_session(request)
    session["uid"] = user.id
    write_session(request, response, session)
    return {"id": user.id, "email": user.email, "is_admin": user.is_admin}


@router.post("/orders", status_code=201)
def create_order(body: OrderIn, request: Request, db: Db, settings: Config) -> dict[str, Any]:
    user = require_user(request, db)
    try:
        order = checkout.place_order(
            db,
            settings,
            user=user,
            cart=_cart_from(body.items),
            coupon_code=body.coupon,
            shipping=checkout.Shipping(**body.shipping.model_dump()),
            card_number=body.card_number,
        )
    except (checkout.CheckoutError, pricing.CouponError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _order_json(order)


@router.get("/orders")
def list_orders(request: Request, db: Db) -> list[dict[str, Any]]:
    user = require_user(request, db)
    orders = db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.id.desc()))
    return [_order_json(o) for o in orders]


@router.get("/bugs")
def list_bugs(settings: Config) -> dict[str, Any]:
    """Which switchable defects exist and which are on (handy for test reports)."""
    return {"catalog": bugs.CATALOG, "active": sorted(settings.bugs)}


@router.post("/test/reset")
def test_reset(request: Request, db: Db, settings: Config) -> dict[str, str]:
    """Reset the database to the seed data. Only available when SHOPFRONT_TEST_MODE=1."""
    if not settings.test_mode:
        raise HTTPException(status_code=404, detail="Not found")
    reset_database(db)
    current_user(request, db)
    return {"status": "reset"}
