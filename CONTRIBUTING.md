# Contributing

1. `make install`, then create a branch.
2. Keep business rules in `src/shopfront/services/` (no web code there) and routes thin.
3. Money is always integer cents. Never use floats for prices.
4. Add a test with every change: a unit test for rules, an API test for behaviour, an e2e test for a user journey.
5. `make check` and `make e2e` must pass. Code is formatted with `ruff format`, typed (mypy strict) and linted with `ruff`.
6. A new switchable defect needs an entry in `bugs.CATALOG`, a test in `tests/test_bugs.py` proving it is visible, and a row in the README.
7. Keep the app correct by default. Defects are only active when named in `SHOPFRONT_BUGS`.
