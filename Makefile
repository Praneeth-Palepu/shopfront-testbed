.PHONY: install run test e2e lint format typecheck check docker

install:            ## install the app with the development tools
	python -m venv .venv && .venv/bin/pip install -e ".[dev]" && .venv/bin/playwright install chromium

run:                ## start the app on http://127.0.0.1:8000
	SHOPFRONT_TEST_MODE=1 .venv/bin/uvicorn shopfront.main:app --reload

test:               ## unit and API tests
	.venv/bin/pytest

e2e:                ## browser tests (starts its own server)
	.venv/bin/pytest e2e

lint:
	.venv/bin/ruff check . && .venv/bin/ruff format --check .

format:
	.venv/bin/ruff format . && .venv/bin/ruff check . --fix

typecheck:
	.venv/bin/mypy

check: lint typecheck test   ## everything the CI runs except the browser tests

docker:
	docker compose up --build
