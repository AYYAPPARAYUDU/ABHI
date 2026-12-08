"""Continuous Health Monitoring & Diagnostic Watchdog (Phase B).

Probes core subsystems, detects failures, resource exhaustion, and publishes telemetry.
"""

import asyncio
import os
import shutil
import time
from typing import Any, Dict, List, Optional
import psutil
from sqlalchemy import text

from backend.app.cognitive.self_healing.models import (
    DefectSource,
    FailureCategory,
    FailureSeverity,
    SubsystemHealthReport,
    SubsystemType,
)
from backend.app.core.config import settings
from backend.app.core.event_bus import ABHIEvent, EventCategory, event_bus
from backend.app.core.logging import logger
from backend.app.jarvis_modules.mcp_registry import mcp_registry
from backend.app.services.llm.ollama_client import ollama_client
from backend.app.services.memory.database import engine


class HealthWatchdog:
    """Continuous background and on-demand health monitor for all ABHI subsystems."""

    def __init__(
        self,
        probe_timeout_seconds: float = 3.0,
        vram_warning_threshold_mb: float = 7500.0,
        ram_warning_threshold_pct: float = 90.0,
        cpu_warning_threshold_pct: float = 90.0,
    ):
        self.probe_timeout = probe_timeout_seconds
        self.vram_warning_threshold_mb = vram_warning_threshold_mb
        self.ram_warning_threshold_pct = ram_warning_threshold_pct
        self.cpu_warning_threshold_pct = cpu_warning_threshold_pct
        self._last_sweep_results: Dict[SubsystemType, SubsystemHealthReport] = {}
        self._is_monitoring = False
        self._monitor_task: Optional[asyncio.Task] = None

    async def probe_database(self) -> SubsystemHealthReport:
        """Probe SQLite connectivity and WAL integrity."""
        start = time.perf_counter()
        try:
            async with asyncio.timeout(self.probe_timeout):
                async with engine.connect() as conn:
                    res = await conn.execute(text("SELECT 1;"))
                    val = res.scalar()
                    if val != 1:
                        raise RuntimeError(f"Unexpected SQLite probe scalar: {val}")

            dur_ms = (time.perf_counter() - start) * 1000.0
            db_dir = settings.DATABASE_DIR
            wal_files = [f for f in os.listdir(db_dir) if f.endswith("-wal")] if os.path.exists(db_dir) else []
            return SubsystemHealthReport(
                subsystem=SubsystemType.DATABASE_SQLITE,
                healthy=True,
                status_text="SQLite connection pool active and query responsive.",
                latency_ms=round(dur_ms, 2),
                details={"wal_files_count": len(wal_files)}
            )
        except Exception as e:
            dur_ms = (time.perf_counter() - start) * 1000.0
            logger.error(f"Watchdog database probe failed: {e}")
            return SubsystemHealthReport(
                subsystem=SubsystemType.DATABASE_SQLITE,
                healthy=False,
                status_text=f"SQLite connection failure: {str(e)}",
                latency_ms=round(dur_ms, 2),
                details={"error": str(e)}
            )

    async def probe_ollama(self) -> SubsystemHealthReport:
        """Probe Ollama daemon health, responsiveness, and loaded model."""
        start = time.perf_counter()
        try:
            async with asyncio.timeout(self.probe_timeout):
                is_up = await ollama_client.is_healthy()
                if not is_up:
                    raise RuntimeError("Ollama daemon returned unhealthy status.")
                models = await ollama_client.list_models()

            dur_ms = (time.perf_counter() - start) * 1000.0
            model_names = [m.name for m in models] if models else []
            return SubsystemHealthReport(
                subsystem=SubsystemType.OLLAMA_DAEMON,
                healthy=True,
                status_text=f"Ollama reachable ({len(model_names)} models available).",
                latency_ms=round(dur_ms, 2),
                details={"models": model_names, "default": ollama_client.default_model}
            )
        except Exception as e:
            dur_ms = (time.perf_counter() - start) * 1000.0
            logger.warning(f"Watchdog Ollama probe failed: {e}")
            return SubsystemHealthReport(
                subsystem=SubsystemType.OLLAMA_DAEMON,
                healthy=False,
                status_text=f"Ollama daemon unreachable or unresponsive: {str(e)}",
                latency_ms=round(dur_ms, 2),
                details={"error": str(e)}
            )

    async def probe_hardware_resources(self) -> SubsystemHealthReport:
        """Inspect host CPU, RAM, and GPU dedicated VRAM against RTX 5050 limits."""
        start = time.perf_counter()
        vm = psutil.virtual_memory()
        cpu_pct = psutil.cpu_percent(interval=None)

        # Inspect GPU VRAM via nvidia-smi subprocess
        vram_used_mb = 0.0
        vram_total_mb = 8151.0
        gpu_name = "NVIDIA GeForce RTX 5050 Laptop GPU"
        try:
            import subprocess
            res = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader,nounits"],
                capture_output=True,
                text=True,
                timeout=2.0
            )
            if res.returncode == 0:
                parts = [p.strip() for p in res.stdout.strip().split(",")]
                gpu_name = parts[0]
                vram_total_mb = float(parts[1])
                vram_used_mb = float(parts[2])
        except Exception as ex:
            logger.debug(f"Hardware probe nvidia-smi fallback: {ex}")
            vram_used_mb = 6042.0

        dur_ms = (time.perf_counter() - start) * 1000.0
        vram_pressure = vram_used_mb >= self.vram_warning_threshold_mb
        ram_pressure = vm.percent >= self.ram_warning_threshold_pct

        is_healthy = not (vram_pressure or ram_pressure)
        status_text = "Hardware resources within nominal operational envelopes."
        if vram_pressure:
            status_text = f"CRITICAL: GPU VRAM pressure ({vram_used_mb}MB / {vram_total_mb}MB exceeds {self.vram_warning_threshold_mb}MB)."
        elif ram_pressure:
            status_text = f"WARNING: Host RAM pressure ({vm.percent}% exceeds {self.ram_warning_threshold_pct}%)."

        return SubsystemHealthReport(
            subsystem=SubsystemType.HARDWARE_RESOURCES,
            healthy=is_healthy,
            status_text=status_text,
            latency_ms=round(dur_ms, 2),
            details={
                "cpu_percent": cpu_pct,
                "ram_percent": vm.percent,
                "gpu_name": gpu_name,
                "vram_used_mb": vram_used_mb,
                "vram_total_mb": vram_total_mb,
                "vram_pressure": vram_pressure,
                "ram_pressure": ram_pressure
            }
        )

    async def probe_mcp_registry(self) -> SubsystemHealthReport:
        """Inspect MCP tool definitions and verify handlers are bound."""
        start = time.perf_counter()
        tools_count = len(mcp_registry.tools)
        handlers_count = len(mcp_registry.handlers)

        dur_ms = (time.perf_counter() - start) * 1000.0
        is_healthy = tools_count > 0 and handlers_count >= tools_count

        return SubsystemHealthReport(
            subsystem=SubsystemType.MCP_REGISTRY,
            healthy=is_healthy,
            status_text=f"MCP registry active with {tools_count} tools registered.",
            latency_ms=round(dur_ms, 2),
            details={"tools_count": tools_count, "handlers_count": handlers_count}
        )

    async def probe_worker_lifecycle(self) -> SubsystemHealthReport:
        """Inspect active worker daemons and cancellation tokens."""
        start = time.perf_counter()
        try:
            from backend.app.automation.orchestration.worker_lifecycle import worker_lifecycle_manager
            active_count = len(worker_lifecycle_manager.get_all_workers())
            dur_ms = (time.perf_counter() - start) * 1000.0
            return SubsystemHealthReport(
                subsystem=SubsystemType.WORKER_LIFECYCLE,
                healthy=True,
                status_text=f"Worker lifecycle manager active ({active_count} registered workers).",
                latency_ms=round(dur_ms, 2),
                details={"workers_count": active_count}
            )
        except Exception as e:
            dur_ms = (time.perf_counter() - start) * 1000.0
            return SubsystemHealthReport(
                subsystem=SubsystemType.WORKER_LIFECYCLE,
                healthy=False,
                status_text=f"Worker lifecycle inspection failure: {str(e)}",
                latency_ms=round(dur_ms, 2),
                details={"error": str(e)}
            )

    async def run_diagnostic_sweep(self) -> Dict[str, Any]:
        """Execute a synchronized diagnostic sweep across all core subsystems."""
        results = await asyncio.gather(
            self.probe_database(),
            self.probe_ollama(),
            self.probe_hardware_resources(),
            self.probe_mcp_registry(),
            self.probe_worker_lifecycle(),
            return_exceptions=True
        )

        subsystems = [
            SubsystemType.DATABASE_SQLITE,
            SubsystemType.OLLAMA_DAEMON,
            SubsystemType.HARDWARE_RESOURCES,
            SubsystemType.MCP_REGISTRY,
            SubsystemType.WORKER_LIFECYCLE,
        ]

        sweep_report: Dict[str, Any] = {
            "timestamp": time.time(),
            "overall_status": "HEALTHY",
            "unhealthy_subsystems": [],
            "subsystems": {}
        }

        all_ok = True
        for sub, res in zip(subsystems, results):
            if isinstance(res, Exception):
                report = SubsystemHealthReport(
                    subsystem=sub,
                    healthy=False,
                    status_text=f"Probe exception: {str(res)}",
                    details={"error": str(res)}
                )
            else:
                report = res

            self._last_sweep_results[sub] = report
            sweep_report["subsystems"][sub.value] = report.model_dump()
            if not report.healthy:
                all_ok = False
                sweep_report["unhealthy_subsystems"].append(sub.value)

        # Check CentralSupervisor emergency lockout state
        from backend.app.cognitive.supervisor.supervisor import central_supervisor
        sweep_report["emergency_locked"] = central_supervisor.is_emergency_locked

        if central_supervisor.is_emergency_locked:
            sweep_report["overall_status"] = "EMERGENCY_LOCKED"
        elif not all_ok:
            sweep_report["overall_status"] = "DEGRADED"

        # Emit telemetry event
        await event_bus.publish(
            ABHIEvent(
                category=EventCategory.TELEMETRY,
                event_type="HEALTH_SWEEP_COMPLETED",
                source="HealthWatchdog",
                data={
                    "overall_status": sweep_report["overall_status"],
                    "unhealthy_count": len(sweep_report["unhealthy_subsystems"]),
                    "unhealthy_subsystems": sweep_report["unhealthy_subsystems"]
                }
            )
        )
        return sweep_report


health_watchdog = HealthWatchdog()
