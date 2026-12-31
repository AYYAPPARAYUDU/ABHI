"""Continuous Auto-Training Engine for ABHI Local LLM (`abhi:latest`), Neural RAG (`LanceDB`), & OS Agentic Control."""
import asyncio
import hashlib
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.core.config import settings
from backend.app.core.logging import logger
from backend.app.services.llm.ollama_client import ollama_client
from backend.app.services.rag.vector_store import vector_store

ABHI_ROOT = Path(__file__).resolve().parents[3]
TRAINING_DIR = ABHI_ROOT / "project_data" / "training"
EVAL_DIR = ABHI_ROOT / "project_data" / "status" / "llm_evaluations"
CUSTOM_DATA_FILE = TRAINING_DIR / "custom_training_items.jsonl"
SFT_DATASET_FILE = TRAINING_DIR / "abhi_sft_dataset.jsonl"
INDEX_STATE_FILE = TRAINING_DIR / "indexed_hashes.json"
MODELFILE_PATH = TRAINING_DIR / "Modelfile.abhi"
EVAL_REPORT_FILE = EVAL_DIR / "auto_train_latest.json"

VIRAL_SCRIPT_EXEMPLARS = [
    {
        "topic": "Underestimated quiet man power reveal",
        "genre": "action_drama",
        "dialogues": [
            {"speaker": "rival", "line": "Two hundred kilos? Haha, go lift groceries first kid!"},
            {"speaker": "hero", "line": "Step back."},
            {"speaker": "crowd", "line": "No way—did the concrete just crack under his boots?!"},
            {"speaker": "hero", "line": "Next time... bring something heavy."},
        ],
    },
    {
        "topic": "Indian train bridge mystery reel",
        "genre": "story",
        "dialogues": [
            {"speaker": "bystander", "line": "Wait—why did the express train stop right before the river bridge?!"},
            {"speaker": "hero", "line": "Look beneath the third pillar."},
            {"speaker": "bystander", "line": "The steel bolts snapped five minutes ago! He saved eight hundred people!"},
        ],
    },
]

OS_CONTROL_EXEMPLARS = [
    {"user": "Open notepad and list running windows", "tool": "os_open_app", "args": {"app_name": "notepad"}},
    {"user": "Check system CPU RAM and GPU usage", "tool": "os_system_telemetry", "args": {}},
    {"user": "Take a screenshot of active screen", "tool": "os_screenshot", "args": {}},
    {"user": "Generate a 50s real moving video about underdog strength", "tool": "generate_cinema_video", "args": {"topic": "Underdog strength reveal", "style": "threejs", "lang": "en"}},
]


class AutoTrainerEngine:
    """Harvests new data, embeds into LanceDB (`all-minilm`), compiles SFT JSONL, and upgrades `abhi:latest`."""

    def __init__(self):
        TRAINING_DIR.mkdir(parents=True, exist_ok=True)
        EVAL_DIR.mkdir(parents=True, exist_ok=True)
        self._lock = asyncio.Lock()

    def _load_seen_hashes(self) -> set:
        if INDEX_STATE_FILE.exists():
            try:
                return set(json.loads(INDEX_STATE_FILE.read_text(encoding="utf-8")))
            except Exception:
                pass
        return set()

    def _save_seen_hashes(self, seen: set) -> None:
        INDEX_STATE_FILE.write_text(json.dumps(sorted(seen), indent=2), encoding="utf-8")

    async def ingest_item(self, title: str, content: str, category: str = "CUSTOM", metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Add new data item directly to Neural RAG (`LanceDB` + `all-minilm`) and custom training log."""
        clean_text = content.strip()
        if not clean_text:
            return {"success": False, "message": "Empty content"}

        record = {
            "title": title.strip() or "Operator Knowledge",
            "content": clean_text,
            "category": category.upper(),
            "metadata": metadata or {},
            "added_at": datetime.now(timezone.utc).isoformat(),
        }
        with open(CUSTOM_DATA_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

        chunks_added = await vector_store.ingest_document(
            source=f"{category.upper()}: {record['title']}",
            content=clean_text,
            tags=category.upper(),
        )
        added_count = len(chunks_added) if isinstance(chunks_added, list) else int(chunks_added or 0)
        seen = self._load_seen_hashes()
        seen.add(hashlib.sha256(f"{record['title']}::{clean_text}".encode("utf-8")).hexdigest())
        self._save_seen_hashes(seen)
        return {"success": True, "chunks_added": added_count, "total_rag_chunks": vector_store.count_chunks()}

    def _collect_new_corpus_items(self) -> List[Dict[str, str]]:
        """Collect all fresh video references, video manifests, evaluations, and custom training records."""
        items: List[Dict[str, str]] = []

        # 1. Instagram Viral Reference Metadata
        ig_dir = ABHI_ROOT / "media" / "reference_samples" / "instagram"
        if ig_dir.is_dir():
            for fp in sorted(ig_dir.glob("*.info.json")):
                try:
                    d = json.loads(fp.read_text(encoding="utf-8"))
                    title = d.get("title") or fp.stem
                    desc = (d.get("description") or "")[:450]
                    uploader = d.get("uploader") or d.get("channel") or "creator"
                    items.append({
                        "title": f"Viral Reel Reference {fp.stem.replace('.info', '')}",
                        "category": "VIDEO_REFERENCE",
                        "content": f"Creator: {uploader}. Title: {title}. Duration: {d.get('duration')}s. Views: {d.get('view_count')}. Caption/Hook: {desc}",
                    })
                except Exception:
                    pass

        # 2. Generated ABHI Cinema Manifests
        vid_dir = ABHI_ROOT / "media" / "videos"
        if vid_dir.is_dir():
            for mfp in sorted(vid_dir.glob("*/manifest.json")):
                try:
                    m = json.loads(mfp.read_text(encoding="utf-8"))
                    items.append({
                        "title": m.get("title", mfp.parent.name),
                        "category": "GENERATED_VIDEO",
                        "content": f"Style: {m.get('style')} | Genre: {m.get('genre')} | Duration: {m.get('duration_sec')}s | Script: {(m.get('narration') or '')[:500]}",
                    })
                except Exception:
                    pass

        # 3. Custom Operator Items
        if CUSTOM_DATA_FILE.exists():
            for line in CUSTOM_DATA_FILE.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    d = json.loads(line)
                    items.append({
                        "title": d.get("title", "Custom"),
                        "category": d.get("category", "CUSTOM"),
                        "content": d.get("content", ""),
                    })
                except Exception:
                    pass

        return items

    def _build_sft_dataset(self, corpus_items: List[Dict[str, str]]) -> int:
        """Synthesize multi-turn SFT training JSONL file for fine-tuning / PEFT / Modelfile few-shots."""
        rows: List[Dict[str, Any]] = []
        sys_script = (
            "You are ABHI Cinema Director. Write punchy LIVE-ACTION CHARACTER DIALOGUE scripts for 45-55s viral reels. "
            "NEVER write essay explanations or moral sermons. Use short spoken lines between characters (rival, hero, crowd) + concrete visual motion prompts."
        )
        for ex in VIRAL_SCRIPT_EXEMPLARS:
            rows.append({
                "messages": [
                    {"role": "system", "content": sys_script},
                    {"role": "user", "content": f"Write a character-dialogue cinema reel JSON script about: {ex['topic']}"},
                    {"role": "assistant", "content": json.dumps(ex, ensure_ascii=False)},
                ]
            })

        sys_os = "You are ABHI Sovereign OS Agent. Reply ONLY with valid JSON selecting the exact OS/RAG/Video tool to satisfy Mamu's command."
        for ex in OS_CONTROL_EXEMPLARS:
            rows.append({
                "messages": [
                    {"role": "system", "content": sys_os},
                    {"role": "user", "content": ex["user"]},
                    {"role": "assistant", "content": json.dumps({"tool": ex["tool"], "args": ex["args"], "reason": "Direct verified execution"})},
                ]
            })

        for it in corpus_items[-30:]:
            rows.append({
                "messages": [
                    {"role": "system", "content": "You are ABHI Neural RAG Assistant. Answer concisely grounded in retrieved project & video memory."},
                    {"role": "user", "content": f"Summarize known intelligence for [{it['category']}] {it['title']}"},
                    {"role": "assistant", "content": it["content"][:500]},
                ]
            })

        with open(SFT_DATASET_FILE, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        return len(rows)

    def _upgrade_ollama_modelfile(self, corpus_items: List[Dict[str, str]]) -> Dict[str, Any]:
        """Compile evolved Modelfile anchored on qwen3:8b/abhi:latest and run `ollama create abhi:latest`."""
        base_model = "qwen3:8b"
        recent_refs = "\n".join(
            f"- [{it['category']}] {it['title']}: {it['content'][:160]}"
            for it in corpus_items[-8:]
        )
        system_block = (
            "You are ABHI, Mamu's Sovereign AI Core, Cinema Director, and Windows 11 OS Controller.\n"
            "STRICT RULES:\n"
            "1. Address the user warmly as Mamu.\n"
            "2. For video scripts: ALWAYS produce short live-action CHARACTER DIALOGUES (rival/hero/crowd) and physical motion shots — NEVER essay narrations or moral lecturing.\n"
            "3. Keep AI image/video motion prompts concise (<30 words), starting with camera framing and continuous motion.\n"
            "4. For OS automation or tool planning: output clean valid JSON with keys 'tool', 'args', 'verify'.\n"
            "5. Always ground factual answers in retrieved LanceDB/all-minilm RAG context when provided.\n"
            f"RECENT TRAINED MEMORY ({len(corpus_items)} items):\n{recent_refs}"
        ).replace('"""', "'")

        modelfile_text = (
            f"FROM {base_model}\n"
            f"PARAMETER num_ctx 8192\n"
            f"PARAMETER temperature 0.7\n"
            f"PARAMETER repeat_penalty 1.12\n"
            f'SYSTEM """{system_block}"""\n'
        )
        MODELFILE_PATH.write_text(modelfile_text, encoding="utf-8")

        try:
            res = subprocess.run(
                ["ollama", "create", "abhi:latest", "-f", str(MODELFILE_PATH)],
                capture_output=True, text=True, timeout=60,
            )
            return {
                "success": res.returncode == 0,
                "returncode": res.returncode,
                "stdout": res.stdout.strip()[-300:],
                "stderr": res.stderr.strip()[-300:],
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _evaluate_upgraded_model(self) -> Dict[str, Any]:
        """Run fast real benchmark against upgraded `abhi:latest` for JSON tool & dialogue fidelity."""
        from backend.app.services.llm.abhi_llm import extract_thinking_and_clean_text

        tests = [
            {
                "name": "os_tool_json",
                "prompt": 'Return ONLY raw JSON (no markdown) with keys "tool" and "args" to open calculator on Windows.',
                "check": lambda txt: '"tool"' in txt and ("calc" in txt.lower() or "os_" in txt.lower()),
            },
            {
                "name": "dialogue_script_no_essay",
                "prompt": 'Write 3 short character dialogue lines as a JSON array of {"speaker": "...", "line": "..."} for a bully vs quiet hero scene.',
                "check": lambda txt: "[" in txt and ("speaker" in txt.lower() or "line" in txt.lower()),
            },
        ]
        passed = 0
        details = []
        for t in tests:
            t0 = time.perf_counter()
            try:
                res = await ollama_client.chat(
                    messages=[{"role": "user", "content": t["prompt"]}],
                    model="abhi:latest",
                    options={"num_predict": 650, "temperature": 0.15},
                    keep_alive="0s",
                )
                _, clean = extract_thinking_and_clean_text(res.response or "")
                txt = (clean or res.response or "").strip()
                ok = bool(t["check"](txt))
                if ok:
                    passed += 1
                details.append({"test": t["name"], "passed": ok, "latency_ms": round((time.perf_counter() - t0) * 1000, 1), "sample": txt[:140]})
            except Exception as e:
                details.append({"test": t["name"], "passed": False, "error": str(e)})

        score = round((passed / len(tests)) * 100.0, 1)
        return {"score_pct": score, "passed": passed, "total": len(tests), "details": details}

    async def run_auto_train(self, force_retrain: bool = False) -> Dict[str, Any]:
        """Full End-to-End Auto-Train Cycle: Harvest -> Neural RAG Embed -> SFT Build -> Upgrade `abhi:latest` -> Benchmark."""
        async with self._lock:
            t0 = time.perf_counter()
            corpus = self._collect_new_corpus_items()
            seen = self._load_seen_hashes()

            new_chunks = 0
            new_docs = 0
            for item in corpus:
                h = hashlib.sha256(f"{item['title']}::{item['content']}".encode("utf-8")).hexdigest()
                if force_retrain or h not in seen:
                    added = await vector_store.ingest_document(
                        source=f"{item['category']}: {item['title']}",
                        content=item["content"],
                        tags=item["category"],
                    )
                    new_chunks += len(added) if isinstance(added, list) else int(added or 0)
                    new_docs += 1
                    seen.add(h)

            self._save_seen_hashes(seen)
            sft_rows = self._build_sft_dataset(corpus)
            ollama_res = await asyncio.to_thread(self._upgrade_ollama_modelfile, corpus)
            eval_res = await self._evaluate_upgraded_model()

            report = {
                "status": "COMPLETED",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "duration_sec": round(time.perf_counter() - t0, 2),
                "corpus_items_scanned": len(corpus),
                "new_docs_indexed": new_docs,
                "new_rag_chunks": new_chunks,
                "total_rag_chunks": vector_store.count_chunks(),
                "sft_dataset_path": str(SFT_DATASET_FILE),
                "sft_examples_count": sft_rows,
                "ollama_upgrade": ollama_res,
                "benchmark": eval_res,
            }
            EVAL_REPORT_FILE.write_text(json.dumps(report, indent=2), encoding="utf-8")
            logger.info(f"[AutoTrainer] Completed: {new_docs} new docs indexed, {sft_rows} SFT rows, score={eval_res['score_pct']}%")
            return report

    def get_status(self) -> Dict[str, Any]:
        last_report = None
        if EVAL_REPORT_FILE.exists():
            try:
                last_report = json.loads(EVAL_REPORT_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {
            "model": "abhi:latest",
            "embedding_model": settings.OLLAMA_EMBED_MODEL,
            "total_rag_chunks": vector_store.count_chunks(),
            "sft_dataset_exists": SFT_DATASET_FILE.exists(),
            "sft_dataset_rows": sum(1 for _ in open(SFT_DATASET_FILE, encoding="utf-8")) if SFT_DATASET_FILE.exists() else 0,
            "last_auto_train": last_report,
        }


auto_trainer = AutoTrainerEngine()
