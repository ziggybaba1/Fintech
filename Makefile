.PHONY: help install test test-api test-web lint typecheck migrate dev-api dev-web up down

help:
	@echo "Sentinel monorepo"
	@echo "  make install    Install API (Poetry) and web (Yarn) dependencies"
	@echo "  make test       Run both test suites"
	@echo "  make lint       Ruff + ESLint + TypeScript"
	@echo "  make migrate    Apply Django migrations (SQLite by default)"
	@echo "  make dev-api    Run the API on :8000"
	@echo "  make dev-web    Run the web app on :3000"
	@echo "  make up         Run the full stack in Docker"
	@echo "  make down       Stop the Docker stack"

install:
	cd apps/api && poetry install
	cd apps/web && yarn install

test: test-api test-web

test-api:
	cd apps/api && poetry run pytest

test-web:
	cd apps/web && yarn test:coverage

lint:
	cd apps/api && poetry run ruff check .
	cd apps/web && yarn lint && yarn typecheck

typecheck:
	cd apps/web && yarn typecheck

migrate:
	cd apps/api && poetry run python manage.py migrate

dev-api:
	cd apps/api && poetry run python manage.py migrate && poetry run python manage.py runserver 0.0.0.0:8000

dev-web:
	cd apps/web && yarn dev

up:
	docker compose up --build

down:
	docker compose down -v
