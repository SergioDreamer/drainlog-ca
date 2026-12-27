.PHONY: build lock lint test test-integration dbt up down

TEST_IMAGE ?= drainlog:test
# The loopback-only dev database from docker-compose.yml.
DB_URL = postgresql://drainlog:drainlog-dev@postgres:5432/drainlog

build:
	docker build --target runtime -t drainlog:dev .

lock:
	uv lock

lint:
	docker build -q --target test -t $(TEST_IMAGE) .
	docker run --rm $(TEST_IMAGE) sh -c "ruff check . && ruff format --check ."

test: up
	docker build -q --target test -t $(TEST_IMAGE) .
	docker run --rm --network drainlog_default -e DRAINLOG_TEST_DB_URL=$(DB_URL) $(TEST_IMAGE)

# Acceptance checks on the local, uncommitted captures in data/.
test-integration: up
	docker build -q --target test -t $(TEST_IMAGE) .
	docker run --rm --network drainlog_default -v "$(CURDIR)/data:/data:ro" \
		-e DRAINLOG_DATA_DIR=/data -e DRAINLOG_TEST_DB_URL=$(DB_URL) \
		$(TEST_IMAGE) pytest -s -rs tests/test_integration.py

# Build the dbt models in the compose database. Load the captures first
# (`drainlog load`), because dbt only reads the raw schema.
dbt: up
	docker build -q --target test -t $(TEST_IMAGE) .
	docker run --rm --network drainlog_default $(TEST_IMAGE) dbt build --project-dir /app/dbt

up:
	docker compose up -d --wait

down:
	docker compose down
