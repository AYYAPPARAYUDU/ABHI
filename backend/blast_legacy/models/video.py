"""Video and Script data models."""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class ScriptSection(BaseModel):
    name: str
    timestamp: str
    content: str


class ScriptCreate(BaseModel):
    topic_id: Optional[str] = None
    script_text: str
    duration_estimate_sec: int = 720
    titles: List[str] = []
    description: str = ""
    tags: List[str] = []
    sections: List[ScriptSection] = []


class ScriptInDB(ScriptCreate):
    status: str = "draft"  # draft, generated, approved, rejected
    created_at: datetime = Field(default_factory=datetime.utcnow)
    user_email: str = ""


class VideoCreate(BaseModel):
    channel_id: str
    youtube_video_id: Optional[str] = None
    script_id: Optional[str] = None
    title: str
    description: str = ""
    thumbnail_url: str = ""
    tags: List[str] = []


class VideoInDB(VideoCreate):
    status: str = "draft"  # draft, rendering, rendered, uploading, published, failed
    published_at: Optional[datetime] = None
    file_url: str = ""
    views: int = 0
    likes: int = 0
    comments: int = 0
    affiliate_products: List[str] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    user_email: str = ""
