"""Browser tests of the main shopper journeys."""

from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from e2e.pages import Shop

SHOPPER = ("shopper@shopfront.test", "Shopper#12345")


@pytest.fixture
def shop(page: Page, base_url: str) -> Shop:
    return Shop(page, base_url).open()


def test_search_narrows_the_list(shop: Shop) -> None:
    shop.search("keyboard")
    expect(shop.tid("product-card")).to_have_count(1)
    expect(shop.tid("product-name")).to_have_text("Mechanical Keyboard")


def test_search_with_no_match_shows_message(shop: Shop) -> None:
    shop.search("no-such-thing")
    expect(shop.tid("no-results")).to_be_visible()


def test_sort_by_price_low_to_high(shop: Shop) -> None:
    shop.page.goto(f"{shop.base_url}/?category=Books&sort=price_asc")
    prices = [t.replace("$", "") for t in shop.tid("product-price").all_inner_texts()]
    assert [float(p) for p in prices] == sorted(float(p) for p in prices)


def test_guest_is_sent_to_login_at_checkout(shop: Shop) -> None:
    shop.open("/products/12")
    shop.add_to_cart()
    shop.tid("go-to-checkout").click()
    expect(shop.page).to_have_url(f"{shop.base_url}/login")


def test_purchase_with_coupon(shop: Shop) -> None:
    shop.log_in(*SHOPPER)
    shop.open("/products/8")  # 27 inch monitor, 219.99
    shop.add_to_cart()
    shop.apply_coupon("SAVE10")
    shop.expect_total("$213.83")  # (219.99 - 22.00) x 1.08, free shipping
    shop.tid("go-to-checkout").click()
    shop.fill_checkout()
    expect(shop.tid("order-heading")).to_be_visible()
    expect(shop.tid("order-status")).to_have_text("paid")
    shop.expect_total("$213.83")


def test_declined_card_shows_error_and_keeps_cart(shop: Shop) -> None:
    shop.log_in(*SHOPPER)
    shop.open("/products/12")
    shop.add_to_cart()
    shop.tid("go-to-checkout").click()
    shop.fill_checkout(card="4000000000000002")
    expect(shop.tid("form-error")).to_contain_text("declined")
    expect(shop.tid("cart-count")).to_have_text("1")


def test_invalid_coupon_is_reported(shop: Shop) -> None:
    shop.open("/products/12")
    shop.add_to_cart()
    shop.apply_coupon("NOPE")
    expect(shop.tid("coupon-error")).to_contain_text("not valid")


def test_register_then_see_name_in_header(shop: Shop) -> None:
    shop.open("/register")
    shop.tid("register-name").fill("Robin Tester")
    shop.tid("register-email").fill("robin@example.com")
    shop.tid("register-password").fill("longenough1")
    shop.tid("register-submit").click()
    expect(shop.tid("nav-user")).to_have_text("Robin Tester")


def test_admin_updates_order_status(shop: Shop) -> None:
    shop.log_in(*SHOPPER)
    shop.open("/products/12")
    shop.add_to_cart()
    shop.tid("go-to-checkout").click()
    shop.fill_checkout()
    shop.tid("nav-logout").click()
    shop.log_in("admin@shopfront.test", "Admin#12345")
    shop.page.get_by_label("Status for order 1").select_option("shipped")
    shop.tid("admin-order-save").first.click()
    expect(shop.tid("admin-order-status").first).to_have_text("shipped")
