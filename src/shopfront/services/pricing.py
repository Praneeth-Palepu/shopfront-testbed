"""Price calculation: subtotal, coupon, shipping and tax.

Rules (documented in docs/BUSINESS_RULES.md):
* Coupon: either a percentage or a fixed amount off the subtotal; it needs a minimum spend
  and can never make the subtotal negative.
* Shipping: a flat 5.00, free when the subtotal after discount is 50.00 or more.
* Tax: 8% of (subtotal - discount + shipping), rounded half up to the cent.
"""

from __future__ import annotations

from dataclasses import dataclass

from shopfront.bugs import is_on
from shopfront.config import Settings

TAX_RATE_PERCENT = 8
FLAT_SHIPPING_CENTS = 500
FREE_SHIPPING_THRESHOLD_CENTS = 5000


class CouponError(ValueError):
    """The coupon cannot be applied; the message is safe to show to the shopper."""


@dataclass(frozen=True)
class CouponTerms:
    code: str
    percent_off: int = 0
    amount_off_cents: int = 0
    min_spend_cents: int = 0


@dataclass(frozen=True)
class Quote:
    subtotal_cents: int
    discount_cents: int
    shipping_cents: int
    tax_cents: int
    total_cents: int


def _percent_of(amount_cents: int, percent: int) -> int:
    """Percentage of an amount, rounded half up, using integers only."""
    return (amount_cents * percent + 50) // 100


def discount_for(subtotal_cents: int, coupon: CouponTerms | None) -> int:
    """Discount in cents for a coupon, or 0 without one."""
    if coupon is None:
        return 0
    if subtotal_cents < coupon.min_spend_cents:
        raise CouponError(
            f"Coupon {coupon.code} needs a minimum spend of {coupon.min_spend_cents / 100:.2f}."
        )
    discount = _percent_of(subtotal_cents, coupon.percent_off) + coupon.amount_off_cents
    return min(discount, subtotal_cents)


def quote(subtotal_cents: int, coupon: CouponTerms | None, settings: Settings) -> Quote:
    """Work out every line of the bill for a cart subtotal."""
    if subtotal_cents < 0:
        raise ValueError("subtotal cannot be negative")
    discount = discount_for(subtotal_cents, coupon)
    after_discount = subtotal_cents - discount

    if is_on(settings, "free_shipping_off_by_one"):
        free = after_discount > FREE_SHIPPING_THRESHOLD_CENTS
    else:
        free = after_discount >= FREE_SHIPPING_THRESHOLD_CENTS
    shipping = 0 if (free or subtotal_cents == 0) else FLAT_SHIPPING_CENTS

    if is_on(settings, "coupon_after_tax"):
        taxable = subtotal_cents + shipping  # defect: ignores the discount
        tax = _percent_of(taxable, TAX_RATE_PERCENT)
        total = taxable + tax - discount
    else:
        taxable = after_discount + shipping
        tax = _percent_of(taxable, TAX_RATE_PERCENT)
        total = taxable + tax
    return Quote(subtotal_cents, discount, shipping, tax, total)


def format_money(cents: int) -> str:
    """Format cents as a dollar string, e.g. 1999 -> '$19.99'."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}${cents // 100:,}.{cents % 100:02d}"
