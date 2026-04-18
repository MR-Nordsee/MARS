"""
Simple logger configuration used throughout the project.

This module configures a root logger to write to stdout and maps the
LOG_LEVEL environment variable to Python logging levels.
"""

import logging
import os
import sys

from dotenv import load_dotenv

load_dotenv(override=True)

LEVEL_MAP = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
EFFECTIVE_LOG_LEVEL = LEVEL_MAP.get(LOG_LEVEL, logging.INFO)


def configure_console_logging() -> None:
    """Configure the root logger to use stdout and the configured log level."""
    root_logger = logging.getLogger()
    if not root_logger.handlers:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(
            logging.Formatter("%(asctime)s %(name)s %(levelname)s: %(message)s")
        )
        root_logger.addHandler(console_handler)

    root_logger.setLevel(EFFECTIVE_LOG_LEVEL)


configure_console_logging()


def get_logger(name: str | None = None) -> logging.Logger:
    """Return a logger configured with the effective project log level."""
    logger = logging.getLogger(name)
    logger.setLevel(EFFECTIVE_LOG_LEVEL)
    return logger
