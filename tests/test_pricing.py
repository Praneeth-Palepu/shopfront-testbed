"""Unit tests for the price rules; no web layer involved."""

from __future__ import annotations

import pytest

from shopfront.config import Settings
from shopfront.services import pricing
from shopfront.services.pricing import CouponError, CouponTerms, quote

PLAIN = Settings()


def test_no_coupon_small_cart_pays_shipping_and_tax() -> None:
    bill = quote(2000, None, PLAIN)
    assert bill.shipping_cents == 500
    assert bill.tax_cents == 200  # 8% of 2500
    assert bill.total_cents == 2700


def test_free_shipping_at_threshold() -> None:
    assert quote(5000, None, PLAIN).shipping_cents == 0
    assert quote(4999, None, PLAIN).shipping_cents == 500


def test_percent_coupon_applies_before_tax() -> None:
    bill = quote(10000, CouponTerms("SAVE10", percent_off=10), PLAIN)
    assert bill.discount_cents == 1000
    assert bill.tax_cents == 720  # 8% of 9000
    assert bill.total_cents == 9720


def test_fixed_coupon_never_exceeds_subtotal() -> None:
    bill = quote(300, CouponTerms("BIG", amount_off_cents=500), PLAIN)
    assert bill.discount_cents == 300


def test_minimum_spend_is_enforced() -> None:
    with pytest.raises(CouponError, match="minimum spend"):
        quote(1000, CouponTerms("FIVEOFF", amount_off_cents=500, min_spend_cents=2000), PLAIN)


def test_discount_can_remove_free_shipping() -> None:
    bill = quote(5000, CouponTerms("SAVE10", percent_off=10), PLAIN)
    assert bill.shipping_cents == 500


@pytest.mark.parametrize(
    ("cents", "text"),
    [(0, "$0.00"), (5, "$0.05"), (1999, "$19.99"), (123456, "$1,234.56"), (-250, "-$2.50")],
)
def test_format_money(cents: int, text: str) -> None:
    assert pricing.format_money(cents) == text


def test_negative_subtotal_is_rejected() -> None:
    with pytest.raises(ValueError, match="negative"):
        quote(-1, None, PLAIN)
