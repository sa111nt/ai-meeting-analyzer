import re
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.core.redis import get_redis_client
from app.core.s3 import s3_client
from app.models.task import Task
from app.repositories.task import TaskRepository
from app.schemas.task import TaskStatusEnum
from worker.tasks import process_audio_task


class TaskService:
    def __init__(self, repository: TaskRepository):
        self.repository = repository

    async def create_task(self, file: UploadFile) -> Task:
        task_id = uuid.uuid4()

        raw_filename = Path(file.filename or "audio.mp3").name
        clean_filename = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", raw_filename)
        safe_filename = f"{task_id}_{clean_filename}"

        task = Task(
            id=task_id, filename=safe_filename, status=TaskStatusEnum.PENDING.value
        )
        created_task = await self.repository.create(task)
        await self.repository.session.commit()

        try:
            await s3_client.upload_file(file.file, safe_filename)
        except Exception as e:
            created_task.status = TaskStatusEnum.FAILED.value
            created_task.error_message = "Failed to upload file to S3."
            await self.repository.update(created_task)
            await self.repository.session.commit()
            raise HTTPException(
                status_code=500, detail="Storage service unavailable."
            ) from e

        # Cache initial status in Redis (Best-effort)
        try:
            redis = get_redis_client()
            await redis.setex(
                f"task:{task_id}:status", 86400, TaskStatusEnum.PENDING.value
            )
        except Exception as e:
            import logging

            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to set PENDING status in Redis for {task_id}: {e}")

        # Push the task to Celery queue
        process_audio_task.delay(str(task_id), safe_filename)

        return created_task

    async def get_task(self, task_id: uuid.UUID) -> Task | None:
        return await self.repository.get_by_id(task_id)
