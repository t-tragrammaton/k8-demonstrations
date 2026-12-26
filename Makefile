PYTHON ?= python3
VENV ?= .venv
BIN := $(VENV)/bin
export PYTHONPATH := app/common/src:app/api/src:app/worker/src

.PHONY: venv install lint format test test-unit test-integration migrate compose-up compose-down compose-logs images

venv:
	$(PYTHON) -m venv $(VENV)

install: venv
	$(BIN)/pip install --upgrade pip==24.3.1
	$(BIN)/pip install -r app/requirements-dev.txt

lint:
	$(BIN)/ruff check app
	$(BIN)/ruff format --check app

format:
	$(BIN)/ruff check --fix app
	$(BIN)/ruff format app

migrate:
	cd app && ../$(BIN)/alembic upgrade head

test-unit:
	$(BIN)/pytest app/tests/unit -q

test-integration: migrate
	$(BIN)/pytest app/tests/integration -q

test: lint test-unit test-integration

images:
	docker build -f app/api/Dockerfile -t docproc-api:local .
	docker build -f app/worker/Dockerfile -t docproc-worker:local .

compose-up:
	docker compose up --build -d

compose-down:
	docker compose down -v

compose-logs:
	docker compose logs -f --tail=200

helm-lint:
	helm lint helm/platform
	helm template docproc helm/platform -f helm/platform/values-local.yaml >/dev/null

kind-up:
	./scripts/up.sh

kind-down:
	./scripts/teardown.sh

