import logging
import logging.handlers
import os
from contextvars import ContextVar
from datetime import datetime

# ContextVar stores the trace_id for the current async context (coroutine-safe).
# Each request sets its own value; nested calls inherit it automatically.
trace_id_var: ContextVar[str] = ContextVar("trace_id", default="-")


class _TraceIdFilter(logging.Filter):
    """Injects trace_id from the current ContextVar into every LogRecord."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.trace_id = trace_id_var.get("-")  # type: ignore[attr-defined]
        return True


_LOG_FORMAT = (
    "%(asctime)s.%(msecs)03d | %(levelname)-8s | "
    "trace_id=%(trace_id)s | %(name)s | %(message)s"
)
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def _build_formatter() -> logging.Formatter:
    return logging.Formatter(fmt=_LOG_FORMAT, datefmt=_DATE_FORMAT)


def setup_logger(name: str = "app", log_dir: str = "logs", log_level: str = "INFO") -> None:
    """
    Configure the root logger for the application.

    - Console handler  : always active, coloured by level via StreamHandler.
    - File handler     : daily-rotating file in `log_dir`, kept for 30 days.
    - TraceId filter   : attaches the current request's trace_id to every record.

    Call once at application startup before any other imports emit logs.
    """
    os.makedirs(log_dir, exist_ok=True)

    level = getattr(logging, log_level.upper(), logging.INFO)

    root = logging.getLogger(name)
    root.setLevel(level)

    if root.handlers:
        return  # already configured (e.g., during hot-reload)

    formatter = _build_formatter()
    trace_filter = _TraceIdFilter()

    # --- Console handler ---
    console = logging.StreamHandler()
    console.setLevel(level)
    console.setFormatter(formatter)
    console.addFilter(trace_filter)
    root.addHandler(console)

    # --- Rotating file handler (rolls at midnight, keeps 30 days) ---
    today = datetime.now().strftime("%Y-%m-%d")
    log_path = os.path.join(log_dir, f"app-{today}.log")
    file_handler = logging.handlers.TimedRotatingFileHandler(
        filename=log_path,
        when="midnight",
        interval=1,
        backupCount=30,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    file_handler.addFilter(trace_filter)
    root.addHandler(file_handler)

    root.propagate = False
