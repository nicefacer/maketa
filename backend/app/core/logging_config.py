"""
Logging configuration - replaces print() with structured logging
"""
import logging
import sys
from app.core.config import settings


def setup_logging():
    level = logging.DEBUG if settings.ENVIRONMENT == "development" else logging.INFO

    formatter = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)

    # File handler
    file_handler = logging.FileHandler('app.log')
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    # Root logger
    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(console_handler)
    root.addHandler(file_handler)

    # Service loggers
    for name in ['app.services', 'app.api', 'app.tasks', 'app.video_engine']:
        logger = logging.getLogger(name)
        logger.setLevel(level)

    return logging.getLogger('app')


logger = setup_logging()
