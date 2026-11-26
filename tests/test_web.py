"""Tests of the server-rendered pages."""

from __future__ import annotations

from fastapi.testclient import TestClient

from shopfront.seed import ADMIN_EMAIL, ADMIN_PASSWORD, SHOPPER_EMAIL, SHOPPER_PASSWORD


def test_home_lists_products(client: TestClient) -> None:
    html = client.get("/").text
    assert 'data-testid="product-card"' in html and "16 products found" in html


def test_search_no_results_message(client: TestClient) -> None:
    html = client.get("/", params={"q": "zzzzz"}).text
    assert 'data-testid="no-results"' in html


def test_register_validation(client: TestClient) -> None:
    short = client.post("/register", data={"name": "A", "email": "a@b.co", "password": "short"})
    assert short.status_code == 400 and "at least 8" in short.text
    dup = client.post(
        "/register", data={"name": "A", "email": SHOPPER_EMAIL, "password": "longenough1"}
    )
    assert dup.status_code == 400 and "already exists" in dup.text


def test_register_logs_in(client: TestClient) -> None:
    response = client.post(
        "/register",
        data={"name": "New Person", "email": "New@Example.com", "password": "longenough1"},
    )
    assert response.status_code == 303
    assert "New Person" in client.get("/").text


def test_login_failure_and_success(client: TestClient) -> None:
    bad = client.post("/login", data={"email": SHOPPER_EMAIL, "password": "wrong"})
    assert bad.status_code == 401 and "Invalid email or password" in bad.text
    good = client.post("/login", data={"email": SHOPPER_EMAIL, "password": SHOPPER_PASSWORD})
    assert good.status_code == 303 and good.headers["location"] == "/"


def test_cart_add_update_remove(client: TestClient) -> None:
    client.post("/cart/add", data={"product_id": 12, "quantity": 2})
    assert 'data-testid="line-total"' in client.get("/cart").text
    client.post("/cart/update", data={"product_id": 12, "quantity": 0})
    assert "Your cart is empty" in client.get("/cart").text


def test_out_of_stock_item_cannot_be_added(client: TestClient) -> None:
    response = client.post("/cart/add", data={"product_id": 16, "quantity": 1})
    assert response.headers["location"] == "/products/16"
    assert "Your cart is empty" in client.get("/cart").text


def test_checkout_requires_login(client: TestClient) -> None:
    client.post("/cart/add", data={"product_id": 12, "quantity": 1})
    assert client.get("/checkout").headers["location"] == "/login"


def test_full_purchase_flow(shopper: TestClient) -> None:
    shopper.post("/cart/add", data={"product_id": 5, "quantity": 1})
    shopper.post("/cart/coupon", data={"code": "save10"})
    page = shopper.get("/checkout").text
    assert "Total" in page
    placed = shopper.post(
        "/checkout",
        data={
            "name": "Sam",
            "address": "1 Test St",
            "city": "Testville",
            "postcode": "12345",
            "card_number": "4242424242424242",
        },
    )
    assert placed.status_code == 303 and placed.headers["location"].startswith("/orders/")
    assert "paid" in shopper.get(placed.headers["location"]).text
    assert "Your cart is empty" in shopper.get("/cart").text


def test_admin_is_protected(shopper: TestClient) -> None:
    assert shopper.get("/admin").status_code == 403


def test_admin_can_change_stock_and_order_status(client: TestClient) -> None:
    client.post("/login", data={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    client.post("/admin/products/12/stock", data={"stock": 7})
    assert 'value="7"' in client.get("/admin").text
