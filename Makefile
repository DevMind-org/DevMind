.PHONY: up down test lint format reset-db  sandbox-image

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

sandbox-image:
	docker build -t efficient-slm-sandbox:local -f devops/sandbox/Dockerfile devops/sandbox
