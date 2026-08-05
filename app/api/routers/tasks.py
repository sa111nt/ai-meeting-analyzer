import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.api.dependencies import RateLimiter, get_task_service
from app.core.redis import get_redis_client
from app.schemas.task import TaskResponse
from app.services.task import TaskService

router = APIRouter(prefix="/tasks", tags=["Tasks"])

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}
MAX_FILE_SIZE_MB = 50
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024


@router.post(
    "/upload",
    response_model=TaskResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload audio file for asynchronous analysis",
    dependencies=[Depends(RateLimiter(requests=5, window_seconds=60))],
)
async def upload_audio(
    file: Annotated[UploadFile, File(...)],
    task_service: TaskService = Depends(get_task_service),
):
    """Upload an audio file (mp3, wav, m4a, ogg, flac)."""
    file_ext = Path(file.filename or "").suffix.lower()

    if (
        not file.content_type
        or not file.content_type.startswith("audio/")
        or file_ext not in ALLOWED_EXTENSIONS
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file format. Allowed extensions: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )

    file.file.seek(0, 2)
    real_size = file.file.tell()
    file.file.seek(0)

    if real_size > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File size exceeds maximum allowed limit of {MAX_FILE_SIZE_MB}MB.",
        )

    task = await task_service.create_task(file)
    return task


@router.get(
    "/{task_id}/status",
    summary="Fast poll for task status",
    description="Uses Redis for status retrieval",
)
async def poll_task_status(
    task_id: uuid.UUID,
    task_service: TaskService = Depends(get_task_service),
):
    try:
        redis = get_redis_client()
        status_str = await redis.get(f"task:{task_id}:status")
        if status_str:
            return {"id": task_id, "status": status_str}
    except Exception as e:
        import logging

        logger = logging.getLogger(__name__)
        logger.warning(f"Redis get failed for {task_id}, falling back to DB: {e}")

    # Fallback to DB if evicted from Redis or Redis is down
    task = await task_service.get_task(task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )
    return {"id": task_id, "status": task.status}


@router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="Get task status and results",
)
async def get_task_status(
    task_id: uuid.UUID,
    task_service: TaskService = Depends(get_task_service),
):
    task = await task_service.get_task(task_id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )
    return task
