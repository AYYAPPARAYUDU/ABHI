"""
ABHI Neural Text-to-Speech (TTS) Voice Synthesis Service.
Ultra-Realistic Human Intonation via Kokoro-82M (Hugging Face) & Microsoft Edge Neural Speech.
Provides distinct persona voices for each LLM personality and multi-language fluency (English, Telugu, Hindi, Tamil).
"""

import os
import sys
import time
import re
import io
import math
import hashlib
import asyncio
import ctypes
import soundfile as sf
import numpy as np
from typing import Optional, AsyncGenerator, Dict, Tuple, List
from pydantic import BaseModel
from backend.app.core.config import settings
from backend.app.core.logging import logger

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
site_pkgs = os.path.join(PROJECT_ROOT, ".venv", "Lib", "site-packages")
if site_pkgs not in sys.path:
    sys.path.insert(0, site_pkgs)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
AUDIO_CACHE_DIR = os.path.join(PROJECT_ROOT, "project_data", "audio_cache")
KOKORO_MODEL_PATH = os.path.join(PROJECT_ROOT, "project_data", "models", "kokoro", "kokoro-v1.0.onnx")
KOKORO_VOICES_PATH = os.path.join(PROJECT_ROOT, "project_data", "models", "kokoro", "voices-v1.0.bin")
os.makedirs(AUDIO_CACHE_DIR, exist_ok=True)


class SpeechSynthesisResult(BaseModel):
    audio_base64: str = ""
    audio_bytes: bytes = b""
    sample_rate: int = 24000
    audio_format: str = "wav"
    format: str = "wav"
    duration_seconds: float = 1.0
    engine_used: str = "kokoro_neural"
    is_online_fallback: bool = False


# Alias
SynthesisResult = SpeechSynthesisResult


def pcm_to_wav(
    pcm_bytes: bytes,
    sample_rate: int = 24000,
    channels: int = 1,
    bits_per_sample: int = 16
) -> bytes:
    """Wraps raw 16-bit PCM bytes with a standard 44-byte RIFF WAV header for universal browser playback."""
    byte_rate = sample_rate * channels * (bits_per_sample // 8)
    block_align = channels * (bits_per_sample // 8)
    data_size = len(pcm_bytes)
    total_size = 36 + data_size

    header = bytearray(b"RIFF")
    header.extend(total_size.to_bytes(4, "little"))
    header.extend(b"WAVEfmt ")
    header.extend((16).to_bytes(4, "little"))
    header.extend((1).to_bytes(2, "little"))
    header.extend(channels.to_bytes(2, "little"))
    header.extend(sample_rate.to_bytes(4, "little"))
    header.extend(byte_rate.to_bytes(4, "little"))
    header.extend(block_align.to_bytes(2, "little"))
    header.extend(bits_per_sample.to_bytes(2, "little"))
    header.extend(b"data")
    header.extend(data_size.to_bytes(4, "little"))
    return bytes(header) + pcm_bytes


def clean_tts_text(text: str) -> str:
    """Sanitize raw text, removing codeblocks, markdown symbols, brackets, URLs, and excessive whitespace."""
    if not text:
        return ""
    cleaned = re.sub(r'```[\s\S]*?```', '', text)
    cleaned = re.sub(r'`[^`]*`', '', cleaned)
    cleaned = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', cleaned)
    cleaned = re.sub(r'\[\d+\]', '', cleaned)
    cleaned = re.sub(r'[*_~#>-]', ' ', cleaned)
    cleaned = re.sub(r'https?://\S+|www\.\S+', 'website link', cleaned)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned


def conversationalize_and_split(text: str) -> List[str]:
    """
    Transforms written formal text into natural conversational phrasing.
    1. Removes markdown, URLs, code blocks, bullet points.
    2. Splits cleanly at sentence boundaries before acronym expansion so abbreviations don't fragment.
    3. Expands technical acronyms (LLM -> L L M, RTX 5050 -> R T X 50 50, RAM -> ram, etc.).
    4. Applies conversational contractions (I am -> I'm, I will -> I'll, etc.).
    5. Phonetically tunes Indian proper nouns and affectionate terms (Mamu -> Maamoo, Namaste -> Namastay, Abhi -> Abbi).
    6. Smooths colons, dashes, and em-dashes into conversational breathing pauses.
    """
    if not text:
        return []

    # Strip codeblocks & markdown
    t = re.sub(r'```[\s\S]*?```', '', text)
    t = re.sub(r'`[^`]*`', '', t)
    t = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', t)
    t = re.sub(r'\[\d+\]', '', t)
    t = re.sub(r'[*_~#>]', ' ', t)
    t = re.sub(r'https?://\S+|www\.\S+', 'link', t)

    # Split into sentences before acronym expansion
    raw_clauses = re.split(r'(?<=[.!?])\s+', t)

    def process_clause(s: str) -> str:
        # Technical acronyms & initialisms (spaced for clear phonetic pronunciation)
        acronyms = [
            (r'\bLLMs\b', 'L L M s'),
            (r'\bLLM\b', 'L L M'),
            (r'\bAPIs\b', 'A P I s'),
            (r'\bAPI\b', 'A P I'),
            (r'\bUIs\b', 'U I s'),
            (r'\bUI\b', 'U I'),
            (r'\bUX\b', 'U X'),
            (r'\bOS\b', 'O S'),
            (r'\bCPUs\b', 'C P U s'),
            (r'\bCPU\b', 'C P U'),
            (r'\bGPUs\b', 'G P U s'),
            (r'\bGPU\b', 'G P U'),
            (r'\bVRAM\b', 'V-ram'),
            (r'\bRAM\b', 'ram'),
            (r'\bRAG\b', 'rag'),
            (r'\bSQL\b', 'sequel'),
            (r'\bWAL\b', 'wal'),
            (r'\bAST\b', 'A S T'),
            (r'\bPIDs\b', 'P I D s'),
            (r'\bPID\b', 'P I D'),
            (r'\bTTS\b', 'T T S'),
            (r'\bSTT\b', 'S T T'),
            (r'\bGB\b', 'gigabytes'),
            (r'\bMB\b', 'megabytes'),
            (r'\bGHz\b', 'gigahertz'),
            (r'\bMHz\b', 'megahertz'),
            (r'\bkHz\b', 'kilohertz'),
            (r'\bHz\b', 'hertz'),
        ]
        for pattern, repl in acronyms:
            s = re.sub(pattern, repl, s, flags=re.IGNORECASE)

        # Hardware models (RTX 5050 -> R T X 50 50)
        s = re.sub(r'\bRTX\s*(\d{2})(\d{2})\b', r'R T X \1 \2', s, flags=re.IGNORECASE)
        s = re.sub(r'\bGTX\s*(\d{2})(\d{2})\b', r'G T X \1 \2', s, flags=re.IGNORECASE)

        # Conversational contractions
        contractions = [
            (r'\bI am\b', "I'm"),
            (r'\bI will\b', "I'll"),
            (r'\bI would\b', "I'd"),
            (r'\bI have\b', "I've"),
            (r'\bYou are\b', "You're"),
            (r'\bYou will\b', "You'll"),
            (r'\bIt is\b', "It's"),
            (r'\bThat is\b', "That's"),
            (r'\bThere is\b', "There's"),
            (r'\bWe are\b', "We're"),
            (r'\bWe will\b', "We'll"),
            (r'\bDo not\b', "Don't"),
            (r'\bCannot\b', "Can't"),
            (r'\bCould not\b', "Couldn't"),
            (r'\bWould not\b', "Wouldn't"),
            (r'\bShould not\b', "Shouldn't"),
        ]
        for pattern, repl in contractions:
            s = re.sub(pattern, repl, s, flags=re.IGNORECASE)

        # Indian Names & Affectionate terms phonetic tuning
        s = re.sub(r'\bMamu\b', 'Maamoo', s, flags=re.IGNORECASE)
        s = re.sub(r'\bBhai\b', 'Bhaai', s, flags=re.IGNORECASE)
        s = re.sub(r'\bAbhi\b', 'Abbi', s, flags=re.IGNORECASE)
        s = re.sub(r'\bNamaste\b', 'Namastay', s, flags=re.IGNORECASE)

        # Punctuation smoothing
        s = re.sub(r'\s*[:—–]\s*', ', ', s)
        s = re.sub(r'\s+-\s+', ', ', s)
        s = re.sub(r'\s+', ' ', s).strip()
        return s

    clauses = [process_clause(c) for c in raw_clauses if c.strip()]
    return clauses


class TextToSpeechEngine:
    """
    SOTA Human-Realism Neural Voice Synthesis Engine.
    
    1. Kokoro-82M ONNX:
       Ultra-natural human breathing, emotional cadences, warm vocal textures, zero robotic drone.
       - ABHI Brother / Default: "am_adam" (Deep, confident, friendly brotherly warmth)
       - JARVIS British Intelligence: "bm_george" / "bm_lewis" (Refined British executive cadence)
       - FRIDAY British/Irish Assistant: "bf_emma" / "bf_isabella" (Warm, articulate female companion)
       - SARA / EMILY Female Companion: "af_bella" / "af_sarah" (Expressive natural American human voice)
       - MICHAEL / PUCK Casual Buddy: "am_michael" / "am_puck" (Relaxed conversational buddy tone)

    2. Edge Neural Fallback:
       - Telugu: "te-IN-MohanNeural" / "te-IN-ShrutiNeural"
       - Hindi: "hi-IN-MadhurNeural" / "hi-IN-SwaraNeural"
       - Tamil: "ta-IN-ValluvarNeural" / "ta-IN-PallaviNeural"
    """

    KOKORO_VOICES: Dict[str, str] = {
        # Core Personas
        "abhi": "am_adam",         # ABHI: Personal brotherly companion (Male, warm, confident)
        "mamu": "am_adam",         # Dedicated brotherly address to Mamu
        "jarvis": "bm_george",     # JARVIS: British gentleman commander
        "friday": "bf_emma",       # FRIDAY: British articulate assistant
        "companion": "af_bella",   # Friendly female companion
        "friend": "am_michael",    # Casual relaxed buddy
        "critic": "bm_lewis",      # QA Critic & Decomposer
        "commander": "am_adam",    # Task Commander
        "researcher": "af_sarah",  # Deep Researcher
        
        # Kokoro direct voice IDs
        "am_adam": "am_adam",
        "am_michael": "am_michael",
        "am_puck": "am_puck",
        "af_bella": "af_bella",
        "af_sarah": "af_sarah",
        "af_nicole": "af_nicole",
        "af_sky": "af_sky",
        "bf_emma": "bf_emma",
        "bf_isabella": "bf_isabella",
        "bm_george": "bm_george",
        "bm_lewis": "bm_lewis",
    }

    EDGE_REGIONAL_VOICES: Dict[str, str] = {
        "telugu": "te-IN-MohanNeural",
        "telugu_female": "te-IN-ShrutiNeural",
        "hindi": "hi-IN-MadhurNeural",
        "hindi_female": "hi-IN-SwaraNeural",
        "tamil": "ta-IN-ValluvarNeural",
        "tamil_female": "ta-IN-PallaviNeural",
        "english_in": "en-IN-PrabhatNeural",
    }

    def __init__(self):
        self._memory_cache: Dict[str, bytes] = {}
        self.winmm = ctypes.windll.winmm
        self._is_playing = False
        self._playback_lock = asyncio.Lock()
        self._kokoro = None
        self._kokoro_failed = False
        self._persona_blends: Dict[str, np.ndarray] = {}
        self._init_kokoro()
        self._load_cached_prompts()

    def _init_kokoro(self) -> None:
        """Initializes Kokoro-82M ONNX model and pre-computes conversational persona voice blends."""
        try:
            if os.path.exists(KOKORO_MODEL_PATH) and os.path.exists(KOKORO_VOICES_PATH):
                from kokoro_onnx import Kokoro
                logger.info(f"Loading Kokoro-82M Human Voice Model from {KOKORO_MODEL_PATH}...")
                self._kokoro = Kokoro(KOKORO_MODEL_PATH, KOKORO_VOICES_PATH)
                logger.info(f"Kokoro-82M active with {len(self._kokoro.voices)} high-fidelity human voices.")

                # Pre-compute realistic conversational persona blends
                # Blending style tensors avoids flat audiobook monotone and injects warm human speech rhythm
                try:
                    v_adam = self._kokoro.get_voice_style("am_adam")
                    v_michael = self._kokoro.get_voice_style("am_michael")
                    v_george = self._kokoro.get_voice_style("bm_george")
                    v_lewis = self._kokoro.get_voice_style("bm_lewis")
                    v_emma = self._kokoro.get_voice_style("bf_emma")
                    v_isabella = self._kokoro.get_voice_style("bf_isabella")
                    v_bella = self._kokoro.get_voice_style("af_bella")
                    v_sarah = self._kokoro.get_voice_style("af_sarah")
                    v_nicole = self._kokoro.get_voice_style("af_nicole")

                    # ABHI / Brotherly Co-pilot: Deep warmth + friendly colloquial cadence
                    self._persona_blends["abhi"] = (0.62 * v_adam + 0.38 * v_michael).astype(np.float32)
                    self._persona_blends["mamu"] = (0.62 * v_adam + 0.38 * v_michael).astype(np.float32)
                    self._persona_blends["friend"] = (0.40 * v_adam + 0.60 * v_michael).astype(np.float32)

                    # JARVIS: British gentleman commander with crisp articulation
                    self._persona_blends["jarvis"] = (0.70 * v_george + 0.30 * v_lewis).astype(np.float32)
                    self._persona_blends["commander"] = (0.70 * v_george + 0.30 * v_lewis).astype(np.float32)

                    # FRIDAY: Warm, articulate British/Irish companion
                    self._persona_blends["friday"] = (0.65 * v_emma + 0.35 * v_isabella).astype(np.float32)

                    # Companion / Bella: Natural, expressive conversational female tone
                    self._persona_blends["companion"] = (0.60 * v_bella + 0.40 * v_sarah).astype(np.float32)

                    # Critic: Analytical, sharp QA auditor
                    self._persona_blends["critic"] = (0.80 * v_lewis + 0.20 * v_adam).astype(np.float32)

                    # Researcher: Calm, thoughtful cadence
                    self._persona_blends["researcher"] = (0.70 * v_sarah + 0.30 * v_nicole).astype(np.float32)
                    logger.info("Conversational persona voice style blends calibrated.")
                except Exception as blend_err:
                    logger.warning(f"Voice blending note: {blend_err}")
            else:
                logger.warning("Kokoro model files not found, defaulting to Edge-TTS neural engine.")
        except Exception as e:
            logger.error(f"Kokoro initialization failed: {e}")
            self._kokoro_failed = True

    def _get_cache_key(self, text: str, voice: str, rate_str: str) -> str:
        raw = f"{text.strip().lower()}|{voice.lower()}|{rate_str}"
        return hashlib.md5(raw.encode("utf-8")).hexdigest()

    def _load_cached_prompts(self) -> None:
        """Pre-load frequent audio caches from disk into memory for sub-millisecond retrieval."""
        try:
            for fname in os.listdir(AUDIO_CACHE_DIR):
                if fname.endswith(".wav") or fname.endswith(".mp3"):
                    fpath = os.path.join(AUDIO_CACHE_DIR, fname)
                    with open(fpath, "rb") as f:
                        self._memory_cache[fname[:-4]] = f.read()
            if self._memory_cache:
                logger.info(f"Loaded {len(self._memory_cache)} cached neural audio utterances into RAM.")
        except Exception as e:
            logger.debug(f"Audio cache pre-load note: {e}")

    def is_regional_text(self, text: str) -> Optional[str]:
        """Detect Telugu, Hindi, or Tamil unicode blocks."""
        if any("\u0C00" <= c <= "\u0C7F" for c in text):
            return "te-IN-MohanNeural"  # Telugu
        if any("\u0900" <= c <= "\u097F" for c in text):
            return "hi-IN-MadhurNeural"  # Hindi
        if any("\u0B80" <= c <= "\u0BFF" for c in text):
            return "ta-IN-ValluvarNeural"  # Tamil
        return None

    def _synthesize_kokoro(self, clean_text: str, voice_key: str, speed: float = 1.0) -> Optional[bytes]:
        """Synthesize ultra-realistic human conversational speech with blended styles and breath pauses."""
        if not self._kokoro:
            return None
        try:
            v_key = voice_key.lower()
            voice_style = self._persona_blends.get(v_key)
            if voice_style is None:
                kokoro_voice = self.KOKORO_VOICES.get(v_key, "am_adam")
                voice_style = self._kokoro.get_voice_style(kokoro_voice)

            # Language selection for Kokoro (en-gb for British personas, en-us for others)
            is_british = v_key in ("jarvis", "friday", "critic") or (isinstance(voice_style, str) and voice_style.startswith("b"))
            lang = "en-gb" if is_british else "en-us"

            clauses = conversationalize_and_split(clean_text)
            if not clauses:
                return None

            audio_segments = []
            sample_rate = 24000
            pause_180ms = np.zeros(int(sample_rate * 0.18), dtype=np.float32)

            for i, clause in enumerate(clauses):
                # Subtle conversational speed cadence variation per clause
                clause_speed = max(0.7, min(1.6, speed * (1.04 if i % 2 == 0 else 1.01)))
                samples, sr = self._kokoro.create(clause, voice=voice_style, speed=clause_speed, lang=lang)
                audio_segments.append(samples)
                if i < len(clauses) - 1:
                    audio_segments.append(pause_180ms)

            full_audio = np.concatenate(audio_segments) if len(audio_segments) > 1 else audio_segments[0]
            buf = io.BytesIO()
            sf.write(buf, full_audio, sample_rate, format="WAV")
            return buf.getvalue()
        except Exception as e:
            logger.warning(f"Kokoro conversational synthesis error ({e}), falling back to Edge-TTS")
            return None
        except Exception as e:
            logger.warning(f"Kokoro synthesis error ({e}), falling back to Edge-TTS")
            return None

    async def _synthesize_edge(self, clean_text: str, voice: str, rate: float = 1.0) -> bytes:
        """Edge Neural TTS fallback."""
        try:
            import edge_tts
            rate_pct = int(round((rate - 1.0) * 100))
            rate_str = f"+{rate_pct}%" if rate_pct >= 0 else f"{rate_pct}%"
            communicate = edge_tts.Communicate(clean_text, voice, rate=rate_str)
            audio_bytes = bytearray()
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_bytes.extend(chunk["data"])
            return bytes(audio_bytes)
        except Exception as e:
            logger.warning(f"Edge-TTS synthesis error: {e}")
            return b""

    async def synthesize(
        self,
        text: str,
        voice: str = "abhi",
        rate: float = 1.0,
        speed: float = 1.0,
        force_backend: Optional[str] = None
    ) -> SpeechSynthesisResult:
        """
        Synthesizes text into ultra-realistic natural human audio.
        Uses Kokoro-82M for real human warmth, intonation, and phrasing; falls back to Edge-TTS for Indian regional scripts.
        """
        import base64
        clean = clean_tts_text(text)
        if not clean:
            return SpeechSynthesisResult(duration_seconds=0.0)

        effective_rate = rate if rate != 1.0 else speed
        cache_key = self._get_cache_key(clean, voice, f"{effective_rate:.2f}")

        # Check in-memory cache
        if cache_key in self._memory_cache:
            cached_bytes = self._memory_cache[cache_key]
            is_wav = cached_bytes[:4] == b"RIFF"
            fmt = "wav" if is_wav else "mp3"
            return SpeechSynthesisResult(
                audio_base64=base64.b64encode(cached_bytes).decode("utf-8"),
                audio_bytes=cached_bytes,
                sample_rate=24000,
                audio_format=fmt,
                format=fmt,
                duration_seconds=max(0.6, len(clean.split()) / 2.5),
                engine_used="cache"
            )

        # 1. Regional Language Check (Telugu, Hindi, Tamil) -> Edge Neural
        regional_voice = self.is_regional_text(clean)
        if regional_voice or voice in self.EDGE_REGIONAL_VOICES:
            edge_v = regional_voice or self.EDGE_REGIONAL_VOICES[voice]
            audio_bytes = await self._synthesize_edge(clean, edge_v, rate=effective_rate)
            if audio_bytes:
                self._memory_cache[cache_key] = audio_bytes
                return SpeechSynthesisResult(
                    audio_base64=base64.b64encode(audio_bytes).decode("utf-8"),
                    audio_bytes=audio_bytes,
                    sample_rate=24000,
                    audio_format="mp3",
                    format="mp3",
                    duration_seconds=max(0.6, round(len(clean.split()) / 2.5, 2)),
                    engine_used="edge_neural_regional"
                )

        # 2. Kokoro-82M Ultra-Realistic Human Synthesis (English conversational & persona voices)
        if not force_backend or force_backend == "kokoro":
            wav_bytes = self._synthesize_kokoro(clean, voice_key=voice, speed=effective_rate)
            if wav_bytes:
                self._memory_cache[cache_key] = wav_bytes
                # Persist to audio cache directory
                try:
                    fpath = os.path.join(AUDIO_CACHE_DIR, f"{cache_key}.wav")
                    with open(fpath, "wb") as f:
                        f.write(wav_bytes)
                except Exception:
                    pass

                return SpeechSynthesisResult(
                    audio_base64=base64.b64encode(wav_bytes).decode("utf-8"),
                    audio_bytes=wav_bytes,
                    sample_rate=24000,
                    audio_format="wav",
                    format="wav",
                    duration_seconds=max(0.6, round(len(clean.split()) / 2.8, 2)),
                    engine_used="kokoro_human_neural"
                )

        # 3. Edge-TTS Fallback
        fallback_voice = self.EDGE_REGIONAL_VOICES.get("english_in", "en-IN-PrabhatNeural")
        edge_bytes = await self._synthesize_edge(clean, fallback_voice, rate=effective_rate)
        if edge_bytes:
            self._memory_cache[cache_key] = edge_bytes
            return SpeechSynthesisResult(
                audio_base64=base64.b64encode(edge_bytes).decode("utf-8"),
                audio_bytes=edge_bytes,
                sample_rate=24000,
                audio_format="mp3",
                format="mp3",
                duration_seconds=max(0.6, round(len(clean.split()) / 2.5, 2)),
                engine_used="edge_neural_fallback"
            )

        # Silent fallback
        wav_empty = pcm_to_wav(b"\x00" * 4800, sample_rate=24000)
        return SpeechSynthesisResult(
            audio_base64=base64.b64encode(wav_empty).decode("utf-8"),
            audio_bytes=wav_empty,
            sample_rate=24000,
            audio_format="wav",
            format="wav",
            duration_seconds=0.2,
            engine_used="silent_fallback"
        )

    def stop_speech(self) -> None:
        """Instant Barge-In Interruption (<5ms). Halts current system audio playback immediately."""
        try:
            self.winmm.mciSendStringW("stop abhi_tts_audio", None, 0, 0)
            self.winmm.mciSendStringW("close abhi_tts_audio", None, 0, 0)
            self._is_playing = False
        except Exception as e:
            logger.debug(f"Stop speech exception: {e}")

    def play_audio_file(self, audio_path: str, block: bool = False) -> None:
        """Plays a WAV or MP3 audio file natively in Windows with instant barge-in support."""
        if not os.path.exists(audio_path):
            return
        self.stop_speech()
        try:
            is_wav = audio_path.endswith(".wav")
            audio_type = "waveaudio" if is_wav else "mpegvideo"
            cmd_open = f'open "{audio_path}" type {audio_type} alias abhi_tts_audio'
            self.winmm.mciSendStringW(cmd_open, None, 0, 0)
            play_mode = "play abhi_tts_audio wait" if block else "play abhi_tts_audio"
            self.winmm.mciSendStringW(play_mode, None, 0, 0)
            self._is_playing = True
        except Exception as e:
            logger.warning(f"Native audio playback failed: {e}")

    def play_text_verbally(self, text: str, voice: str = "abhi", rate: float = 1.0) -> None:
        """Speaks text verbally through the native speaker with Kokoro human voice."""
        clean = clean_tts_text(text)
        if not clean:
            return

        def _worker():
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                res = loop.run_until_complete(self.synthesize(clean, voice=voice, rate=rate))
                loop.close()

                if res.audio_bytes:
                    ext = res.audio_format
                    cache_key = hashlib.md5(f"{clean}|{voice}|{rate}".encode("utf-8")).hexdigest()
                    tmp_path = os.path.join(AUDIO_CACHE_DIR, f"live_{cache_key}.{ext}")
                    with open(tmp_path, "wb") as f:
                        f.write(res.audio_bytes)
                    self.play_audio_file(tmp_path, block=True)
            except Exception as e:
                logger.warning(f"play_text_verbally error: {e}")

        import threading
        t = threading.Thread(target=_worker, daemon=True)
        t.start()


text_to_speech = TextToSpeechEngine()
tts_engine = text_to_speech
