import base64
import logging
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.logger import trace_id_var
from app.core.state import app_state

logger = logging.getLogger("app.routers.system")

router = APIRouter(tags=["System"])


# ---------------------------------------------------------------------------
# GET /health
# ---------------------------------------------------------------------------

@router.get(
    "/health",
    summary="Health check",
    description=(
        "Verifies that the application is running and its critical dependencies "
        "(PostgreSQL) are reachable. Returns `healthy`, `degraded`, or `unhealthy`."
    ),
)
async def health_check(db: AsyncSession = Depends(get_db)) -> dict:
    db_status = "healthy"
    db_latency_ms: float | None = None
    db_error: str | None = None

    try:
        t0 = time.perf_counter()
        await db.execute(text("SELECT 1"))
        db_latency_ms = round((time.perf_counter() - t0) * 1000, 3)
        logger.debug("Health check DB ping: %.3fms", db_latency_ms)
    except Exception as exc:
        db_status = "unhealthy"
        db_error = str(exc)
        logger.error("Health check DB error: %s", exc)

    overall = "healthy" if db_status == "healthy" else "degraded"

    return {
        "status": overall,
        "trace_id": trace_id_var.get("-"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": app_state.uptime_seconds(),
        "app": {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "debug": settings.DEBUG,
        },
        "components": {
            "database": {
                "status": db_status,
                "latency_ms": db_latency_ms,
                **({"error": db_error} if db_error else {}),
            },
        },
    }


# ---------------------------------------------------------------------------
# ANY /echo
# ---------------------------------------------------------------------------

_SKIP_HEADERS = frozenset({"host", "content-length"})


@router.api_route(
    "/echo",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    summary="Echo request",
    description=(
        "Reflects back the full details of the incoming request: method, URL, "
        "query parameters, headers, body, and client info. "
        "Useful for debugging clients, proxies, and middleware behaviour. "
        "Works with any HTTP method and any content type."
    ),
)
async def echo(request: Request) -> dict:
    raw_body: bytes = await request.body()

    body_content, body_encoding = _parse_body(raw_body, request.headers.get("content-type", ""))

    filtered_headers = {
        k: v for k, v in request.headers.items() if k.lower() not in _SKIP_HEADERS
    }

    logger.info(
        "ECHO %s %s | body_size=%d bytes | content-type=%s",
        request.method,
        request.url.path,
        len(raw_body),
        request.headers.get("content-type", "-"),
    )

    return {
        "trace_id": trace_id_var.get("-"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "request": {
            "method": request.method,
            "url": str(request.url),
            "path": request.url.path,
            "query_params": dict(request.query_params),
            "headers": filtered_headers,
            "client": {
                "host": request.client.host if request.client else None,
                "port": request.client.port if request.client else None,
            },
            "body": {
                "size_bytes": len(raw_body),
                "encoding": body_encoding,
                "content": body_content,
            },
        },
    }


def _parse_body(raw: bytes, content_type: str) -> tuple:
    """Return (content, encoding_label) for any body bytes."""
    if not raw:
        return None, "none"

    ct = content_type.lower()

    if "application/json" in ct:
        import json
        try:
            return json.loads(raw), "json"
        except Exception:
            pass  # fall through to text

    if "text/" in ct or "application/x-www-form-urlencoded" in ct:
        try:
            return raw.decode("utf-8"), "text"
        except UnicodeDecodeError:
            pass

    # Fallback: base64 for arbitrary binary
    return base64.b64encode(raw).decode("ascii"), "base64"
