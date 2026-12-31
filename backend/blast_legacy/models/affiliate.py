"""Affiliate marketing data models."""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class AffiliateProduct(BaseModel):
    network: str = "amazon"  # amazon, impact, shareasale, awin, custom
    product_id: str = ""
    product_name: str
    product_url: str = ""
    affiliate_link: str = ""
    commission_rate: float = 0.0  # percentage
    category: str = ""
    relevance_score: float = 0.0  # 0-100
    estimated_conversion_rate: float = 0.0
    price_inr: float = 0.0
    approved: bool = False
    last_updated: datetime = Field(default_factory=datetime.utcnow)


class VideoAffiliates(BaseModel):
    video_id: str
    user_email: str
    products: List[AffiliateProduct] = []
    total_potential_revenue: float = 0.0
    disclosure_added: bool = False
    description_updated: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class AffiliateEarnings(BaseModel):
    user_email: str
    network: str
    total_clicks: int = 0
    total_conversions: int = 0
    total_revenue: float = 0.0
    total_revenue_inr: float = 0.0
    period: str = "monthly"  # daily, weekly, monthly
    date: str = ""
    updated_at: datetime = Field(default_factory=datetime.utcnow)
