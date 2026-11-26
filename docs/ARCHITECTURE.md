# Architecture

```
browser / API client
        |
  FastAPI routes ------ routes/web.py    server-rendered shopper pages (Jinja templates)
        |                routes/admin.py  admin pages (admin users only)
        |                routes/api.py    JSON API under /api/v1
        v
  services/            pricing.py   tax, shipping and coupon rules (pure functions)
                       catalog.py   search, filter, sort, paging
                       checkout.py  cart lines, validation, fake payment, order creation
        v
  SQLAlchemy models (models.py) --> SQLite by default
```

* **Session**: a signed cookie holds the user id, the cart (`{product id: quantity}`), the applied coupon
  code and a one-time flash message. There are no server-side sessions.
* **Money**: integer cents everywhere; formatted only in templates.
* **Defects**: `bugs.py` lists the switchable defects. Code asks `is_on(settings, name)` at the exact
  place where the defect would live, so the correct path stays easy to read.
* **Seed data**: `seed.py` rebuilds the database; it runs on first start and on `/api/v1/test/reset`.
* **App factory**: `create_app(settings)` builds an isolated app; tests use an in-memory database per test.
