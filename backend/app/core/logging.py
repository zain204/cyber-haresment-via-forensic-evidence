import logging
import sys

from app.core.config import settings

LOG_FORMAT = "%(asctime)s %(levelname)s [%(name)s] %(message)s"


def setup_logging() -> None:
    """Configure the application logger once."""
    logger = logging.getLogger("app")
    if logger.handlers:
        return  # already configured (for example after an auto-reload)

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    logger.addHandler(handler)

    level = logging.getLevelName(settings.LOG_LEVEL.upper())
    logger.setLevel(level if isinstance(level, int) else logging.INFO)
    logger.propagate = False


def disable_raw_server_access_log() -> None:
    """Omit raw request targets. FastAPI supplies the sanitized access log."""
    logging.getLogger("uvicorn.access").disabled = True
