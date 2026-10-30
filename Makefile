.PHONY: up down test lint format

up:
	docker compose up -d

down:
	docker compose down

test:
	pytest

lint:
	ruff check backend models

format:
	ruff format backend models
