"""User data models for authentication and profile."""
from pydantic import BaseModel, Field, EmailStr
from typing import Optional
from datetime import datetime


class UserCreate(BaseModel):
    email: str = Field(..., min_length=5, max_length=100)
    display_name: str = Field(..., min_length=1, max_length=100)
    avatar_url: Optional[str] = ""
    google_id: Optional[str] = None


class UserInDB(BaseModel):
    email: str
    display_name: str
    avatar_url: str = ""
    google_id: Optional[str] = None
    hashed_password: Optional[str] = None
    biometric_enrolled: bool = False
    biometric_credential_id: Optional[str] = None
    voice_print_enrolled: bool = False
    voice_print_data: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = None
    is_active: bool = True

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class UserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    avatar_url: str = ""
    google_id: Optional[str] = None
    biometric_enrolled: bool = False
    voice_print_enrolled: bool = False
    created_at: str
    last_login: Optional[str] = None


class TokenData(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 86400  # 24 hours in seconds
    user: UserResponse
