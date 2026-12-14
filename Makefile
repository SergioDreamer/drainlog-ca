.PHONY: build lock lint test up down

TEST_IMAGE ?= drainlog:test

build:
	docker build --target runtime -t drainlog:dev .

lock:
	uv lock

lint:
	docker build -q --target test -t $(TEST_IMAGE) .
	docker run --rm $(TEST_IMAGE) sh -c "ruff check . && ruff format --check ."

test:
	docker build -q --target test -t $(TEST_IMAGE) .
	docker run --rm $(TEST_IMAGE)

up:
	docker compose up -d --wait

down:
	docker compose down
