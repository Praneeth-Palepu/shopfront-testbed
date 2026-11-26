"""Known starting data. The same rows are created every time (used by /reset and tests)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from shopfront.db import Base
from shopfront.models import Coupon, Product, User
from shopfront.security import hash_password

ADMIN_EMAIL = "admin@shopfront.test"
ADMIN_PASSWORD = "Admin#12345"
SHOPPER_EMAIL = "shopper@shopfront.test"
SHOPPER_PASSWORD = "Shopper#12345"

# sku, name, category, price in cents, stock, description
_PRODUCTS: list[tuple[str, str, str, int, int, str]] = [
    ("BK-001", "Clean Code", "Books", 3499, 25, "A handbook of agile software craftsmanship."),
    ("BK-002", "The Pragmatic Programmer", "Books", 4299, 18, "Your journey to mastery."),
    ("BK-003", "Test Driven Development", "Books", 3199, 12, "By example, from red to green."),
    ("BK-004", "Refactoring", "Books", 4599, 9, "Improving the design of existing code."),
    (
        "EL-001",
        "Wireless Mouse",
        "Electronics",
        1899,
        40,
        "Quiet-click mouse with 12 month battery.",
    ),
    (
        "EL-002",
        "Mechanical Keyboard",
        "Electronics",
        8999,
        15,
        "Hot-swappable switches, full size.",
    ),
    ("EL-003", "USB-C Hub", "Electronics", 4599, 30, "Seven ports, HDMI and card reader."),
    ("EL-004", "27 inch Monitor", "Electronics", 21999, 6, "QHD IPS panel, 75 Hz."),
    ("EL-005", "Webcam HD", "Electronics", 5999, 20, "1080p with a privacy shutter."),
    ("HM-001", "Desk Lamp", "Home", 2799, 22, "Dimmable LED with a USB charging port."),
    ("HM-002", "Ergonomic Chair", "Home", 24999, 4, "Adjustable lumbar support and armrests."),
    ("HM-003", "Notebook A5", "Home", 899, 100, "Dotted pages, 160 pages, lay-flat."),
    ("HM-004", "Coffee Mug", "Home", 1299, 60, "Ceramic, 350 ml, dishwasher safe."),
    ("AP-001", "QA Hoodie", "Apparel", 5499, 35, "Soft cotton hoodie, unisex fit."),
    ("AP-002", "Bug Hunter T-Shirt", "Apparel", 2199, 50, "100% organic cotton."),
    ("AP-003", "Test Pass Cap", "Apparel", 1599, 0, "Out of stock, back soon."),
]

_COUPONS = [
    Coupon(code="SAVE10", percent_off=10, min_spend_cents=0),
    Coupon(code="FIVEOFF", amount_off_cents=500, min_spend_cents=2000),
    Coupon(code="BIG25", percent_off=25, min_spend_cents=10000),
    Coupon(code="EXPIRED", percent_off=50, active=False),
]


def reset_database(session: Session) -> None:
    """Drop every table, recreate it and load the seed data."""
    engine = session.get_bind()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session.add_all(
        [
            User(
                email=ADMIN_EMAIL,
                name="Admin",
                password_hash=hash_password(ADMIN_PASSWORD),
                is_admin=True,
            ),
            User(
                email=SHOPPER_EMAIL,
                name="Sam Shopper",
                password_hash=hash_password(SHOPPER_PASSWORD),
            ),
        ]
    )
    session.add_all(
        Product(
            sku=sku,
            name=name,
            category=category,
            price_cents=price,
            stock=stock,
            description=description,
        )
        for sku, name, category, price, stock, description in _PRODUCTS
    )
    session.add_all(
        Coupon(
            code=c.code,
            percent_off=c.percent_off,
            amount_off_cents=c.amount_off_cents,
            min_spend_cents=c.min_spend_cents,
            active=c.active,
        )
        for c in _COUPONS
    )
    session.commit()
