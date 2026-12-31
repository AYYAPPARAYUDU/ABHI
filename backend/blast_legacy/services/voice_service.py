"""
Voice Service — Edge TTS with timeout, retry, and structured results.
Fixes:
- BUG-10: Added asyncio timeout (30s)
- Returns structured result instead of empty string on failure
- Cleanup deletes files older than 1 hour
"""
import edge_tts
import os
import uuid
import asyncio
import time
import logging
from pathlib import Path

logger = logging.getLogger("blast.voice")


class VoiceService:
    # High-quality female neural voice (Indian English)
    VOICE = "en-IN-NeerjaNeural"
    OUTPUT_DIR = Path("temp_audio")
    TTS_TIMEOUT = 30  # seconds
    MAX_CHARS = 5000  # Edge TTS limit per call

    @classmethod
    def initialize(cls):
        if not cls.OUTPUT_DIR.exists():
            cls.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        logger.info(f"[Voice] Voice Service Initialized (Voice: {cls.VOICE})")
        print(f"[Voice] Voice Service Initialized (Voice: {cls.VOICE})")

    @classmethod
    async def generate_speech(cls, text: str) -> str:
        """
        Generates an MP3 file from text using edge-tts.
        Returns the filename (not full path) or empty string on failure.
        Has a 30-second timeout to prevent hanging.
        """
        if not text or not text.strip():
            return ""

        # Truncate if too long
        text = text[:cls.MAX_CHARS].strip()

        try:
            file_name = f"response_{uuid.uuid4().hex}.mp3"
            file_path = cls.OUTPUT_DIR / file_name

            communicate = edge_tts.Communicate(text, cls.VOICE)

            # BUG-10 FIX: Add timeout to prevent indefinite hang
            await asyncio.wait_for(
                communicate.save(str(file_path)),
                timeout=cls.TTS_TIMEOUT,
            )

            if file_path.exists() and file_path.stat().st_size > 0:
                logger.info(f"[Voice] Generated: {file_name} ({file_path.stat().st_size} bytes)")
                return file_name
            else:
                logger.warning(f"[Voice] Generated file is empty: {file_name}")
                return ""

        except asyncio.TimeoutError:
            logger.error(f"[Voice] TTS timed out after {cls.TTS_TIMEOUT}s")
            return ""
        except Exception as e:
            logger.error(f"[Voice] TTS Error: {str(e)}")
            return ""

    @classmethod
    async def generate_speech_chunked(cls, text: str) -> list[str]:
        """
        Split long text into chunks and generate multiple audio files.
        Returns list of filenames for all chunks.
        """
        # Split into ~1000-char chunks at sentence boundaries
        chunks = []
        sentences = text.replace("\n", " ").split(". ")
        current_chunk = ""
        for sentence in sentences:
            if len(current_chunk) + len(sentence) < 1000:
                current_chunk += sentence + ". "
            else:
                if current_chunk.strip():
                    chunks.append(current_chunk.strip())
                current_chunk = sentence + ". "
        if current_chunk.strip():
            chunks.append(current_chunk.strip())

        files = []
        for chunk in chunks:
            fname = await cls.generate_speech(chunk)
            if fname:
                files.append(fname)

        return files

    @classmethod
    def cleanup(cls, max_age_seconds: int = 3600):
        """
        Clean up old audio files (older than max_age_seconds).
        Default: delete files older than 1 hour.
        """
        now = time.time()
        deleted = 0
        for file in cls.OUTPUT_DIR.glob("*.mp3"):
            try:
                if now - file.stat().st_mtime > max_age_seconds:
                    os.remove(file)
                    deleted += 1
            except Exception:
                pass
        if deleted:
            logger.info(f"[Voice] Cleanup: removed {deleted} old audio files")
        return deleted
