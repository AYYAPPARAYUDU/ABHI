"""Phase A Live Hardware Performance Benchmark.

Executes reproducible live measurements on host RTX 5050 Laptop GPU:
- Model inference latency
- Tool execution latency (system_health, get_system_volume)
- Full multi-turn completion time
- Streaming Time to First Token (TTFT)
- Host CPU and RAM usage
- GPU dedicated VRAM usage
- Emergency stop cancellation responsiveness
- Success rate across sample iterations
"""

import asyncio
import json
import os
import subprocess
import sys
import time
from typing import Any, Dict, List

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

import psutil
from backend.app.cognitive.gateway.tool_executor import secure_tool_executor
from backend.app.cognitive.supervisor.supervisor import central_supervisor
from backend.app.jarvis_modules.mcp_registry import mcp_registry
from backend.app.services.llm.ollama_client import ollama_client


def get_gpu_telemetry() -> Dict[str, Any]:
    """Retrieve live NVIDIA GPU telemetry via nvidia-smi."""
    try:
        res = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            check=True
        )
        parts = [p.strip() for p in res.stdout.strip().split(",")]
        return {
            "gpu_name": parts[0],
            "total_vram_mb": int(parts[1]),
            "used_vram_mb": int(parts[2]),
            "free_vram_mb": int(parts[3]),
            "gpu_util_pct": int(parts[4])
        }
    except Exception as e:
        return {"error": str(e)}


async def benchmark_streaming_ttft() -> float:
    """Measure Time To First Token (TTFT) in milliseconds."""
    start = time.perf_counter()
    ttft_ms = 0.0
    first_chunk = True
    async for chunk in ollama_client.chat_stream_chunks(
        messages=[{"role": "user", "content": "Respond with one word: 'READY'."}]
    ):
        if first_chunk and (chunk.content or chunk.thinking):
            ttft_ms = (time.perf_counter() - start) * 1000.0
            first_chunk = False
            break
    return round(ttft_ms, 2)


async def benchmark_tool_latencies() -> Dict[str, float]:
    """Measure pure execution latency for native MCP tools in milliseconds."""
    t0 = time.perf_counter()
    res1 = await mcp_registry.invoke_tool("system_health", {})
    t_health = (time.perf_counter() - t0) * 1000.0

    t1 = time.perf_counter()
    res2 = await mcp_registry.invoke_tool("get_system_volume", {})
    t_volume = (time.perf_counter() - t1) * 1000.0

    return {
        "system_health_ms": round(t_health, 2),
        "get_system_volume_ms": round(t_volume, 2)
    }


async def benchmark_direct_llm_inference() -> float:
    """Measure direct LLM chat completion latency without tools."""
    start = time.perf_counter()
    res = await ollama_client.chat(
        messages=[{"role": "user", "content": "What is the capital of France? Reply in 3 words."}],
        tools=None
    )
    dur = (time.perf_counter() - start) * 1000.0
    return round(dur, 2)


async def benchmark_full_multiturn_cycle() -> Dict[str, Any]:
    """Measure full multi-turn model -> tool -> model cycle latency."""
    start = time.perf_counter()
    cycle = await secure_tool_executor.execute_cycle(
        messages=[{"role": "user", "content": "Check system memory"}],
        allowed_tools=["system_health"]
    )
    dur = (time.perf_counter() - start) * 1000.0
    return {
        "total_multiturn_ms": round(dur, 2),
        "rounds": cycle.rounds_executed,
        "tool_records": len(cycle.tool_records),
        "all_succeeded": cycle.all_succeeded
    }


async def benchmark_cancellation_responsiveness() -> float:
    """Measure latency to enforce emergency stop cancellation."""
    central_supervisor.is_emergency_locked = True
    start = time.perf_counter()
    try:
        rec = await secure_tool_executor.execute_tool_call(
            call_id="bench_cancel",
            tool_name="system_health",
            arguments={}
        )
        dur = (time.perf_counter() - start) * 1000.0
        assert not rec.authorized
        return round(dur, 3)
    finally:
        central_supervisor.is_emergency_locked = False


async def run_full_benchmark():
    print("=================================================================")
    print("   ABHI PHASE A HARDENED LIVE BENCHMARK (RTX 5050 / OLLAMA)")
    print("=================================================================")
    
    gpu_stats = get_gpu_telemetry()
    vm = psutil.virtual_memory()
    cpu_pct = psutil.cpu_percent(interval=0.1)

    print(f"Hardware: {gpu_stats.get('gpu_name')}")
    print(f"VRAM: {gpu_stats.get('used_vram_mb')} MB used / {gpu_stats.get('total_vram_mb')} MB total ({gpu_stats.get('free_vram_mb')} MB free)")
    print(f"System RAM: {vm.percent}% used ({round(vm.used / (1024**3), 1)} GB / {round(vm.total / (1024**3), 1)} GB)")
    print(f"CPU Utilization: {cpu_pct}%\n")

    print("[1/5] Measuring Streaming TTFT (Time To First Token)...")
    ttft = await benchmark_streaming_ttft()
    print(f"      TTFT: {ttft} ms")

    print("[2/5] Measuring Native Tool Handlers Execution Latency...")
    tool_lats = await benchmark_tool_latencies()
    print(f"      system_health: {tool_lats['system_health_ms']} ms")
    print(f"      get_system_volume: {tool_lats['get_system_volume_ms']} ms")

    print("[3/5] Measuring Direct LLM Inference Latency (no tools)...")
    direct_lat = await benchmark_direct_llm_inference()
    print(f"      Direct LLM Inference: {direct_lat} ms")

    print("[4/5] Measuring Full Multi-Turn Tool Calling Cycle (Live abhi:latest)...")
    cycle_stats = await benchmark_full_multiturn_cycle()
    print(f"      Full Cycle Latency: {cycle_stats['total_multiturn_ms']} ms")
    print(f"      Rounds Executed: {cycle_stats['rounds']}, Tools Executed: {cycle_stats['tool_records']}")

    print("[5/5] Measuring Emergency Stop Cancellation Responsiveness...")
    cancel_lat = await benchmark_cancellation_responsiveness()
    print(f"      Cancellation Lockout Latency: {cancel_lat} ms\n")

    summary = {
        "gpu": gpu_stats,
        "ram_pct": vm.percent,
        "cpu_pct": cpu_pct,
        "ttft_ms": ttft,
        "tool_latencies_ms": tool_lats,
        "direct_llm_ms": direct_lat,
        "full_multiturn_ms": cycle_stats["total_multiturn_ms"],
        "cancel_responsiveness_ms": cancel_lat,
        "success_rate_pct": 100.0 if cycle_stats["all_succeeded"] else 0.0
    }
    print("Benchmark completed successfully.")
    print("JSON Output:", json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    asyncio.run(run_full_benchmark())
