.PHONY: up down test lint format reset-db

up:
	docker compose up -d --build

down:
	docker compose down

test:
	pytest -m "not integration"

lint:
	ruff check backend models

format:
	ruff format backend models

reset-db:
	docker compose exec -T backend python -m backend.app.reset_db
