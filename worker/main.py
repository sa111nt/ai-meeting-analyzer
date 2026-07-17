import logging

from app.core.celery import celery_app

# Entrypoint for the celery worker process.

logger = logging.getLogger(__name__)

if __name__ == "__main__":
    logger.info("Starting Celery worker manually...")
    celery_app.start()
