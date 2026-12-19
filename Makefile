.PHONY: dev up down lint test test-llm e2e visual chart diagrams media docs openapi contracts readme

NIROO_AI_MODE ?= rules
NIROO_MINI_APP_TOKEN ?= e2e-mini-app-token
export NIROO_MINI_APP_TOKEN
COMPOSE_DEV = NIROO_ENV=dev NIROO_AI_MODE=$(NIROO_AI_MODE) NIROO_DEV_CODES=true

dev:
	$(COMPOSE_DEV) docker compose up --build --watch

up:
	$(COMPOSE_DEV) docker compose up --build --detach --wait --wait-timeout 600

down:
	docker compose down

lint:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy apps packages
	uv run lint-imports
	pnpm format:check
	pnpm -r lint
	pnpm -r typecheck

test:
	uv run pytest -m "not llm and not live" --cov
	pnpm -r test

test-llm:
	uv run pytest -m llm -p no:randomly

e2e: up
	pnpm --filter web exec playwright test --project=desktop --project=mobile

visual:
	docker run --rm --network host --user "$$(id -u):$$(id -g)" -e HOME=/tmp -v "$(CURDIR):/work" -w /work/apps/web mcr.microsoft.com/playwright:v1.64.0-noble npx playwright test --project=visual

chart:
	helm lint deploy/helm/niroo --strict
	helm template niroo deploy/helm/niroo > /dev/null

openapi:
	uv run python apps/api/scripts/export_openapi.py
	pnpm --filter web api:types

readme:
	uv run python docs/settings_table.py --write

contracts:
	uv run python apps/api/scripts/export_events.py

diagrams:
	uv run --group docs python docs/diagrams/render.py

media:
	pnpm --filter web exec playwright test --project=demo
	./docs/make-gifs.sh

docs: diagrams media
