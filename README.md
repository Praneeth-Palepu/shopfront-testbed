# Shopfront Testbed

A small but realistic e-commerce application, built as a **target for test automation**. It has the
features real shops have (search, cart, coupons, checkout, accounts, an admin area), a documented API,
stable test hooks, and **switchable defects** so you can check whether a test suite really catches bugs.

A hosted practice instance runs at https://softwaretesting.onlinemachinelearning.com (test mode on; data is reset by test runs, so do not rely on it).

No real payments or emails exist. Do not put real personal data into it.

## Features

| Area | What you can do |
| --- | --- |
| Catalog | search, category filter, sorting, paging (8 per page), product pages, stock |
| Cart | add, change quantity (max 10 per line), remove, coupon codes |
| Accounts | register, log in, log out, order history |
| Checkout | shipping address, fake card payment, stock reduced, order confirmation |
| Admin | change stock, create products, move orders through paid, shipped, delivered, cancelled |
| API | JSON API under `/api/v1` with interactive docs at `/docs` |

Business rules (tax, shipping, coupons) are written down in [docs/BUSINESS_RULES.md](docs/BUSINESS_RULES.md).

## Quick start

```bash
make install        # virtualenv, dependencies, Chromium for Playwright
make run            # http://127.0.0.1:8000  (test mode on)
```

Or with Docker: `docker compose up --build`.

Seeded accounts (reset on every `POST /api/v1/test/reset`):

| Role | Email | Password |
| --- | --- | --- |
| Shopper | `shopper@shopfront.test` | `Shopper#12345` |
| Admin | `admin@shopfront.test` | `Admin#12345` |

Test cards: `4242 4242 4242 4242` pays, `4000 0000 0000 0002` is declined.
Coupons: `SAVE10` (10%), `FIVEOFF` ($5 off, $20 minimum), `BIG25` (25%, $100 minimum), `EXPIRED` (inactive).

## Testing the testbed

```bash
make check          # ruff, mypy (strict), unit and API tests
make e2e            # Playwright browser tests (starts its own server)
```

The same suites run in GitHub Actions on every push.

## Using it as a target for your own tests

* Every interactive element has a stable `data-testid` (see the templates).
* `POST /api/v1/test/reset` restores the seed data (only when `SHOPFRONT_TEST_MODE=1`).
* `SHOPFRONT_E2E_URL=https://your-instance make e2e` runs the browser suite against a hosted copy.
* Switch defects on with `SHOPFRONT_BUGS`, for example `SHOPFRONT_BUGS=coupon_after_tax,slow_search`.
  `GET /api/v1/bugs` lists them and shows which are active.

| Defect | Effect |
| --- | --- |
| `coupon_after_tax` | tax is calculated before the discount |
| `slow_search` | search takes about two seconds |
| `oversell` | checkout ignores stock, stock goes negative |
| `sort_price_desc` | "price, high to low" sorts low to high |
| `free_shipping_off_by_one` | free shipping starts above, not at, the threshold |

## Project layout

```
src/shopfront/   application (routes/ web, admin and API; services/ business rules; models.py; bugs.py)
tests/           unit, API and defect tests (fast, in memory)
e2e/             Playwright tests with page objects
docs/            architecture and business rules
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `SHOPFRONT_DATABASE_URL` | `sqlite:///./shopfront.db` | SQLAlchemy URL |
| `SHOPFRONT_SECRET_KEY` | dev value | signs the session cookie, **change it when hosting** |
| `SHOPFRONT_TEST_MODE` | `0` | `1` enables `/api/v1/test/reset` |
| `SHOPFRONT_BUGS` | empty | comma separated defects to switch on |

## License

MIT, see [LICENSE](LICENSE).
