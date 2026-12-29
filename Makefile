# One entry point for everyone. `make` alone lists what it can do.
.DEFAULT_GOAL := help
# d2 from its pinned image, so drawing needs only Docker. With d2 installed: make diagrams D2=d2
D2 ?= docker run --rm -u "$$(id -u):$$(id -g)" -v "$(CURDIR)":/home/debian/src terrastruct/d2:v0.9.0

# Which environment a command acts on: prod (the default), staging or dev. For example: make deploy ENV=staging
# Dev and staging read envs/<env>.env after .env: their own warehouse, data folder, run log, ports and image.
ENV ?= prod
ifeq ($(filter $(ENV),dev staging prod),)
$(error ENV must be dev, staging or prod, not $(ENV))
endif
ifeq ($(ENV),prod)
COMPOSE = docker compose
else
include envs/$(ENV).env
COMPOSE = docker compose -p alphastream-data-job-$(ENV) --env-file .env --env-file envs/$(ENV).env
endif
ENGINE_IMAGE ?= alphastream-data-job:local
# Dev and staging always run this folder's code, so their seed and jobs build first. Production runs what was deployed
RUN = run --rm $(if $(filter prod,$(ENV)),,--build)
WAREHOUSE_VOLUME ?= engine_warehouse
DAGSTER_VOLUME ?= engine_dagster
# The models repo that compose mounts: .env's MODELS_DIR, or else the folder beside the main checkout. Compose alone
# looks beside the folder it runs in. The deploy and the trial run in a worktree, where that folder is empty, so their
# jobs built no metrics and saved the map without them
ifndef MODELS_DIR
MODELS_DIR := $(shell sed -n 's/^MODELS_DIR=//p' .env 2>/dev/null | tail -n 1)
endif
ifeq ($(strip $(MODELS_DIR)),)
MODELS_DIR := $(abspath $(shell git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)/../../alphastream-next-models)
endif
export MODELS_DIR

help:  ## list what make can do. Add ENV=dev or ENV=staging to act on that environment
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  make %-14s %s\n", $$1, $$2}'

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
	$(COMPOSE) build

env-init:  ## once per environment: its two volumes, owned by the image's user
	docker volume create $(WAREHOUSE_VOLUME) >/dev/null
	docker volume create $(DAGSTER_VOLUME) >/dev/null
	$(COMPOSE) build job
	docker run --rm --user 0 --entrypoint chown -v $(WAREHOUSE_VOLUME):/warehouse -v $(DAGSTER_VOLUME):/dagster-data \
		$(ENGINE_IMAGE) -R 1000:1000 /warehouse /dagster-data

seed:  ## fill dev or staging from production's copy: staging gets all of it, dev a sample
	@test "$(ENV)" != prod || { echo "Production is never seeded. Use ENV=dev or ENV=staging"; exit 1; }
	$(COMPOSE) $(RUN) seed

# --remove-orphans: a renamed or dropped service loses its old container, which would keep its port.
# A job run by hand keeps running
up:  ## start Dagster and the status page on the image already built
	$(COMPOSE) up -d --remove-orphans

deploy:  ## build from this folder's code and restart on it. Only from main for production
	$(COMPOSE) up -d --build --remove-orphans

down:  ## stop this environment's containers. Its warehouse and run log stay
	$(COMPOSE) down

job:  ## run one job by hand, for example: make job JOB=status. Alone it lists the jobs. ALLOW_SEC=1 or ALLOW_MASSIVE=1 fetches from that source outside prod
	$(COMPOSE) $(RUN) $(if $(ALLOW_SEC),-e ALLOW_SEC=$(ALLOW_SEC)) $(if $(ALLOW_MASSIVE),-e ALLOW_MASSIVE=$(ALLOW_MASSIVE)) job $(JOB)

env-drop:  ## remove dev or staging entirely: containers, volumes and data folder. Never production
	@test "$(ENV)" != prod || { echo "Production is never dropped"; exit 1; }
	$(COMPOSE) down
	docker volume rm $(WAREHOUSE_VOLUME) $(DAGSTER_VOLUME)
	rm -rf ./data-$(ENV)

diagrams:  ## redraw the pictures in tools/ from their .d2 files. The system picture has its own: system-picture
	for f in $(filter-out tools/system_architecture.d2,$(wildcard tools/*.d2)); do $(D2) "$$f" "$${f%.d2}.png"; done

# The Map tab's spacing between layers and inside groups, with a 28 pixel border. d2 draws a PNG at twice the
# drawing's size, so half of it is the size the Map tab draws. The checksum leaves out the comment lines and blank
# lines, like the test that compares it (tests/test_system_picture.py)
system-picture:  ## draw the README's copy of the system picture as the Map tab draws it, and save its checksum
	$(D2) --scale 0.5 --pad 28 --elk-nodeNodeBetweenLayers 28 --elk-edgeNodeBetweenLayers 14 \
		--elk-padding "[top=44,left=34,bottom=40,right=34]" tools/system_architecture.d2 docs/pictures/system_architecture.png
	grep -v -e '^[[:space:]]*#' -e '^[[:space:]]*$$' tools/system_architecture.d2 | shasum -a 256 | cut -d' ' -f1 \
		> docs/pictures/system_architecture.sha256

.PHONY: help setup test lint fmt check build env-init seed up deploy down job env-drop diagrams system-picture
