"""
LLM Service — 5-Level Fallback Chain for BLAST AI Agent
Priority: Groq (free) → OpenRouter (free) → Gemini (rotation) → g4f → Ollama
Fixes: recursion bug, JSON parsing, g4f API update, provider chain ordering.
"""
import os
import subprocess
import logging
import asyncio
import httpx
from typing import Optional

import google.generativeai as genai
from dotenv import load_dotenv

try:
    from groq import AsyncGroq
except ImportError:
    AsyncGroq = None

try:
    from g4f.client import AsyncClient as G4FAsyncClient
except ImportError:
    try:
        from g4f.client import Client as G4FSyncClient
        G4FAsyncClient = None
    except ImportError:
        G4FAsyncClient = None
        G4FSyncClient = None

load_dotenv()
logger = logging.getLogger("blast.llm")


def _strip_json_fences(text: str) -> str:
    """Reliably strip markdown code fences from LLM JSON responses."""
    text = text.strip()
    if "```" in text:
        parts = text.split("```")
        # parts[0] is before first fence, parts[1] is inside, parts[2] is after
        if len(parts) >= 3:
            inner = parts[1]
            # Remove language hint (json, python, etc.)
            if "\n" in inner:
                inner = inner[inner.index("\n"):].strip()
            return inner.strip()
        elif len(parts) == 2:
            return parts[1].strip()
    return text


class LLMService:
    # Gemini state
    gemini_model = None
    gemini_keys: list = []
    gemini_key_index: int = 0
    _gemini_exhausted: bool = False

    # Groq state
    _groq_client: Optional[object] = None
    _groq_models = [
        "llama-3.1-8b-instant",
        "mixtral-8x7b-32768",
        "gemma2-9b-it",
        "llama3-8b-8192",
    ]
    _groq_model_index: int = 0

    # OpenRouter free models (no cost)
    _openrouter_free_models = [
        "deepseek/deepseek-chat:free",
        "meta-llama/llama-3.1-8b-instruct:free",
        "google/gemma-3-1b-it:free",
        "mistralai/mistral-7b-instruct:free",
        "openchat/openchat-7b:free",
    ]

    _max_retries: int = 2

    SYSTEM_PROMPT = (
        "You are Krishna, an advanced AI Agent built by ABHI for the BLAST YouTube channel. "
        "You have a professional, sophisticated female persona. "
        "You manage BLAST channel analytics, content pipeline, and earnings. "
        "Always refer to yourself as Krishna."
    )

    # ── Initialization ──────────────────────────────────────────────────────────

    @classmethod
    def initialize(cls):
        """Initialize all LLM providers at startup."""
        cls._init_groq()
        cls._init_gemini()
        cls._log_status()

    @classmethod
    def _init_groq(cls):
        """Initialize Groq client if API key is available."""
        if AsyncGroq is None:
            logger.warning("[LLM] groq package not installed. Run: pip install groq")
            return
        key = os.getenv("GROQ_API_KEY", "").strip()
        if key:
            cls._groq_client = AsyncGroq(api_key=key)
            logger.info("[LLM] Groq initialized [OK] (FREE - ultra-fast)")
        else:
            logger.warning("[LLM] GROQ_API_KEY not set. Get free key at console.groq.com")

    @classmethod
    def _init_gemini(cls):
        """Initialize Gemini with key rotation support."""
        keys_str = os.getenv("GEMINI_API_KEYS", os.getenv("GEMINI_API_KEY", ""))
        if keys_str:
            cls.gemini_keys = [
                k.strip() for k in keys_str.split(",")
                if k.strip() and "Dummy" not in k and "dummy" not in k
            ]
        if cls.gemini_keys:
            cls._setup_gemini_key(0)
        else:
            logger.warning("[LLM] No Gemini keys. Get free key at aistudio.google.com")

    @classmethod
    def _setup_gemini_key(cls, index: int) -> bool:
        """Configure Gemini with a specific key index. Returns True on success."""
        if index >= len(cls.gemini_keys):
            cls._gemini_exhausted = True
            cls.gemini_model = None
            logger.warning("[LLM] All Gemini keys exhausted")
            return False
        try:
            genai.configure(api_key=cls.gemini_keys[index])
            cls.gemini_model = genai.GenerativeModel(model_name="gemini-1.5-flash")
            cls.gemini_key_index = index
            logger.info(f"[LLM] Gemini ready — Key {index + 1}/{len(cls.gemini_keys)}")
            return True
        except Exception as e:
            logger.error(f"[LLM] Gemini key {index} failed: {e}")
            return cls._setup_gemini_key(index + 1)  # Try next, no recursion risk

    @classmethod
    def _log_status(cls):
        providers = []
        if cls._groq_client:
            providers.append("Groq[OK](free)")
        if os.getenv("OPENROUTER_API_KEY"):
            providers.append("OpenRouter[OK](free)")
        if cls.gemini_model:
            providers.append(f"Gemini[OK]({len(cls.gemini_keys)} keys)")
        if AsyncGroq is None and G4FAsyncClient is None:
            providers.append("g4f[WARN](install groq or g4f)")
        else:
            providers.append("g4f[OK](fallback)")
        providers.append("Ollama(local)")
        logger.info(f"[LLM] Provider chain: {' -> '.join(providers)}")

    # ── Provider Implementations ────────────────────────────────────────────────

    @classmethod
    async def _try_groq(cls, prompt: str, system: str) -> Optional[str]:
        """Try Groq API (FREE, ultra-fast)."""
        if not cls._groq_client:
            return None
        for model in cls._groq_models:
            try:
                messages = []
                if system:
                    messages.append({"role": "system", "content": system})
                messages.append({"role": "user", "content": prompt})
                response = await cls._groq_client.chat.completions.create(
                    model=model,
                    messages=messages,
                    max_tokens=4096,
                    timeout=30,
                )
                result = response.choices[0].message.content.strip()
                logger.info(f"[LLM] Groq ({model}) [OK]")
                return result
            except Exception as e:
                logger.warning(f"[LLM] Groq model {model} failed: {e}")
                continue
        return None

    @classmethod
    async def _try_openrouter(cls, prompt: str, system: str, api_key: str = None) -> Optional[str]:
        """Try OpenRouter API — supports free models."""
        key = api_key or os.getenv("OPENROUTER_API_KEY", "").strip()
        if not key:
            return None
        for model in cls._openrouter_free_models:
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    resp = await client.post(
                        "https://openrouter.ai/api/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {key}",
                            "HTTP-Referer": "http://localhost:4200",
                            "X-Title": "Blast AI — BLAST Channel",
                        },
                        json={
                            "model": model,
                            "messages": [
                                *(
                                    [{"role": "system", "content": system}]
                                    if system else []
                                ),
                                {"role": "user", "content": prompt},
                            ],
                            "max_tokens": 4096,
                        },
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        result = data["choices"][0]["message"]["content"].strip()
                        logger.info(f"[LLM] OpenRouter ({model}) [OK]")
                        return result
                    elif resp.status_code == 429:
                        logger.warning(f"[LLM] OpenRouter rate limit on {model}, trying next")
                        continue
                    else:
                        logger.warning(f"[LLM] OpenRouter {model} -> HTTP {resp.status_code}")
                        continue
            except Exception as e:
                logger.warning(f"[LLM] OpenRouter {model} error: {e}")
                continue
        return None

    @classmethod
    async def _try_gemini(cls, prompt: str, system: str) -> Optional[str]:
        """Try Gemini with key rotation."""
        if cls._gemini_exhausted or not cls.gemini_model:
            return None
        for attempt in range(len(cls.gemini_keys)):
            try:
                full_prompt = f"{system}\n\n{prompt}" if system else prompt
                response = await asyncio.to_thread(cls.gemini_model.generate_content, full_prompt)
                logger.info(f"[LLM] Gemini (key {cls.gemini_key_index + 1}) [OK]")
                return response.text.strip()
            except Exception as e:
                err_str = str(e).lower()
                if "quota" in err_str or "rate" in err_str or "exhausted" in err_str:
                    logger.warning(f"[LLM] Gemini key {cls.gemini_key_index + 1} quota hit, rotating")
                    if not cls._setup_gemini_key(cls.gemini_key_index + 1):
                        return None  # All keys exhausted
                else:
                    logger.error(f"[LLM] Gemini error: {e}")
                    return None
        return None

    @classmethod
    async def _try_g4f(cls, prompt: str, system: str) -> Optional[str]:
        """Try g4f free scraping engine as fallback."""
        try:
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})

            if G4FAsyncClient is not None:
                client = G4FAsyncClient()
                response = await client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=messages,
                )
            elif G4FSyncClient is not None:
                # Fallback: run sync client in thread
                from g4f.client import Client as SyncClient
                client = SyncClient()
                response = await asyncio.to_thread(
                    client.chat.completions.create,
                    model="gpt-4o-mini",
                    messages=messages,
                )
            else:
                return None

            result = response.choices[0].message.content.strip()
            logger.info("[LLM] g4f [OK]")
            return result
        except Exception as e:
            logger.warning(f"[LLM] g4f failed: {e}")
            return None

    @classmethod
    async def _try_ollama(cls, prompt: str, system: str) -> Optional[str]:
        """Try local Ollama instance."""
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        model = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    f"{base_url}/api/generate",
                    json={
                        "model": model,
                        "prompt": f"{system}\n\n{prompt}" if system else prompt,
                        "stream": False,
                    },
                )
                if resp.status_code == 200:
                    result = resp.json().get("response", "").strip()
                    logger.info(f"[LLM] Ollama ({model}) [OK]")
                    return result
        except Exception as e:
            logger.debug(f"[LLM] Ollama not available: {e}")
        return None

    # ── Main Public API ─────────────────────────────────────────────────────────

    @classmethod
    async def generate_content(
        cls,
        prompt: str,
        system_instruction: str = None,
        retry_count: int = 0,
        user_email: str = None,
    ) -> str:
        """
        Generate content using 5-level fallback chain.
        Order: User Token Hub key → Groq → OpenRouter → Gemini → g4f → Ollama
        """
        system = system_instruction or ""

        # 0. Attempt Token Hub user-specific key
        if user_email:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.get(
                        "http://token_service:8003/api/tokens/keys",
                        params={"user_email": user_email},
                    )
                    if resp.status_code == 200:
                        for key_info in resp.json().get("data", []):
                            if key_info.get("provider") == "openrouter":
                                key_val = key_info.get("api_key", "")
                                if "***" not in key_val and len(key_val) > 10:
                                    result = await cls._try_openrouter(prompt, system, key_val)
                                    if result:
                                        return result
                            elif key_info.get("provider") == "groq":
                                key_val = key_info.get("api_key", "")
                                if "***" not in key_val and key_val.startswith("gsk_"):
                                    # Temporarily use this key
                                    old_client = cls._groq_client
                                    try:
                                        if AsyncGroq:
                                            cls._groq_client = AsyncGroq(api_key=key_val)
                                            result = await cls._try_groq(prompt, system)
                                            if result:
                                                return result
                                    finally:
                                        cls._groq_client = old_client
            except Exception:
                pass  # Token hub unavailable — proceed with system keys

        # 1. Try Groq (FREE, ultra-fast)
        result = await cls._try_groq(prompt, system)
        if result:
            return result

        # 2. Try OpenRouter (FREE models)
        result = await cls._try_openrouter(prompt, system)
        if result:
            return result

        # 3. Try Gemini (key rotation)
        result = await cls._try_gemini(prompt, system)
        if result:
            return result

        # 4. Try g4f (scraping fallback)
        result = await cls._try_g4f(prompt, system)
        if result:
            return result

        # 5. Try Ollama (local)
        result = await cls._try_ollama(prompt, system)
        if result:
            return result

        logger.error("[LLM] [ERROR] All 5 providers exhausted! Check API keys.")
        return (
            "Error: All LLM providers are unavailable. "
            "Please set GROQ_API_KEY (free at console.groq.com) or "
            "OPENROUTER_API_KEY (free at openrouter.ai) in your .env file."
        )

    @classmethod
    async def chat(cls, message: str) -> dict:
        """Chat method with Krishna persona and action classification."""
        text = await cls.generate_content(message, system_instruction=cls.SYSTEM_PROMPT)
        action = "CHAT"
        lower = text.lower()
        if any(w in lower for w in ["analytics", "stats", "views", "subscribers"]):
            action = "NAVIGATE_ANALYTICS"
        elif any(w in lower for w in ["payout", "payment"]):
            action = "NAVIGATE_PAYOUTS"
        elif any(w in lower for w in ["earnings", "revenue", "income"]):
            action = "NAVIGATE_EARNINGS"
        elif any(w in lower for w in ["dashboard", "overview"]):
            action = "NAVIGATE_DASHBOARD"
        elif any(w in lower for w in ["automation", "run pipeline", "schedule"]):
            action = "NAVIGATE_AUTOMATION"
        elif any(w in lower for w in ["content", "studio", "script"]):
            action = "NAVIGATE_CONTENT"
        elif any(w in lower for w in ["affiliate", "product", "promote"]):
            action = "NAVIGATE_AFFILIATE"
        elif any(w in lower for w in ["calendar", "schedule", "plan"]):
            action = "NAVIGATE_CALENDAR"
        elif any(w in lower for w in ["token", "market", "key", "api"]):
            action = "NAVIGATE_TOKENS"
        elif any(w in lower for w in ["growth", "viral", "strategy"]):
            action = "NAVIGATE_GROWTH"
        return {"text": text, "action": action}

    @classmethod
    def get_provider_status(cls) -> dict:
        """Return current LLM provider health for health check endpoint."""
        return {
            "groq": {
                "available": cls._groq_client is not None,
                "models": cls._groq_models,
                "cost": "FREE",
            },
            "openrouter": {
                "available": bool(os.getenv("OPENROUTER_API_KEY")),
                "free_models": cls._openrouter_free_models[:3],
                "cost": "FREE",
            },
            "gemini": {
                "available": cls.gemini_model is not None,
                "keys_total": len(cls.gemini_keys),
                "keys_remaining": len(cls.gemini_keys) - cls.gemini_key_index,
                "cost": "$0.00/1M tokens (free tier)",
            },
            "g4f": {
                "available": G4FAsyncClient is not None or G4FSyncClient is not None,
                "cost": "FREE (scraping)",
            },
            "ollama": {
                "available": bool(os.getenv("OLLAMA_BASE_URL")),
                "model": os.getenv("OLLAMA_MODEL", "llama3.2:3b"),
                "cost": "FREE (local)",
            },
        }

    @staticmethod
    def strip_json_fences(text: str) -> str:
        """Public helper to strip markdown code fences from AI JSON responses."""
        return _strip_json_fences(text)

    @staticmethod
    def execute_os_command(command: str) -> str:
        """Execute a PowerShell command on the host OS."""
        try:
            result = subprocess.run(
                ["powershell.exe", "-Command", command],
                capture_output=True, text=True, timeout=30,
                encoding="utf-8", errors="replace",
            )
            output = (result.stdout + result.stderr).strip()
            return output[:5000] if output else "Command executed with no output."
        except Exception as e:
            return f"Error: {str(e)}"
