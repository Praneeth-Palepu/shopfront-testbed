"""Shopper-facing pages."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from shopfront.config import Settings
from shopfront.models import Order, Product, User
from shopfront.routes.deps import (
    current_user,
    get_db,
    get_settings,
    read_session,
    redirect,
    render,
    write_session,
)
from shopfront.security import hash_password, verify_password
from shopfront.services import catalog, checkout, pricing

router = APIRouter()
Db = Annotated[Session, Depends(get_db)]
Config = Annotated[Settings, Depends(get_settings)]


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    db: Db,
    settings: Config,
    q: str = "",
    category: str = "",
    sort: str = "name",
    page: int = Query(1, ge=1),
) -> HTMLResponse:
    result = catalog.search(db, settings, query=q, category=category, sort=sort, page=page)
    return render(
        request,
        db,
        "home.html",
        result=result,
        q=q,
        category=category,
        sort=sort,
        categories=catalog.categories(db),
        sort_options=catalog.SORT_OPTIONS,
    )


@router.get("/products/{product_id}", response_class=HTMLResponse)
def product_detail(request: Request, product_id: int, db: Db) -> HTMLResponse:
    product = db.get(Product, product_id)
    if product is None or not product.active:
        return render(request, db, "message.html", status_code=404, title="Product not found")
    return render(request, db, "product.html", product=product)


# ---------------------------------------------------------------- cart


def _cart_context(db: Session, session: dict[str, Any]) -> dict[str, Any]:
    cart: dict[str, int] = session.get("cart", {})
    lines = checkout.load_lines(db, cart)
    code = str(session.get("coupon") or "")
    terms = None
    coupon_error = ""
    if code:
        try:
            terms = checkout.find_coupon(db, code)
            pricing.discount_for(checkout.subtotal(lines), terms)
        except pricing.CouponError as exc:
            coupon_error, terms = str(exc), None
    return {"lines": lines, "terms": terms, "coupon_error": coupon_error, "code": code}


def _bill(db: Session, settings: Settings, session: dict[str, Any]) -> dict[str, Any]:
    ctx = _cart_context(db, session)
    subtotal = checkout.subtotal(ctx["lines"])
    ctx["bill"] = pricing.quote(subtotal, ctx["terms"], settings)
    return ctx


@router.get("/cart", response_class=HTMLResponse)
def cart_page(request: Request, db: Db, settings: Config) -> HTMLResponse:
    return render(request, db, "cart.html", **_bill(db, settings, read_session(request)))


@router.post("/cart/add")
def cart_add(
    request: Request,
    db: Db,
    product_id: Annotated[int, Form()],
    quantity: Annotated[int, Form()] = 1,
) -> RedirectResponse:
    product = db.get(Product, product_id)
    if product is None or not product.active:
        return redirect(request, "/", flash="That product is not available.")
    if product.stock <= 0:
        return redirect(
            request, f"/products/{product_id}", flash="Sorry, this item is out of stock."
        )
    cart = dict(read_session(request).get("cart", {}))
    wanted = int(cart.get(str(product_id), 0)) + max(quantity, 1)
    cart = checkout.set_quantity(cart, product_id, wanted)
    return redirect(request, "/cart", cart=cart, flash=f"Added {product.name} to your cart.")


@router.post("/cart/update")
def cart_update(
    request: Request,
    product_id: Annotated[int, Form()],
    quantity: Annotated[int, Form()],
) -> RedirectResponse:
    cart = checkout.set_quantity(dict(read_session(request).get("cart", {})), product_id, quantity)
    return redirect(request, "/cart", cart=cart)


@router.post("/cart/coupon")
def cart_coupon(request: Request, code: Annotated[str, Form()] = "") -> RedirectResponse:
    code = code.strip().upper()
    return redirect(request, "/cart", coupon=code, flash="Coupon applied." if code else None)


# ---------------------------------------------------------------- accounts


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, db: Db) -> HTMLResponse:
    return render(request, db, "register.html", error="", form={})


@router.post("/register", response_model=None)
def register(
    request: Request,
    db: Db,
    name: Annotated[str, Form()],
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
) -> Response:
    email = email.strip().lower()
    form = {"name": name, "email": email}
    error = ""
    if not name.strip():
        error = "Name is required."
    elif "@" not in email or "." not in email.split("@")[-1]:
        error = "Enter a valid email address."
    elif len(password) < 8:
        error = "Password must be at least 8 characters."
    elif db.scalar(select(User).where(User.email == email)):
        error = "An account with this email already exists."
    if error:
        return render(request, db, "register.html", status_code=400, error=error, form=form)
    user = User(email=email, name=name.strip(), password_hash=hash_password(password))
    db.add(user)
    db.commit()
    return redirect(request, "/", uid=user.id, flash=f"Welcome, {user.name}!")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Db) -> HTMLResponse:
    return render(request, db, "login.html", error="", email="")


@router.post("/login", response_model=None)
def login(
    request: Request,
    db: Db,
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
) -> Response:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None or not verify_password(password, user.password_hash):
        return render(
            request,
            db,
            "login.html",
            status_code=401,
            error="Invalid email or password.",
            email=email,
        )
    return redirect(request, "/admin" if user.is_admin else "/", uid=user.id, flash="Logged in.")


@router.post("/logout")
def logout(request: Request) -> RedirectResponse:
    response = RedirectResponse("/", status_code=303)
    write_session(request, response, {"flash": "You have been logged out."})
    return response


# ---------------------------------------------------------------- checkout and orders


@router.get("/checkout", response_model=None)
def checkout_page(request: Request, db: Db, settings: Config) -> Response:
    user = current_user(request, db)
    if user is None:
        return redirect(request, "/login", flash="Please log in to check out.")
    ctx = _bill(db, settings, read_session(request))
    if not ctx["lines"]:
        return redirect(request, "/cart", flash="Your cart is empty.")
    return render(request, db, "checkout.html", error="", form={"name": user.name}, **ctx)


@router.post("/checkout", response_model=None)
def checkout_submit(
    request: Request,
    db: Db,
    settings: Config,
    name: Annotated[str, Form()],
    address: Annotated[str, Form()],
    city: Annotated[str, Form()],
    postcode: Annotated[str, Form()],
    card_number: Annotated[str, Form()],
) -> Response:
    user = current_user(request, db)
    if user is None:
        return redirect(request, "/login", flash="Please log in to check out.")
    session = read_session(request)
    form = {"name": name, "address": address, "city": city, "postcode": postcode}
    try:
        order = checkout.place_order(
            db,
            settings,
            user=user,
            cart=session.get("cart", {}),
            coupon_code=session.get("coupon") or None,
            shipping=checkout.Shipping(name, address, city, postcode),
            card_number=card_number,
        )
    except (checkout.CheckoutError, pricing.CouponError) as exc:
        ctx = _bill(db, settings, session)
        return render(
            request, db, "checkout.html", status_code=400, error=str(exc), form=form, **ctx
        )
    return redirect(
        request, f"/orders/{order.id}", cart={}, coupon="", flash="Thank you! Your order is placed."
    )


@router.get("/orders", response_model=None)
def orders_page(request: Request, db: Db) -> Response:
    user = current_user(request, db)
    if user is None:
        return redirect(request, "/login", flash="Please log in to see your orders.")
    orders = list(
        db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.id.desc()))
    )
    return render(request, db, "orders.html", orders=orders)


@router.get("/orders/{order_id}", response_model=None)
def order_detail(request: Request, order_id: int, db: Db) -> Response:
    user = current_user(request, db)
    if user is None:
        return redirect(request, "/login", flash="Please log in to see your orders.")
    order = db.get(Order, order_id)
    if order is None or (order.user_id != user.id and not user.is_admin):
        return render(request, db, "message.html", status_code=404, title="Order not found")
    return render(request, db, "order.html", order=order)
