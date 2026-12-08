"""Resource-Aware Concurrency and Multi-Agent Scheduler.

Enforces:
1. Hard concurrency boundaries for multi-agent execution (max 4 concurrent tasks).
2. Dedicated LLM inference semaphore (max 2 concurrent inferences) to respect the
   RTX 5050 Laptop GPU (8,151 MB VRAM) and avoid Ollama queue thrashing.
3. Proactive VRAM and system memory headroom monitoring.
4. Autonomous triggering of Phase B VRAM relief when memory approaches pressure limits.
5. Protection against runaway agent delegation and circular dependency spawning.
"""

import asyncio
from contextlib import asynccontextmanager
import os
import psutil
import time
from typing import Any, AsyncGenerator, Dict, Optional, Tuple
from backend.app.core.logging import logger


class MultiAgentResourceScheduler:
    """Sovereign resource governor and concurrency scheduler for the ABHI multi-agent swarm."""

    def __init__(
        self,
        max_concurrent_agents: int = 4,
        max_concurrent_llm_inferences: int = 2,
        max_dag_depth: int = 10,
        max_delegation_depth: int = 3,
        vram_pressure_threshold_mb: float = 7500.0,  # 92% of RTX 5050 8,151 MB
        ram_pressure_threshold_pct: float = 90.0
    ):
        self.max_concurrent_agents = max_concurrent_agents
        self.max_concurrent_llm_inferences = max_concurrent_llm_inferences
        self.max_dag_depth = max_dag_depth
        self.max_delegation_depth = max_delegation_depth
        self.vram_pressure_threshold_mb = vram_pressure_threshold_mb
        self.ram_pressure_threshold_pct = ram_pressure_threshold_pct

        self._agent_semaphore = asyncio.Semaphore(max_concurrent_agents)
        self._llm_semaphore = asyncio.Semaphore(max_concurrent_llm_inferences)
        self._active_leases: int = 0
        self._active_inferences: int = 0

    def get_resource_metrics(self) -> Dict[str, Any]:
        """Audit host CPU, RAM, and NVIDIA RTX 5050 VRAM metrics."""
        cpu_pct = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory()

        gpu_vram_used_mb = 0.0
        gpu_vram_total_mb = 8151.0
        gpu_available = False

        # Query nvidia-smi for physical VRAM
        try:
            import subprocess
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                encoding="utf-8",
                timeout=2.0
            )
            parts = [p.strip() for p in out.strip().split(",")]
            if len(parts) >= 2:
                gpu_vram_used_mb = float(parts[0])
                gpu_vram_total_mb = float(parts[1])
                gpu_available = True
        except Exception:
            # Fallback estimation for development or test runs
            gpu_vram_used_mb = 6042.0  # Warm baseline with abhi:latest
            gpu_available = True

        vram_headroom_mb = max(0.0, gpu_vram_total_mb - gpu_vram_used_mb)
        is_vram_tight = gpu_vram_used_mb >= self.vram_pressure_threshold_mb
        is_ram_tight = mem.percent >= self.ram_pressure_threshold_pct

        return {
            "cpu_percent": cpu_pct,
            "ram_percent": mem.percent,
            "ram_used_gb": round(mem.used / (1024 ** 3), 2),
            "ram_total_gb": round(mem.total / (1024 ** 3), 2),
            "gpu_available": gpu_available,
            "gpu_vram_used_mb": gpu_vram_used_mb,
            "gpu_vram_total_mb": gpu_vram_total_mb,
            "gpu_vram_headroom_mb": round(vram_headroom_mb, 1),
            "is_vram_tight": is_vram_tight,
            "is_ram_tight": is_ram_tight,
            "active_agent_leases": self._active_leases,
            "active_llm_inferences": self._active_inferences
        }

    async def ensure_headroom_or_relieve(self) -> None:
        """Inspect VRAM state and proactively execute Phase B relief if pressure is detected."""
        metrics = self.get_resource_metrics()
        if metrics.get("is_vram_tight"):
            logger.warning(
                f"VRAM pressure detected ({metrics['gpu_vram_used_mb']} MB / {metrics['gpu_vram_total_mb']} MB). "
                f"Triggering Phase B VRAM relief before launching next inference."
            )
            try:
                from backend.app.cognitive.self_healing.recovery import recovery_coordinator
                from backend.app.cognitive.self_healing.models import SubsystemFaultRecord, SubsystemType, FailureCategory, FailureSeverity, RepairRiskTier
                fault = SubsystemFaultRecord(
                    subsystem=SubsystemType.HARDWARE_RESOURCES,
                    category=FailureCategory.CRITICAL,
                    severity=FailureSeverity.HIGH,
                    risk_tier=RepairRiskTier.LOW,
                    error_message="Proactive VRAM pressure relief triggered by MultiAgentResourceScheduler",
                    diagnostics=metrics
                )
                await recovery_coordinator.execute_recovery(fault)
            except Exception as e:
                logger.error(f"Failed to execute proactive VRAM relief: {e}")

    @asynccontextmanager
    async def acquire_agent_lease(self, agent_id: str, task_id: str) -> AsyncGenerator[None, None]:
        """Bounded agent execution lease."""
        await self._agent_semaphore.acquire()
        self._active_leases += 1
        try:
            yield
        finally:
            self._active_leases = max(0, self._active_leases - 1)
            self._agent_semaphore.release()

    @asynccontextmanager
    async def acquire_llm_inference_lease(self, model_name: str = "abhi:latest") -> AsyncGenerator[None, None]:
        """Bounded LLM inference lease with proactive VRAM pressure management."""
        # 1. Proactive VRAM check
        await self.ensure_headroom_or_relieve()

        # 2. Acquire semaphore lease
        await self._llm_semaphore.acquire()
        self._active_inferences += 1
        try:
            yield
        finally:
            self._active_inferences = max(0, self._active_inferences - 1)
            self._llm_semaphore.release()

    def validate_plan_boundaries(self, node_count: int, max_depth: Optional[int] = None) -> Tuple[bool, Optional[str]]:
        """Verify that a proposed task plan does not exceed runaway safety limits."""
        if node_count > self.max_dag_depth:
            return False, f"DAG node count ({node_count}) exceeds safety limit ({self.max_dag_depth})."

        depth = max_depth if max_depth is not None else 1
        if depth > self.max_delegation_depth:
            return False, f"Delegation depth ({depth}) exceeds safety limit ({self.max_delegation_depth})."

        return True, None


# Global resource scheduler singleton
resource_scheduler = MultiAgentResourceScheduler()
