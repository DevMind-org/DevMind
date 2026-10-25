---
applyTo: "backend/app/**,backend/tests/**,models/serving/**"
---

# Backend (FastAPI) rules

## Structure
- `backend/app/main.py` creates the app and registers routers only. No business logic there.
- One router per resource in `backend/app/routers/` (auth, projects, runs, approvals, audit, webhooks).
- Pydantic request/response schemas in `backend/app/schemas/`; SQLAlchemy models in `backend/app/models/`.
- Business logic goes in `backend/app/services/`, not in route functions. Routes stay thin: validate, call a service, return a schema.
- Settings only via `backend/app/config.py` (Pydantic `BaseSettings`). Never read `os.environ` elsewhere.

## Code style
- Python 3.11+, full type hints, `async def` routes and async DB access (async SQLAlchemy, tables created via `create_all`).
- Use FastAPI dependency injection for DB session, current user, and settings.
- Docstrings on public functions and classes. Small functions.
- Return proper HTTP status codes; raise `HTTPException` with clear messages. Never leak stack traces or secrets in responses.
- Long work (agent runs) runs in background tasks, never inside the request handler. The route returns a run id immediately.

## Auth
- Passwords hashed (bcrypt/argon2), JWT access tokens, every non-public route requires auth.
- Check resource ownership (a user can only see their own projects/runs).

## LLM client (`models/serving/`)
- This is the ONLY place that talks to Ollama. Nothing else imports an Ollama/HTTP client for models.
- `generate()` returns a typed `LLMResponse` including model, prompt/completion tokens, and latency.
- Always set timeouts, handle connection errors, and retry at most once.
- Model names come from `models/serving/model_config.py` only.

## Database
- No migrations. Schema changes = edit the model, then `make reset-db`.
- Never store raw secrets. Store redacted args in audit logs.

## Tests
- pytest + `pytest-asyncio`; use `httpx.AsyncClient` for API tests.
- Mock Ollama, MCP, and Docker in unit tests. Real-service tests are marked `@pytest.mark.integration`.
- Every new endpoint gets at least: one success test, one auth/validation failure test.

## Do not
- Do not add new libraries, ORMs, or frameworks without being asked.
- Do not put prompts, agent logic, or sandbox code in `backend/app/`.
- Do not implement benchmarking, evaluation, fine-tuning, or quantization.