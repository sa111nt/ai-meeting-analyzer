from pydantic import BaseModel, Field


class ActionItem(BaseModel):
    task: str
    assigned_to: str | None = None
    deadline: str | None = None


class MeetingAnalysis(BaseModel):
    summary: str
    action_items: list[ActionItem] = Field(default_factory=list)
