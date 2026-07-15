from collections.abc import AsyncGenerator

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_db
from app.repositories.task import TaskRepository
from app.services.task import TaskService


async def get_task_service(
    session: AsyncSession = Depends(get_async_db),
) -> AsyncGenerator[TaskService, None]:
    repo = TaskRepository(session)
    yield TaskService(repo)
