import logging
import sys
from .config import settings


def setup_logging() -> logging.Logger:
    """Configures structured application logging."""
    log_level = logging.DEBUG if settings.DEBUG else logging.INFO

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    logger = logging.getLogger("insightai")
    logger.setLevel(log_level)
    
    if not logger.handlers:
        logger.addHandler(handler)

    return logger


logger = setup_logging()
