"""Cart handling and placing orders."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from shopfront.bugs import is_on
from shopfront.config import Settings
from shopfront.models import Coupon, Order, OrderItem, Product, User
from shopfront.services import pricing

MAX_QTY_PER_LINE = 10
#: card numbers the fake payment step understands
CARD_OK = "4242424242424242"
CARD_DECLINED = "4000000000000002"


class CheckoutError(ValueError):
    """The order cannot be placed; the message is safe to show to the shopper."""


@dataclass(frozen=True)
class CartLine:
    product: Product
    quantity: int

    @property
    def line_total_cents(self) -> int:
        return self.product.price_cents * self.quantity


@dataclass(frozen=True)
class Shipping:
    name: str
    address: str
    city: str
    postcode: str


def load_lines(session: Session, cart: dict[str, int]) -> list[CartLine]:
    """Turn the cookie cart ({product id: quantity}) into lines, dropping stale products."""
    lines: list[CartLine] = []
    for raw_id, qty in cart.items():
        product = session.get(Product, int(raw_id))
        if product is None or not product.active or qty <= 0:
            continue
        lines.append(CartLine(product, min(qty, MAX_QTY_PER_LINE)))
    return sorted(lines, key=lambda line: line.product.name)


def set_quantity(cart: dict[str, int], product_id: int, quantity: int) -> dict[str, int]:
    """Return a new cart with the quantity set; 0 or less removes the line."""
    new_cart = dict(cart)
    if quantity <= 0:
        new_cart.pop(str(product_id), None)
    else:
        new_cart[str(product_id)] = min(quantity, MAX_QTY_PER_LINE)
    return new_cart


def find_coupon(session: Session, code: str) -> pricing.CouponTerms:
    coupon = session.scalar(select(Coupon).where(Coupon.code == code.strip().upper()))
    if coupon is None or not coupon.active:
        raise pricing.CouponError(f"Coupon {code.strip().upper() or '(empty)'} is not valid.")
    return pricing.CouponTerms(
        coupon.code, coupon.percent_off, coupon.amount_off_cents, coupon.min_spend_cents
    )


def subtotal(lines: list[CartLine]) -> int:
    return sum(line.line_total_cents for line in lines)


def _validate_shipping(shipping: Shipping) -> None:
    if not all(v.strip() for v in (shipping.name, shipping.address, shipping.city)):
        raise CheckoutError("Name, address and city are required.")
    if not (3 <= len(shipping.postcode.strip()) <= 10):
        raise CheckoutError("Enter a valid postcode.")


def _charge(card_number: str) -> None:
    digits = card_number.replace(" ", "")
    if digits == CARD_DECLINED:
        raise CheckoutError("Your card was declined.")
    if digits != CARD_OK:
        raise CheckoutError("Enter a valid card number.")


def place_order(
    session: Session,
    settings: Settings,
    *,
    user: User,
    cart: dict[str, int],
    coupon_code: str | None,
    shipping: Shipping,
    card_number: str,
) -> Order:
    """Validate, charge and store an order, and take the stock out of the shelves."""
    lines = load_lines(session, cart)
    if not lines:
        raise CheckoutError("Your cart is empty.")
    _validate_shipping(shipping)

    if not is_on(settings, "oversell"):
        for line in lines:
            if line.quantity > line.product.stock:
                raise CheckoutError(
                    f"Only {line.product.stock} of {line.product.name} left in stock."
                )

    terms = find_coupon(session, coupon_code) if coupon_code else None
    bill = pricing.quote(subtotal(lines), terms, settings)
    _charge(card_number)

    order = Order(
        user_id=user.id,
        status="paid",
        subtotal_cents=bill.subtotal_cents,
        discount_cents=bill.discount_cents,
        shipping_cents=bill.shipping_cents,
        tax_cents=bill.tax_cents,
        total_cents=bill.total_cents,
        coupon_code=terms.code if terms else None,
        ship_name=shipping.name.strip(),
        ship_address=shipping.address.strip(),
        ship_city=shipping.city.strip(),
        ship_postcode=shipping.postcode.strip(),
    )
    for line in lines:
        order.items.append(
            OrderItem(
                product_id=line.product.id,
                product_name=line.product.name,
                unit_price_cents=line.product.price_cents,
                quantity=line.quantity,
            )
        )
        line.product.stock -= line.quantity
    session.add(order)
    session.commit()
    return order
