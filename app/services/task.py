import uuid

from fastapi import UploadFile

from app.core.s3 import s3_client
from app.models.task import Task
from app.repositories.task import TaskRepository
from app.schemas.task import TaskStatusEnum

from worker.tasks import process_audio_task

from app.core.redis import get_redis_client


class TaskService:
    def __init__(self, repository: TaskRepository):
        self.repository = repository

    async def create_task(self, file: UploadFile) -> Task:
        task_id = uuid.uuid4()

        safe_filename = f"{task_id}_{file.filename}"

        await s3_client.upload_file(file.file, safe_filename)

        task = Task(
            id=task_id, filename=safe_filename, status=TaskStatusEnum.PENDING.value
        )

        created_task = await self.repository.create(task)

        # Cache initial status in Redis (TTL 24 hours)
        redis = get_redis_client()
        await redis.setex(f"task:{task_id}:status", 86400, TaskStatusEnum.PENDING.value)

        # Push the task to Celery queue
        process_audio_task.delay(str(task_id), safe_filename)

        return created_task

    async def get_task(self, task_id: uuid.UUID) -> Task | None:
        return await self.repository.get_by_id(task_id)
