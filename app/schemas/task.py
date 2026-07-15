from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class TaskStatusEnum(str, Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"


class TaskResponse(BaseModel):
    id: UUID
    filename: str
    status: TaskStatusEnum
    result_summary: str | None = None
    result_action_items: dict[str, Any] | list[Any] | None = None
    error_message: str | None = None

    model_config = ConfigDict(from_attributes=True)
