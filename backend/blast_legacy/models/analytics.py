"""Analytics data models for caching and historical tracking."""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class AnalyticsCacheEntry(BaseModel):
    cache_key: str
    data: dict
    source: str = "youtube_api"
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime = Field(default_factory=datetime.utcnow)


class DailyChannelAnalytics(BaseModel):
    channel_id: str
    date: str  # YYYY-MM-DD
    views: int = 0
    watch_time_minutes: float = 0.0
    subscribers_gained: int = 0
    subscribers_lost: int = 0
    estimated_revenue: float = 0.0
    estimated_revenue_inr: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)


class DailyVideoAnalytics(BaseModel):
    video_id: str
    date: str  # YYYY-MM-DD
    views: int = 0
    watch_time_minutes: float = 0.0
    avg_view_duration_seconds: float = 0.0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    impressions: int = 0
    ctr: float = 0.0
    created_at: datetime = Field(default_factory=datetime.utcnow)
