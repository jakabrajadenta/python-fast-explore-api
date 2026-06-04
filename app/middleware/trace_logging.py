import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.logger import trace_id_var

logger = logging.getLogger("app.middleware")

TRACE_HEADER = "X-Trace-ID"


class TraceLoggingMiddleware(BaseHTTPMiddleware):
    """
    Per-request middleware that:
      1. Reads or generates a trace_id (from X-Trace-ID header).
      2. Stores it in a ContextVar so every log call in this request includes it.
      3. Logs request arrival and response with method, path, status, and duration.
      4. Echoes the trace_id back in the X-Trace-ID response header.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        trace_id = request.headers.get(TRACE_HEADER) or str(uuid.uuid4())
        token = trace_id_var.set(trace_id)

        client = request.client.host if request.client else "unknown"
        start = time.perf_counter()

        logger.info(
            "→ REQUEST  %s %s | client=%s | user-agent=%s",
            request.method,
            request.url.path,
            client,
            request.headers.get("user-agent", "-"),
        )

        try:
            response: Response = await call_next(request)
            elapsed_ms = (time.perf_counter() - start) * 1000
            logger.info(
                "← RESPONSE %s %s | status=%d | %.2fms",
                request.method,
                request.url.path,
                response.status_code,
                elapsed_ms,
            )
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000
            logger.error(
                "✗ ERROR    %s %s | error=%s | %.2fms",
                request.method,
                request.url.path,
                exc,
                elapsed_ms,
            )
            raise
        finally:
            trace_id_var.reset(token)

        response.headers[TRACE_HEADER] = trace_id
        return response
