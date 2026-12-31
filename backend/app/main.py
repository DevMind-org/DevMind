"""FastAPI application setup."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from backend.app.config import get_settings
from backend.app.db import SessionLocal, create_tables, engine
from backend.app.redis_client import create_redis_client
from backend.app.routers import approvals, audit, auth, github, health, llm, projects, runs
from backend.mcp.client import close_mcp_manager
from backend.security.approval import configure_approval_session_factory
from backend.security.audit import configure_audit_session_factory


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize database and Redis resources for the application lifetime."""
    settings = get_settings()
    if len(settings.jwt_secret.get_secret_value()) < 32:
        raise RuntimeError("JWT_SECRET must contain at least 32 characters")

    await create_tables()
    configure_audit_session_factory(SessionLocal)
    configure_approval_session_factory(SessionLocal)
    redis_client = create_redis_client(settings.redis_url)
    try:
        await redis_client.ping()
        app.state.redis = redis_client
        app.state.session_factory = SessionLocal
        yield
    finally:
        configure_audit_session_factory(None)
        configure_approval_session_factory(None)
        await close_mcp_manager()
        await redis_client.aclose()
        await engine.dispose()


def create_app() -> FastAPI:
    """Create the API application and register its routers."""
    application = FastAPI(title="Efficient SLM Software Engineering Assistant", lifespan=lifespan)

    @application.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError):
        # FastAPI normally echoes the rejected body, including credentials or source.
        errors = [{k: error[k] for k in ("loc", "msg", "type")} for error in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": errors})

    application.add_middleware(
        CORSMiddleware,
        allow_origins=[get_settings().frontend_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(projects.router)
    application.include_router(llm.router)
    application.include_router(runs.router)
    application.include_router(approvals.router)
    application.include_router(audit.router)
    application.include_router(github.router)

    # OpenAI-compatible probe some clients send to the API port root.
    from backend.app.routers.llm import list_models as _list_models_root

    application.get("/v1/models")(_list_models_root)
    return application


app = create_app()
