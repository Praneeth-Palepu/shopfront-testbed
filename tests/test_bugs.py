"""Each switchable defect must be visible to a test, otherwise it is not a useful defect."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from shopfront import bugs

from .conftest import ClientFactory


def _id(client: TestClient, query: str) -> int:
    return int(client.get("/api/v1/products", params={"q": query}).json()["items"][0]["id"])


def test_catalog_lists_every_defect_and_reports_active_ones(make_client: ClientFactory) -> None:
    client = make_client(bugs=frozenset({"slow_search"}))
    data = client.get("/api/v1/bugs").json()
    assert set(data["catalog"]) == set(bugs.CATALOG)
    assert data["active"] == ["slow_search"]


def test_unknown_bug_name_is_rejected() -> None:
    from shopfront.config import Settings

    with pytest.raises(KeyError):
        bugs.is_on(Settings(), "nope")


def test_coupon_after_tax_changes_the_total(make_client: ClientFactory) -> None:
    body = {"items": [{"product_id": 8, "quantity": 1}], "coupon": "SAVE10"}
    good = make_client().post("/api/v1/cart/quote", json=body).json()
    bad = make_client(bugs=frozenset({"coupon_after_tax"})).post("/api/v1/cart/quote", json=body)
    assert bad.json()["tax_cents"] != good["tax_cents"]


def test_slow_search_is_slow(make_client: ClientFactory) -> None:
    client = make_client(bugs=frozenset({"slow_search"}))
    start = time.perf_counter()
    client.get("/api/v1/products", params={"q": "mug"})
    assert time.perf_counter() - start >= 2


def test_oversell_allows_negative_stock(make_client: ClientFactory) -> None:
    client = make_client(bugs=frozenset({"oversell"}))
    client.post("/login", data={"email": "shopper@shopfront.test", "password": "Shopper#12345"})
    chair = _id(client, "ergonomic")
    body = {
        "items": [{"product_id": chair, "quantity": 5}],
        "shipping": {"name": "S", "address": "1 St", "city": "T", "postcode": "12345"},
        "card_number": "4242424242424242",
    }
    assert client.post("/api/v1/orders", json=body).status_code == 201
    assert client.get(f"/api/v1/products/{chair}").json()["stock"] < 0


def test_sort_price_desc_is_wrong_with_the_defect(make_client: ClientFactory) -> None:
    client = make_client(bugs=frozenset({"sort_price_desc"}))
    items = client.get("/api/v1/products", params={"sort": "price_desc"}).json()["items"]
    prices = [p["price_cents"] for p in items]
    assert prices == sorted(prices)  # ascending, i.e. wrong for "high to low"


def test_free_shipping_boundary_defect() -> None:
    from shopfront.config import Settings
    from shopfront.services.pricing import quote

    assert quote(5000, None, Settings()).shipping_cents == 0
    buggy = Settings(bugs=frozenset({"free_shipping_off_by_one"}))
    assert quote(5000, None, buggy).shipping_cents == 500
