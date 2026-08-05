import logging
import time
from collections.abc import AsyncGenerator

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_db
from app.core.redis import get_redis_client
from app.repositories.task import TaskRepository
from app.services.task import TaskService

logger = logging.getLogger(__name__)


async def get_task_service(
    session: AsyncSession = Depends(get_async_db),
) -> AsyncGenerator[TaskService, None]:
    repo = TaskRepository(session)
    yield TaskService(repo)


class RateLimiter:
    def __init__(self, requests: int, window_seconds: int = 60):
        self.requests = requests
        self.window_seconds = window_seconds

    async def __call__(self, request: Request) -> None:
        client_ip = request.headers.get("X-Forwarded-For")
        if client_ip:
            client_ip = client_ip.split(",")[0].strip()
        elif request.client:
            client_ip = request.client.host
        else:
            client_ip = "127.0.0.1"

        redis = get_redis_client()
        current_window = int(time.time() / self.window_seconds)
        key = f"rate_limit:{client_ip}:{current_window}"

        current_count = await redis.incr(key)
        if current_count == 1:
            await redis.expire(key, self.window_seconds * 2)

        if current_count > self.requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please try again later.",
                headers={"Retry-After": str(self.window_seconds)},
            )
