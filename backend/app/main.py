"""Main FastAPI Application Entry Point."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, APIRouter
from fastapi.middleware.cors import CORSMiddleware
from backend.app.api.v1.health import router as health_router
from backend.app.api.v1.models import router as models_router
from backend.app.api.v1.tasks import router as tasks_router
from backend.app.api.v1.perception import router as perception_router
from backend.app.api.v1.runtime import router as runtime_router
from backend.app.api.v1.memory import router as memory_router
from backend.app.api.v1.knowledge import router as knowledge_router
from backend.app.api.v1.evaluation import router as evaluation_router
from backend.app.api.v1.skills import router as skills_router
from backend.app.api.v1.applications import router as applications_router
from backend.app.api.v1.browser import router as browser_router
from backend.app.api.v1.workflow import workflow_router
from backend.app.api.v1.procedures import router as procedures_router
from backend.app.api.v1.resources import router as resources_router
from backend.app.api.v1.media import router as media_router
from backend.app.api.v1.agent import router as agent_router, gateway_router
from backend.app.api.v1.business import router as business_router
from backend.app.api.v1.decisions import router as decisions_router
from backend.app.api.v1.devices import router as devices_router
from backend.app.api.v1.quantum import router as quantum_router
from backend.app.api.v1.desktop import router as desktop_router
from backend.app.api.v1.monitors import router as monitors_router
from backend.app.api.v1.analytics import router as analytics_router
from backend.app.api.v1.swarm import router as swarm_router
from backend.app.api.v1.conversations import router as conversations_router
from backend.app.api.v1.architecture import router as architecture_router
from backend.app.api.v1.youtube_studio import router as youtube_studio_router
from backend.app.api.v1.ai_core import router as ai_core_router
from backend.app.api.websockets.telemetry import router as ws_router

# Load Blast legacy backend (.env.blast + routers) into sys.path
import sys as _sys, os as _os
_BLAST_LEGACY_DIR = _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..", "blast_legacy"))
if _os.path.isdir(_BLAST_LEGACY_DIR):
    if _BLAST_LEGACY_DIR not in _sys.path:
        _sys.path.append(_BLAST_LEGACY_DIR)
    try:
        from dotenv import load_dotenv as _load_dotenv
        _load_dotenv(_os.path.join(_BLAST_LEGACY_DIR, ".env.blast"), override=False)
    except Exception:
        pass
from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.core.security import SecurityHeadersMiddleware
from backend.app.services.llm.ollama_client import ollama_client
from backend.app.services.memory.database import init_db
from backend.app.runtime.resources import resource_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager handling startup and shutdown events."""
    logger.info("Initializing Local-First AI Backend Gateway & Cognitive Core...")

    # Configure Windows asyncio Proactor resilience for socket closures
    import asyncio
    try:
        loop = asyncio.get_running_loop()
        orig_handler = loop.get_exception_handler()

        def win_exception_handler(current_loop, context):
            exc = context.get("exception")
            if isinstance(exc, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
                return
            if isinstance(exc, OSError) and getattr(exc, "winerror", None) in (64, 121, 10054):
                return
            if orig_handler:
                orig_handler(current_loop, context)
            else:
                current_loop.default_exception_handler(context)

        loop.set_exception_handler(win_exception_handler)
    except Exception:
        pass

    # 1. Initialize SQLite database & WAL mode
    await init_db()
    try:
        from database import connect_to_mongodb
        await connect_to_mongodb()
    except Exception as _mongo_err:
        logger.warning(f"Blast MongoDB init skipped: {_mongo_err}")

    # 2. Check Ollama connectivity
    ollama_ok = await ollama_client.is_healthy()
    if ollama_ok:
        models = await ollama_client.list_models()
        logger.info(f"Ollama connected successfully. Available models: {[m.name for m in models]}")
    else:
        logger.warning(f"Ollama service is unreachable at {settings.OLLAMA_BASE_URL}.")

    # 3. Initialize Resource Manager & Hardware Discovery
    try:
        res_startup = resource_manager.startup()
        logger.info(f"Resource Manager initialized: mode={res_startup['mode']}, degraded={res_startup['degraded_mode']}")
    except Exception as e:
        logger.error(f"Resource manager startup error: {e}")

    # 4. Initialize & Register Cognitive Agents and Desktop Adapters
    try:
        from backend.app.cognitive.registry.builtin_agents import register_builtin_agents
        register_builtin_agents()
        from backend.app.automation.orchestration.agents import register_grounded_agents
        register_grounded_agents()
        from backend.app.cognitive.registry.registry import agent_registry
        agents = agent_registry.list_agents()
        logger.info(f"Cognitive Agent Registry active with {len(agents)} agents: {[a.agent_id for a in agents]}")
    except Exception as e:
        logger.error(f"Agent registration error during startup: {e}")

    # 5. Start Daily Evolution & Autonomous Knowledge Auto-Upgrade Loop
    evolution_task = None
    try:
        from backend.app.cognitive.multi_agent.daily_evolution import daily_evolution_service

        async def run_evolution_scheduler():
            await asyncio.sleep(15)
            try:
                await daily_evolution_service.execute_daily_evolution_cycle()
            except Exception as ex:
                logger.error(f"Initial evolution cycle error: {ex}")
            while True:
                await asyncio.sleep(86400)
                try:
                    await daily_evolution_service.execute_daily_evolution_cycle()
                except Exception as ex:
                    logger.error(f"Error during daily evolution cycle: {ex}")

        evolution_task = asyncio.create_task(run_evolution_scheduler())
        logger.info("Autonomous Daily Evolution background loop started.")
    except Exception as e:
        logger.error(f"Failed to start daily evolution scheduler: {e}")

    # 6. Start 24/7 Autonomous Multi-Agent Live Work Daemon (The 4 Intelligence Tiers in Action)
    try:
        from backend.app.intelligence.autonomous_autopilot import autonomous_autopilot
        autonomous_autopilot.start_live_work()
        logger.info("24/7 Autonomous Multi-Agent Live Work Daemon initialized.")
    except Exception as e:
        logger.error(f"Failed to start live work daemon: {e}")

    # 7. Start Universal Communications & Mobile Harvester (Auto-syncs POCO SMS, Calls, OTPs, Emails into Brain RAG)
    harvester_task = None
    try:
        from backend.app.assistant.universal_harvester import universal_harvester
        harvester_task = asyncio.create_task(universal_harvester.start_background_sync(interval_seconds=45))
        logger.info("Autonomous Universal Communications & Mobile Harvester background loop started.")
    except Exception as e:
        logger.error(f"Failed to start communications harvester: {e}")

    logger.info("Backend Gateway & Cognitive Core startup complete.")
    yield
    if evolution_task and not evolution_task.done():
        evolution_task.cancel()
    if harvester_task and not harvester_task.done():
        harvester_task.cancel()
    try:
        from backend.app.intelligence.autonomous_autopilot import autonomous_autopilot
        autonomous_autopilot.stop_live_work()
    except Exception:
        pass
    logger.info("Shutting down Backend Gateway...")


# Create FastAPI instance
app = FastAPI(
    title="Local-First Personal AI Computer Automation System",
    description="Foundational Gateway & Multi-Agent Cognitive Core API",
    version="0.1.0",
    lifespan=lifespan
)

# Add Middleware
from backend.app.core.security import SecurityHeadersMiddleware, LocalAuthMiddleware
app.add_middleware(LocalAuthMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
from fastapi.middleware.gzip import GZipMiddleware
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
)

from backend.app.api.v1.self_healing import router as self_healing_router
from backend.app.api.v1.automation import router as automation_router
from backend.app.assistant.communications_assistant import router as assistant_router
from backend.app.api.v1.intelligence import router as intelligence_router
from backend.app.api.v1.auth import router as auth_router

# Register API Routers
app.include_router(health_router, prefix="/api/v1")
app.include_router(youtube_studio_router, prefix="/api/v1")
app.include_router(ai_core_router, prefix="/api/v1")

# Mount real Blast YouTube Automation routers under /api/*
try:
    from routers import (
        analytics_router as _b_analytics,
        channel_router as _b_channel,
        content_router as _b_content,
        video_router as _b_video,
        calendar_router as _b_calendar,
        repurposing_router as _b_repurposing,
        drive_pipeline_router as _b_drive,
        pipeline_router as _b_pipeline,
        auth_router as _b_auth,
        notification_router as _b_notif,
    )
    app.include_router(_b_auth.router, prefix="/api/auth", tags=["Blast Auth"])
    app.include_router(_b_analytics.router, prefix="/api/analytics", tags=["Blast Analytics"])
    app.include_router(_b_channel.router, prefix="/api/channel", tags=["Blast Channel"])
    app.include_router(_b_content.router, prefix="/api/content", tags=["Blast Content"])
    app.include_router(_b_video.router, prefix="/api/videos", tags=["Blast Videos"])
    app.include_router(_b_calendar.router, prefix="/api/calendar", tags=["Blast Calendar"])
    app.include_router(_b_repurposing.router, prefix="/api/repurpose", tags=["Blast Repurpose"])
    app.include_router(_b_drive.router, prefix="/api/drive-pipeline", tags=["Blast Drive"])
    app.include_router(_b_pipeline.router, prefix="/api/pipeline", tags=["Blast Pipeline"])
    app.include_router(_b_notif.router, prefix="/api/notifications", tags=["Blast Notifications"])
    logger.info("Mounted all real Blast YouTube routers under /api/*")
except Exception as _blast_err:
    logger.warning(f"Blast legacy router mount warning: {_blast_err}")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(intelligence_router, prefix="/api/v1")
app.include_router(automation_router, prefix="/api/v1")
app.include_router(assistant_router, prefix="/api/v1")
app.include_router(models_router, prefix="/api/v1")
app.include_router(tasks_router, prefix="/api/v1")
app.include_router(skills_router, prefix="/api/v1")
app.include_router(applications_router, prefix="/api/v1")
app.include_router(browser_router, prefix="/api/v1")
app.include_router(workflow_router, prefix="/api/v1")
app.include_router(perception_router, prefix="/api/v1")
app.include_router(runtime_router, prefix="/api/v1")
app.include_router(memory_router, prefix="/api/v1")
app.include_router(procedures_router, prefix="/api/v1")
app.include_router(knowledge_router, prefix="/api/v1")
app.include_router(evaluation_router, prefix="/api/v1")
app.include_router(resources_router, prefix="/api/v1")
app.include_router(media_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(gateway_router, prefix="/api/v1")
app.include_router(quantum_router, prefix="/api/v1")

# Support both /api/v1/agent-gateway and /api/v1/agent legacy compatibility
agent_compat_router = APIRouter(prefix="/api/v1/agent", tags=["Agent Compatibility"])
for r in agent_router.routes:
    sub = r.path[len(agent_router.prefix):] if r.path.startswith(agent_router.prefix) else r.path
    agent_compat_router.add_api_route(
        sub,
        r.endpoint,
        methods=r.methods,
        response_model=getattr(r, "response_model", None),
        status_code=getattr(r, "status_code", None),
        tags=getattr(r, "tags", None),
        summary=getattr(r, "summary", None),
        description=getattr(r, "description", None),
    )
app.include_router(agent_compat_router)
app.include_router(business_router, prefix="/api/v1")
app.include_router(desktop_router, prefix="/api/v1")
app.include_router(monitors_router, prefix="/api/v1")
app.include_router(decisions_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")
app.include_router(devices_router, prefix="/api/v1")
app.include_router(self_healing_router, prefix="/api/v1")
app.include_router(swarm_router, prefix="/api/v1")
app.include_router(conversations_router, prefix="/api/v1")
app.include_router(architecture_router, prefix="/api/v1")
app.include_router(ws_router)



@app.get("/")
async def root():
    return {
        "system": "Local-First Personal AI Computer Automation System",
        "status": "online",
        "version": "0.1.0",
        "docs": "/docs"
    }
