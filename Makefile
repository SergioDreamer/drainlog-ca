.PHONY: build lock lint test test-integration dbt up down publish-report \
	airflow-up airflow-down airflow-test airflow-seed airflow-reports

TEST_IMAGE ?= drainlog:test
# The loopback-only dev database from docker-compose.yml.
DB_URL = postgresql://drainlog:drainlog-dev@postgres:5432/drainlog
REVISION ?= $(shell git rev-parse HEAD 2>/dev/null || echo unknown)
# Airflow runs from the official image; the pin matches docker-compose.airflow.yml.
AIRFLOW_IMAGE ?= apache/airflow:3.4.1
AIRFLOW_COMPOSE = docker compose -f docker-compose.yml -f docker-compose.airflow.yml

# REVISION is recorded as an image label; CI passes the commit it builds.
build:
	docker build --target runtime \
		--label org.opencontainers.image.revision=$(REVISION) -t drainlog:dev .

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

# Publish one HTML report on GitHub Pages (branch gh-pages). This makes the file public.
publish-report:
	deploy/pages/publish.sh "$(FILE)"

up:
	docker compose up -d --wait

down:
	docker compose down

# Airflow in Docker Compose (local development only: the scheduler gets the Docker socket).
# The web interface is http://127.0.0.1:8080, login airflow / airflow. The DAG starts paused.
airflow-up: build
	$(AIRFLOW_COMPOSE) up -d --wait

# Stops Airflow and PostgreSQL. Named volumes (database, store, reports, logs) are kept.
airflow-down:
	$(AIRFLOW_COMPOSE) down

# DAG import and shape tests, inside the Airflow image (Airflow is not in the project image).
airflow-test:
	docker run --rm -e DRAINLOG_DAGS_DIR=/opt/airflow/dags \
		-v "$(CURDIR)/airflow/dags:/opt/airflow/dags:ro" \
		-v "$(CURDIR)/tests/test_dag.py:/opt/airflow/tests/test_dag.py:ro" \
		--entrypoint python $(AIRFLOW_IMAGE) -m unittest -v /opt/airflow/tests/test_dag.py

# Copy the local, uncommitted store in data/store into the volume the DAG uses, so that
# backfills have history to report on. Existing files are not overwritten.
airflow-seed: build
	docker run --rm --user 0:0 --entrypoint sh \
		-v drainlog_store:/store -v "$(CURDIR)/data/store:/seed:ro" drainlog:dev \
		-c "cp -an /seed/. /store/ && chown -R drainlog: /store && du -sh /store"

# Copy the reports the DAG wrote into reports/local/ (gitignored).
airflow-reports:
	mkdir -p reports/local
	docker run --rm --user 0:0 --entrypoint sh \
		-v drainlog_reports:/reports:ro -v "$(CURDIR)/reports/local:/out" drainlog:dev \
		-c "cp -v /reports/*.md /out/"
