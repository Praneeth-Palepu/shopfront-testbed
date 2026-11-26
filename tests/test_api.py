"""API tests through the in-process test client."""

from __future__ import annotations

from fastapi.testclient import TestClient

from shopfront.seed import SHOPPER_EMAIL, SHOPPER_PASSWORD

SHIPPING = {"name": "Sam", "address": "1 Test Street", "city": "Testville", "postcode": "12345"}


def _first_id(client: TestClient, query: str) -> int:
    items = client.get("/api/v1/products", params={"q": query}).json()["items"]
    return int(items[0]["id"])


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_product_list_paging(client: TestClient) -> None:
    first = client.get("/api/v1/products").json()
    assert first["total"] == 16 and first["pages"] == 2 and len(first["items"]) == 8
    second = client.get("/api/v1/products", params={"page": 2}).json()
    assert {p["id"] for p in first["items"]}.isdisjoint(p["id"] for p in second["items"])


def test_search_is_case_insensitive(client: TestClient) -> None:
    items = client.get("/api/v1/products", params={"q": "KEYBOARD"}).json()["items"]
    assert [p["sku"] for p in items] == ["EL-002"]


def test_category_filter_and_price_sort(client: TestClient) -> None:
    data = client.get("/api/v1/products", params={"category": "Books", "sort": "price_asc"}).json()
    prices = [p["price_cents"] for p in data["items"]]
    assert prices == sorted(prices) and len(prices) == 4


def test_unknown_product_is_404(client: TestClient) -> None:
    assert client.get("/api/v1/products/9999").status_code == 404


def test_quote_with_coupon(client: TestClient) -> None:
    pid = _first_id(client, "monitor")
    body = {"items": [{"product_id": pid, "quantity": 1}], "coupon": "SAVE10"}
    quote = client.post("/api/v1/cart/quote", json=body).json()
    assert quote["subtotal_cents"] == 21999
    assert quote["discount_cents"] == 2200
    assert quote["shipping_cents"] == 0


def test_quote_rejects_expired_coupon(client: TestClient) -> None:
    pid = _first_id(client, "mug")
    body = {"items": [{"product_id": pid, "quantity": 1}], "coupon": "EXPIRED"}
    response = client.post("/api/v1/cart/quote", json=body)
    assert response.status_code == 422 and "not valid" in response.json()["detail"]


def test_quantity_limits_are_validated(client: TestClient) -> None:
    pid = _first_id(client, "mug")
    body = {"items": [{"product_id": pid, "quantity": 11}]}
    assert client.post("/api/v1/cart/quote", json=body).status_code == 422


def test_order_requires_login(client: TestClient) -> None:
    pid = _first_id(client, "mug")
    body = {
        "items": [{"product_id": pid, "quantity": 1}],
        "shipping": SHIPPING,
        "card_number": "4242424242424242",
    }
    assert client.post("/api/v1/orders", json=body).status_code == 401


def test_order_flow_reduces_stock(shopper: TestClient) -> None:
    pid = _first_id(shopper, "hoodie")
    before = shopper.get(f"/api/v1/products/{pid}").json()["stock"]
    body = {
        "items": [{"product_id": pid, "quantity": 2}],
        "shipping": SHIPPING,
        "card_number": "4242 4242 4242 4242",
    }
    response = shopper.post("/api/v1/orders", json=body)
    assert response.status_code == 201
    assert shopper.get(f"/api/v1/products/{pid}").json()["stock"] == before - 2
    assert len(shopper.get("/api/v1/orders").json()) == 1


def test_declined_card_does_not_create_order(shopper: TestClient) -> None:
    pid = _first_id(shopper, "mug")
    body = {
        "items": [{"product_id": pid, "quantity": 1}],
        "shipping": SHIPPING,
        "card_number": "4000000000000002",
    }
    response = shopper.post("/api/v1/orders", json=body)
    assert response.status_code == 422 and "declined" in response.json()["detail"]
    assert shopper.get("/api/v1/orders").json() == []


def test_cannot_order_more_than_stock(shopper: TestClient) -> None:
    pid = _first_id(shopper, "ergonomic")
    body = {
        "items": [{"product_id": pid, "quantity": 5}],
        "shipping": SHIPPING,
        "card_number": "4242424242424242",
    }
    response = shopper.post("/api/v1/orders", json=body)
    assert response.status_code == 422 and "left in stock" in response.json()["detail"]


def test_api_login_rejects_bad_password(client: TestClient) -> None:
    response = client.post("/api/v1/auth/login", json={"email": SHOPPER_EMAIL, "password": "x"})
    assert response.status_code == 401
    ok = client.post(
        "/api/v1/auth/login", json={"email": SHOPPER_EMAIL, "password": SHOPPER_PASSWORD}
    )
    assert ok.status_code == 200 and ok.json()["is_admin"] is False


def test_reset_is_hidden_outside_test_mode(make_client) -> None:  # type: ignore[no-untyped-def]
    assert make_client(test_mode=False).post("/api/v1/test/reset").status_code == 404


def test_reset_restores_seed_data(shopper: TestClient) -> None:
    pid = _first_id(shopper, "mug")
    body = {
        "items": [{"product_id": pid, "quantity": 1}],
        "shipping": SHIPPING,
        "card_number": "4242424242424242",
    }
    shopper.post("/api/v1/orders", json=body)
    assert shopper.post("/api/v1/test/reset").json() == {"status": "reset"}
    assert shopper.get(f"/api/v1/products/{pid}").json()["stock"] == 60
