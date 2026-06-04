import logging
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.core.database import engine
from app.core.logger import setup_logger, trace_id_var
from app.core.state import app_state
from app.middleware.trace_logging import TraceLoggingMiddleware
from app.routers.system_router import router as system_router
from app.routers.user_router import router as user_router

# Configure logging before any other module emits a log record
setup_logger(name="app", log_dir=settings.LOG_DIR, log_level=settings.LOG_LEVEL)
logger = logging.getLogger("app.main")


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    app_state.start_time = time.time()
    logger.info("Starting up %s v%s", settings.APP_NAME, settings.APP_VERSION)
    logger.info("Database: %s", settings.DATABASE_URL.split("@")[-1])  # hide credentials
    yield
    logger.info("Shutting down %s — disposing connection pool", settings.APP_NAME)
    await engine.dispose()


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Simple User Management REST API built with FastAPI + PostgreSQL.\n\n"
        "Every request is assigned a **Trace ID** (see `X-Trace-ID` response header) "
        "that ties together all log lines produced during that request."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ---------------------------------------------------------------------------
# Middleware  (order matters: outermost registered = executed first)
# ---------------------------------------------------------------------------

app.add_middleware(TraceLoggingMiddleware)


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------

def _error_body(detail: Any, **extra) -> dict:
    return {"trace_id": trace_id_var.get("-"), "detail": detail, **extra}


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    logger.warning("HTTP %d: %s | path=%s", exc.status_code, exc.detail, request.url.path)
    return JSONResponse(
        status_code=exc.status_code,
        content=_error_body(exc.detail),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    logger.warning("Validation error on %s %s | %d error(s)", request.method, request.url.path, len(errors))
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=_error_body(
            detail="Request validation failed",
            errors=[
                {
                    "field": " → ".join(str(loc) for loc in err["loc"]),
                    "message": err["msg"],
                    "type": err["type"],
                }
                for err in errors
            ],
        ),
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled exception on %s %s: %s", request.method, request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=_error_body("An unexpected error occurred. Please contact support."),
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

app.include_router(system_router)
app.include_router(user_router)
