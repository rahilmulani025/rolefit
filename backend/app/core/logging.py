import logging
from logging.config import dictConfig

from app.core.settings import LogLevel

logger = logging.getLogger("rolefit")


def configure_logging(level: LogLevel) -> None:
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "standard": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
            },
            "handlers": {
                "console": {"class": "logging.StreamHandler", "formatter": "standard"},
            },
            "loggers": {
                "rolefit": {"handlers": ["console"], "level": level, "propagate": False},
            },
        }
    )
