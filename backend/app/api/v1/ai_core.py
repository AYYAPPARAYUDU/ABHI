"""Unified Local LLM, Neural RAG, Agentic OS Control & Auto-Train API Router."""
import asyncio
import json
import re
from typing import Any, Dict, List, Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.app.intelligence.auto_trainer import auto_trainer
from backend.app.intelligence.four_tier_engine import four_tier_engine
from backend.app.services.llm.abhi_llm import extract_thinking_and_clean_text
from backend.app.services.llm.ollama_client import ollama_client
from backend.app.services.rag.vector_store import vector_store

router = APIRouter(prefix="/ai-core", tags=["AI Core (LLM, RAG, Auto-Train, OS Agent)"])


class IngestRequest(BaseModel):
    title: str
    content: str
    category: str = "CUSTOM"


class AgenticRequest(BaseModel):
    goal: str = Field(..., description="Instruction for RAG + OS Agentic execution")


class DialogueScriptRequest(BaseModel):
    topic: str
    genre: str = "action_drama"
    lang: str = "en"


@router.get("/status")
async def get_ai_core_status() -> Dict[str, Any]:
    """Return status of abhi:latest, LanceDB/all-minilm RAG, SFT dataset, and last auto-train benchmark."""
    return {"success": True, **auto_trainer.get_status()}


@router.post("/ingest")
async def ingest_training_knowledge(req: IngestRequest) -> Dict[str, Any]:
    """Feed new knowledge, scripts, or OS patterns into Neural RAG & Auto-Train log."""
    return await auto_trainer.ingest_item(req.title, req.content, req.category)


@router.post("/auto-train")
async def trigger_auto_train(force: bool = False) -> Dict[str, Any]:
    """Harvest new workspace data, embed with all-minilm, build SFT JSONL, upgrade `abhi:latest`, and evaluate."""
    report = await auto_trainer.run_auto_train(force_retrain=force)
    return {"success": True, **report}


@router.post("/agentic-execute")
async def execute_agentic_os_goal(req: AgenticRequest) -> Dict[str, Any]:
    """Execute Tier-4 Agentic AI (Neural RAG -> abhi:latest tool plan -> verified Windows OS / AI action)."""
    return await four_tier_engine.run_tier4_orchestrator(req.goal)


@router.post("/generate-dialogue-script")
async def generate_dialogue_script(req: DialogueScriptRequest) -> Dict[str, Any]:
    """Generate a live-action multi-character dialogue script grounded in viral RAG references (zero essay lecturing)."""
    refs = await vector_store.hybrid_search(f"{req.genre} {req.topic} viral dialogue reel", top_k=3)
    ref_txt = "\n".join(f"- {r.source}: {r.text[:220]}" for r in refs)
    prompt = (
        f"VIRAL REEL MEMORY:\n{ref_txt}\n\n"
        f"Create a 50-second character-dialogue cinema reel JSON for topic: '{req.topic}' (genre: {req.genre}, lang: {req.lang}).\n"
        "RULES: Use actual spoken character dialogues ('rival', 'hero', 'crowd')—NO narrator essay explaining morals!\n"
        "Return ONLY JSON:\n"
        '{"title":"...", "reveal_sec":10.0, "dialogues":[{"speaker":"rival|hero|crowd","text":"...","motion_prompt":"..."}]}'
    )
    res = await ollama_client.chat(
        messages=[{"role": "user", "content": prompt}],
        model="abhi:latest",
        format_schema="json",
        options={"temperature": 0.72, "num_predict": 700},
    )
    _, clean = extract_thinking_and_clean_text(res.response or "")
    try:
        m = re.search(r"\{.*\}", clean, re.DOTALL)
        parsed = json.loads(m.group(0)) if m else {"raw": clean}
    except Exception:
        parsed = {"raw": clean}
    return {"success": True, "model": "abhi:latest", "rag_references_used": len(refs), "script": parsed}
