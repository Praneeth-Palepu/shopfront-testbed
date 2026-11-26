"""Page objects: one small class per page, so tests read like the user story."""

from __future__ import annotations

from playwright.sync_api import Page, expect


class Shop:
    def __init__(self, page: Page, base_url: str) -> None:
        self.page = page
        self.base_url = base_url

    def open(self, path: str = "/") -> Shop:
        self.page.goto(f"{self.base_url}{path}")
        return self

    def tid(self, name: str):  # noqa: ANN201  (a Playwright Locator)
        return self.page.get_by_test_id(name)

    # ------------------------------------------------------------ actions
    def search(self, text: str) -> None:
        self.tid("search-input").fill(text)
        self.tid("search-button").click()

    def open_product(self, name: str) -> None:
        self.page.get_by_role("link", name=name).first.click()

    def add_to_cart(self, quantity: int = 1) -> None:
        self.tid("quantity-input").fill(str(quantity))
        self.tid("add-to-cart").click()

    def apply_coupon(self, code: str) -> None:
        self.tid("coupon-input").fill(code)
        self.tid("coupon-apply").click()

    def log_in(self, email: str, password: str) -> None:
        self.open("/login")
        self.tid("login-email").fill(email)
        self.tid("login-password").fill(password)
        self.tid("login-submit").click()

    def fill_checkout(self, card: str = "4242424242424242") -> None:
        self.tid("ship-name").fill("Sam Shopper")
        self.tid("ship-address").fill("1 Test Street")
        self.tid("ship-city").fill("Testville")
        self.tid("ship-postcode").fill("12345")
        self.tid("card-number").fill(card)
        self.tid("place-order").click()

    # ---------------------------------------------------------- assertions
    def expect_flash(self, text: str) -> None:
        expect(self.tid("flash")).to_contain_text(text)

    def expect_total(self, text: str) -> None:
        expect(self.tid("bill-total")).to_have_text(text)
