"""Pydantic request/response models for API input validation."""
from pydantic import BaseModel, Field, validator
from typing import Optional, List


class GenerateScriptRequest(BaseModel):
    topic: str = Field(..., min_length=3, max_length=300, description="Video topic")
    duration_mins: int = Field(default=12, ge=3, le=60, description="Video duration in minutes")
    language: str = Field(default="en", pattern=r"^[a-z]{2}$")
    style: str = Field(default="educational", description="Script style")

    @validator("topic")
    def topic_no_injection(cls, v):
        dangerous = ["<script", "javascript:", "DROP TABLE", "DELETE FROM", "INSERT INTO"]
        if any(x.lower() in v.lower() for x in dangerous):
            raise ValueError("Invalid characters detected in topic")
        return v.strip()


class OptimizeSeoRequest(BaseModel):
    title: str = Field(..., min_length=5, max_length=200, description="Video title to optimize")
    description: Optional[str] = Field(default="", max_length=5000)
    keywords: Optional[List[str]] = Field(default=[])

    @validator("title")
    def title_clean(cls, v):
        return v.strip()


class PipelineRunRequest(BaseModel):
    topic: Optional[str] = Field(default=None, max_length=300)
    auto_upload: bool = Field(default=False)
    shorts: bool = Field(default=True)
    lang: str = Field(default="en", max_length=10)
    style: str = Field(default="motion", max_length=20)
    model: Optional[str] = Field(default="qwen3:8b", max_length=80)

    @validator("topic")
    def topic_clean(cls, v):
        if v:
            return v.strip()
        return v


class AffiliateApproveRequest(BaseModel):
    approved_product_ids: List[str] = Field(..., min_length=1)


class CalendarGenerateRequest(BaseModel):
    days: int = Field(default=30, ge=7, le=90)
    niche: str = Field(default="tech", max_length=50)
    upload_frequency: int = Field(default=3, ge=1, le=7, description="Videos per week")


class VoiceCommandRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=500)
    language: str = Field(default="en")


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=100)
    password: Optional[str] = Field(default=None, min_length=6, max_length=100)


class GoogleAuthRequest(BaseModel):
    code: str = Field(..., min_length=10, description="Google OAuth authorization code")
    redirect_uri: Optional[str] = None


class BiometricAuthRequest(BaseModel):
    """For WebAuthn face/fingerprint authentication."""
    credential_id: str = Field(..., description="WebAuthn credential ID")
    authenticator_data: str = Field(..., description="Base64 authenticator data")
    client_data_json: str = Field(..., description="Base64 client data JSON")
    signature: str = Field(..., description="Base64 signature")
    user_email: Optional[str] = None


class BiometricRegisterRequest(BaseModel):
    """For registering a new biometric credential."""
    email: str = Field(..., min_length=5)
    credential_id: str = Field(...)
    public_key: str = Field(..., description="Base64 encoded public key")
    attestation: Optional[str] = None


class VoiceEnrollRequest(BaseModel):
    """For enrolling voice print."""
    email: str = Field(..., min_length=5)
    voice_sample_base64: str = Field(..., description="Base64 encoded voice sample WAV")


# ── Drive Pipeline Models ────────────────────────────────────────────────────

class DriveQueueRequest(BaseModel):
    """Generate queue for a specific date."""
    target_date: Optional[str] = Field(default=None, description="YYYY-MM-DD format")

    @validator("target_date")
    def validate_date(cls, v):
        if v:
            try:
                from datetime import date
                date.fromisoformat(v)
            except ValueError:
                raise ValueError("Date must be in YYYY-MM-DD format")
        return v


class DriveScheduleUpdateRequest(BaseModel):
    """Update scheduling configuration."""
    daily_uploads: Optional[int] = Field(default=None, ge=1, le=10)
    upload_times: Optional[List[str]] = Field(default=None, description="List of HH:MM times")
    default_privacy: Optional[str] = Field(default=None, pattern=r"^(public|unlisted|private)$")

    @validator("upload_times")
    def validate_times(cls, v):
        if v:
            for t in v:
                parts = t.split(":")
                if len(parts) != 2 or not parts[0].isdigit() or not parts[1].isdigit():
                    raise ValueError(f"Invalid time format: {t}")
                h, m = int(parts[0]), int(parts[1])
                if not (0 <= h <= 23 and 0 <= m <= 59):
                    raise ValueError(f"Time out of range: {t}")
        return v


class DriveVideoMetadataRequest(BaseModel):
    """Edit video metadata before upload."""
    title: Optional[str] = Field(default=None, max_length=100)
    description: Optional[str] = Field(default=None, max_length=5000)
    tags: Optional[List[str]] = Field(default=None)
    privacy: Optional[str] = Field(default=None, pattern=r"^(public|unlisted|private)$")
    scheduled_time: Optional[str] = Field(default=None, description="HH:MM format")


class DriveUploadRequest(BaseModel):
    """Manual single upload request."""
    file_id: str = Field(..., description="Google Drive file ID")
    title: Optional[str] = Field(default=None, max_length=100)
    description: Optional[str] = Field(default=None, max_length=5000)
    tags: Optional[List[str]] = Field(default=None)
    privacy: Optional[str] = Field(default=None, pattern=r"^(public|unlisted|private)$")

