import asyncio
import logging
import os
import tempfile
from uuid import UUID

from celery import shared_task

from app.core.database import AsyncSessionLocal
from app.core.redis import get_redis_client
from app.core.s3 import s3_client
from app.repositories.task import TaskRepository
from app.schemas.task import TaskStatusEnum
from worker.ml_models.llm_client import analyzer
from worker.ml_models.whisper_model import transcriber

logger = logging.getLogger(__name__)

STATUS_TTL_PROCESSING = 600  # 10 minutes
STATUS_TTL_TERMINAL = 7200  # 2 hours


async def _process_audio_async(task_id_str: str, s3_filename: str):
    task_id = UUID(task_id_str)

    async with AsyncSessionLocal() as session:
        repo = TaskRepository(session)
        task = await repo.get_by_id(task_id)
        if not task:
            logger.error(f"Task {task_id} not found in DB.")
            return

        if task.status == TaskStatusEnum.SUCCESS.value:
            logger.info(
                f"Task {task_id} already completed successfully. Skipping re-processing."
            )
            return

        task.status = TaskStatusEnum.PROCESSING.value
        await repo.update(task)
        await session.commit()

        try:
            redis = get_redis_client()
            await redis.setex(
                f"task:{task_id}:status",
                STATUS_TTL_PROCESSING,
                TaskStatusEnum.PROCESSING.value,
            )
        except Exception as e:
            logger.warning(
                f"Failed to set PROCESSING status in Redis for {task_id}: {e}"
            )

    temp_path = None
    try:
        # Download from S3 to temp file
        temp_fd, temp_path = tempfile.mkstemp(suffix=".audio")
        os.close(temp_fd)

        logger.info(f"Downloading {s3_filename} from S3...")
        async with s3_client.get_client() as client:
            await client.download_file(s3_client.bucket, s3_filename, temp_path)

        # Transcribe
        logger.info(f"Transcribing {s3_filename}...")
        transcript = transcriber.transcribe(temp_path)

        # Analyze
        logger.info(f"Analyzing transcript for {s3_filename}...")
        llm_result = analyzer.analyze(transcript)

        # Update DB
        async with AsyncSessionLocal() as session:
            repo = TaskRepository(session)
            task = await repo.get_by_id(task_id)
            if task:
                task.result_summary = llm_result.get("summary", "")
                task.result_action_items = llm_result.get("action_items", [])
                task.status = TaskStatusEnum.SUCCESS.value
                await repo.update(task)
                await session.commit()

            try:
                redis = get_redis_client()
                await redis.setex(
                    f"task:{task_id}:status",
                    STATUS_TTL_TERMINAL,
                    TaskStatusEnum.SUCCESS.value,
                )
            except Exception as e:
                logger.warning(
                    f"Failed to set SUCCESS status in Redis for {task_id}: {e}"
                )

        # Clean up S3 file
        try:
            async with s3_client.get_client() as client:
                await client.delete_object(Bucket=s3_client.bucket, Key=s3_filename)
        except Exception as e:
            logger.warning(f"Failed to clean up S3 file {s3_filename}: {e}")

    except Exception:
        logger.exception(f"Pipeline failed for {task_id}")
        raise
    finally:
        # Clean up temp file
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


async def _mark_task_failed(
    task_id_str: str, error_msg: str, s3_filename: str | None = None
):
    task_id = UUID(task_id_str)
    async with AsyncSessionLocal() as session:
        repo = TaskRepository(session)
        task = await repo.get_by_id(task_id)
        if task:
            task.status = TaskStatusEnum.FAILED.value
            task.error_message = error_msg
            await repo.update(task)
            await session.commit()

            try:
                redis = get_redis_client()
                await redis.setex(
                    f"task:{task_id}:status",
                    STATUS_TTL_TERMINAL,
                    TaskStatusEnum.FAILED.value,
                )
            except Exception as e:
                logger.warning(
                    f"Failed to set FAILED status in Redis for {task_id}: {e}"
                )

    if s3_filename:
        try:
            async with s3_client.get_client() as client:
                await client.delete_object(Bucket=s3_client.bucket, Key=s3_filename)
            logger.info(f"Cleaned up S3 file {s3_filename} on permanent failure.")
        except Exception as e:
            logger.warning(f"Failed to clean up S3 file {s3_filename} on failure: {e}")


@shared_task(
    bind=True, name="process_audio_task", max_retries=3, default_retry_delay=60
)
def process_audio_task(self, task_id: str, s3_filename: str) -> dict:
    """Background task to process audio files."""
    logger.info(f"Celery received task {task_id}")
    try:
        asyncio.run(_process_audio_async(task_id, s3_filename))
        return {"status": "finished", "task_id": task_id}
    except Exception as exc:
        if self.request.retries >= self.max_retries:
            logger.error(
                f"Task {task_id} failed permanently after {self.max_retries} retries."
            )
            asyncio.run(_mark_task_failed(task_id, str(exc), s3_filename))
            raise
        logger.warning(f"Task {task_id} failed, retrying in 60s: {exc}")
        raise self.retry(exc=exc) from exc
