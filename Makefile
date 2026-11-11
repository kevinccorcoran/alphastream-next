# One entry point for everyone. `make` alone lists what it can do.
.DEFAULT_GOAL := help
# d2 from its pinned image, so drawing needs only Docker. With d2 installed: make diagrams D2=d2
D2 ?= docker run --rm -u "$$(id -u):$$(id -g)" -v "$(CURDIR)":/home/debian/src terrastruct/d2:v0.9.0

help:  ## list what make can do
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  make %-9s %s\n", $$1, $$2}'

setup:  ## first time: packages from the lock, .env from the example, git hooks and settings
	uv sync --locked
	@test -f .env || cp .env.example .env
	git config core.hooksPath .githooks
	git config blame.ignoreRevsFile .git-blame-ignore-revs

test:  ## run the tests
	uv run --locked pytest -q

lint:  ## check for mistakes and style, changing nothing
	uv run --locked ruff check .
	uv run --locked ruff format --check .

fmt:  ## fix style and the mistakes ruff can fix safely
	uv run --locked ruff format .
	uv run --locked ruff check --fix .

check: lint test  ## everything CI checks, before you push
	uv run --locked dagster definitions validate -m engine.pipeline

build:  ## build the image
	docker compose build

up:  ## start Dagster and the dashboard
	docker compose up -d

job:  ## run one job by hand, for example: make job JOB=status
	docker compose run --rm engine $(JOB)

diagrams:  ## redraw every picture in tools/ from its .d2 file
	for f in tools/*.d2; do $(D2) "$$f" "$${f%.d2}.png"; done

.PHONY: help setup test lint fmt check build up job diagrams
