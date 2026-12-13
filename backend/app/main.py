from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from sqlalchemy import text

import app.models  # noqa: F401  (registers all models with SQLAlchemy)
from app.api.browser_session import BROWSER_HEADER
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import engine
from app.core.logging import disable_raw_server_access_log, setup_logging
from app.middleware.error_handler import (
    ErrorHandlingMiddleware,
    register_exception_handlers,
)
from app.middleware.rate_limiter import RateLimitMiddleware
from app.middleware.request_body_limit import RequestBodyLimitMiddleware
from app.middleware.request_logging import RequestLoggingMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware

setup_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    disable_raw_server_access_log()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
    # The API documentation is available only in development
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
)

register_exception_handlers(app)

# The last middleware added is the outermost one. Order, outside to inside:
# CORS -> headers -> request logging -> rate limit -> error handling -> body limit -> app
app.add_middleware(RequestBodyLimitMiddleware)
app.add_middleware(ErrorHandlingMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", BROWSER_HEADER],
    expose_headers=["X-Request-ID", "Retry-After", "Content-Disposition"],
)

app.include_router(api_router, prefix="/api/v1")


if settings.DEBUG:

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse(url="/docs")


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "app": settings.APP_NAME}


@app.get("/health/db", tags=["Health"])
def health_db():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"database": "connected"}
