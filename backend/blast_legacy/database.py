"""
Blast - MongoDB Connection Layer
Uses Motor (async MongoDB driver) to connect to MongoDB Atlas.
Provides dependency injection via get_db() for all routers.
"""
import os
import sys
import logging
from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv()

# Force UTF-8 output on Windows to prevent UnicodeEncodeError
# Removing sys.stdout wrapping as it causes "I/O operation on closed file" with uvicorn.

logger = logging.getLogger("blast.database")

# Global client & db references
_client: AsyncIOMotorClient = None
_db = None


async def connect_to_mongodb():
    """Initialize MongoDB connection on app startup."""
    global _client, _db

    mongo_uri = os.getenv(
        "MONGODB_URI",
        "mongodb://localhost:27017/blast"
    )
    db_name = os.getenv("MONGODB_DB_NAME", "blast")

    try:
        _client = AsyncIOMotorClient(
            mongo_uri,
            maxPoolSize=20,
            minPoolSize=5,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000,
        )
        # Force a connection test
        await _client.admin.command("ping")
        _db = _client[db_name]

        # Create indexes for performance
        await _create_indexes()

        logger.info("[Database] Connected to MongoDB - %s", db_name)
        print(f"[Database] Connected to MongoDB - {db_name}")
    except Exception as e:
        logger.error("[Database] MongoDB connection failed: %s", e)
        print(f"[Database] MongoDB connection failed: {e}")
        print("[Database] Running without database - data will NOT persist!")
        _db = None


async def _create_indexes():
    """Create database indexes for frequently queried fields."""
    if _db is None:
        return
    try:
        await _db.users.create_index("email", unique=True)
        await _db.users.create_index("google_id")
        await _db.videos.create_index("youtube_video_id")
        await _db.videos.create_index("channel_id")
        await _db.pipeline_runs.create_index("status")
        await _db.pipeline_runs.create_index("created_at")
        await _db.video_affiliates.create_index("video_id")
        await _db.content_calendar.create_index("user_email")
        await _db.notifications.create_index([("user_email", 1), ("created_at", -1)])
        await _db.analytics_cache.create_index("cache_key", unique=True)
        await _db.analytics_cache.create_index("expires_at", expireAfterSeconds=0)
        await _db.repurposed_content.create_index([("video_id", 1), ("type", 1)])
        await _db.scripts.create_index([("user_email", 1), ("created_at", -1)])
        logger.info("[Database] Indexes created successfully")
    except Exception as e:
        logger.warning("[Database] Index creation warning: %s", e)


async def close_mongodb():
    """Gracefully close MongoDB connection on app shutdown."""
    global _client, _db
    if _client:
        _client.close()
        _client = None
        _db = None
        logger.info("[Database] MongoDB connection closed")
        print("[Database] MongoDB connection closed")


def get_db():
    """
    Dependency injection - use in FastAPI routes: db = Depends(get_db)
    Raises HTTP 503 (not 500) if database is unavailable.
    """
    if _db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service unavailable. Check MongoDB connection.",
        )
    return _db


def get_db_optional():
    """Returns db or None - for endpoints that can work without DB."""
    return _db
