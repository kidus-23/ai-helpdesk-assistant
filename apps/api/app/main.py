"""FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi import HTTPException

from .audit import emit
from .config import get_settings
from .db import SessionLocal, init_db
from .errors import (
    AppError,
    app_error_handler,
    correlation_middleware,
    http_error_handler,
    validation_error_handler,
)
from .routers import closures, erp, imports, investigations, me, search, sync, tickets
from .security_headers import security_headers

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        emit(
            db,
            correlation_id="startup",
            actor="system",
            action="app.start",
            resource="api",
            decision="allowed",
            metadata={"app_env": settings.app_env, "connector": settings.erp_connector},
        )
        db.commit()
    yield


app = FastAPI(
    title="AI Helpdesk Assistant API",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.middleware("http")(correlation_middleware)
app.middleware("http")(security_headers)
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(HTTPException, http_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "version": "0.1.0", "app_env": settings.app_env}


app.include_router(me.router, prefix="/api/v1")
app.include_router(tickets.router, prefix="/api/v1")
app.include_router(imports.router, prefix="/api/v1")
app.include_router(search.router, prefix="/api/v1")
app.include_router(sync.router, prefix="/api/v1")
app.include_router(investigations.router, prefix="/api/v1")
app.include_router(investigations.actions_router, prefix="/api/v1")
app.include_router(closures.router, prefix="/api/v1")
app.include_router(erp.router, prefix="/api/v1")
