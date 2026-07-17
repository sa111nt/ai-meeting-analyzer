import logging
from uuid import UUID

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, name="process_audio_task")
def process_audio_task(self, task_id: str, s3_filename: str) -> dict:
    """
    Background task to process audio files.
    1. Download audio from S3
    2. Transcribe using faster-whisper
    3. Generate Summary using LLM
    4. Save results to DB
    """
    logger.info(f"Received task {task_id} for file {s3_filename}")

    try:
        logger.info(f"Task {task_id} processing started... (Stub)")

        # Simulate work
        import time

        time.sleep(2)

        logger.info(f"Task {task_id} processing finished.")
        return {"status": "SUCCESS", "task_id": task_id, "file": s3_filename}

    except Exception as e:
        logger.exception(f"Error processing task {task_id}: {e}")
        # update the DB status to FAILED
        raise
