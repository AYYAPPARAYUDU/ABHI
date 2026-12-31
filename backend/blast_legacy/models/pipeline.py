"""Pipeline execution data models."""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class PipelineStepModel(BaseModel):
    name: str
    status: str = "pending"  # pending, running, completed, failed, skipped
    message: str = "Queued"
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class PipelineRunCreate(BaseModel):
    topic: Optional[str] = None
    auto_upload: bool = False


class PipelineRunInDB(BaseModel):
    user_email: str
    topic: Optional[str] = None
    auto_upload: bool = False
    status: str = "idle"  # idle, running, completed, failed
    progress: int = 0
    steps: List[PipelineStepModel] = []
    script_word_count: int = 0
    result_data: dict = {}
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}
