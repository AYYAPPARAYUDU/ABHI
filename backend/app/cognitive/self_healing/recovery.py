"""Autonomous Recovery Coordinator (Phase B).

Executes safe, verified recovery strategies under CentralSupervisor governance with circuit-breaker protection.
"""

import asyncio
import gc
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import text

from backend.app.cognitive.self_healing.models import (
    CodePatch,
    FailureCategory,
    FailureSeverity,
    RecoveryActionRecord,
    RecoveryPlaybook,
    RecoveryStrategyType,
    RepairRiskTier,
    RepairStatus,
    SubsystemType,
)
from backend.app.cognitive.self_healing.patcher import safe_patcher
from backend.app.cognitive.self_healing.persistence import self_healing_repo
from backend.app.cognitive.self_healing.verifier import recovery_verifier
from backend.app.cognitive.supervisor.supervisor import central_supervisor
from backend.app.core.event_bus import ABHIEvent, EventCategory, event_bus
from backend.app.core.logging import logger
from backend.app.jarvis_modules.mcp_registry import mcp_registry
from backend.app.services.llm.ollama_client import ollama_client
from backend.app.services.memory.database import engine


class RecoveryCoordinator:
    """Orchestrates deterministic, supervisor-governed recovery actions."""

    def __init__(
        self,
        max_consecutive_failures: int = 3,
        circuit_cooldown_seconds: float = 300.0,
    ):
        self.max_failures = max_consecutive_failures
        self.cooldown_seconds = circuit_cooldown_seconds
        # Maps fingerprint/subsystem -> list of failure timestamps
        self._failure_window: Dict[str, List[float]] = {}
        # Concurrency: Subsystem serialization locks to prevent duplicate simultaneous recoveries
        self._subsystem_locks: Dict[SubsystemType, asyncio.Lock] = {}

    def _is_circuit_broken(self, key: str) -> bool:
        """Check if circuit breaker has tripped for this failure key."""
        now = time.time()
        failures = self._failure_window.get(key, [])
        # Retain only timestamps within the sliding window
        valid_failures = [t for t in failures if (now - t) <= self.cooldown_seconds]
        self._failure_window[key] = valid_failures
        return len(valid_failures) >= self.max_failures

    def _record_failure(self, key: str):
        """Record a failure event in the circuit breaker sliding window."""
        now = time.time()
        if key not in self._failure_window:
            self._failure_window[key] = []
        self._failure_window[key].append(now)

    def reset_circuit(self, key: Optional[str] = None):
        """Reset circuit breaker counters."""
        if key:
            self._failure_window.pop(key, None)
        else:
            self._failure_window.clear()
        logger.info(f"RecoveryCoordinator: Circuit breaker reset for '{key or 'ALL'}'.")

    # =========================================================================
    # Strategy Handlers
    # =========================================================================

    async def _strategy_sqlite_reconnect(self) -> Dict[str, Any]:
        """Execute SQLite WAL checkpoint and re-establish clean connection pool with lock resilience."""
        logger.info("Executing SQLite WAL checkpoint and connection pool reset...")
        checkpoint_mode = "PASSIVE"
        try:
            async with asyncio.timeout(5.0):
                async with engine.connect() as conn:
                    await conn.execute(text("PRAGMA busy_timeout=5000;"))
                    try:
                        await conn.execute(text("PRAGMA wal_checkpoint(TRUNCATE);"))
                        checkpoint_mode = "TRUNCATED"
                    except Exception as ex_tr:
                        logger.warning(f"TRUNCATE checkpoint contended, falling back to PASSIVE: {ex_tr}")
                        await conn.execute(text("PRAGMA wal_checkpoint(PASSIVE);"))
                        checkpoint_mode = "PASSIVE"
                    await conn.commit()
        except Exception as ex_cp:
            logger.warning(f"WAL checkpoint encountered lock contention: {ex_cp}. Proceeding with connection pool disposal.")
            checkpoint_mode = f"DEFERRED_LOCK_BUSY ({str(ex_cp)[:50]})"

        # 2. Dispose stale connection pool
        await engine.dispose()

        # 3. Test fresh connection responsiveness
        async with engine.connect() as fresh_conn:
            res = await fresh_conn.execute(text("SELECT 1;"))
            if res.scalar() != 1:
                raise RuntimeError("Fresh SQLite connection verification failed.")

        return {"wal_checkpoint": checkpoint_mode, "engine_pool": "DISPOSED_AND_REINITIALIZED", "connection_verified": True}

    async def _strategy_ollama_reset(self) -> Dict[str, Any]:
        """Reset Ollama client sessions and refresh active connections."""
        logger.info("Executing Ollama client session reset...")
        ollama_client._async_client = None
        ollama_client.last_stream_tool_calls = None
        # Ping health probe to warm new connection
        is_up = await ollama_client.is_healthy()
        return {"session_reset": True, "daemon_reachable": is_up}

    async def _strategy_mcp_reconnect(self) -> Dict[str, Any]:
        """Re-bind standard MCP tool definitions and handlers."""
        logger.info("Executing MCP tool registry re-registration...")
        mcp_registry._register_standard_mcp_tools()
        return {"tools_rebound": len(mcp_registry.tools), "handlers_rebound": len(mcp_registry.handlers)}

    async def _strategy_vram_relief(self) -> Dict[str, Any]:
        """Evict idle neural models and collect Python garbage to relieve GPU memory pressure with active inference protection."""
        logger.info("Executing VRAM pressure relief: inspecting active inference and unloading idle models...")

        # 1. Active Inference Protection
        if hasattr(ollama_client, "is_inference_active") and ollama_client.is_inference_active():
            logger.warning("Active model inference detected in-flight. Deferring weight eviction to protect active user request.")
            collected = gc.collect()
            return {
                "idle_models_evicted": False,
                "active_inference_protected": True,
                "gc_objects_collected": collected,
                "message": "Model weight eviction deferred: active inference running"
            }

        # 2. Idle Model Eviction
        evicted = False
        try:
            await ollama_client.generate(prompt="", model=ollama_client.default_model, keep_alive="0s")
            evicted = True
        except Exception as ex:
            logger.debug(f"Ollama keep-alive eviction note: {ex}")

        # 3. Python Garbage Collection
        collected = gc.collect()
        return {"idle_models_evicted": evicted, "active_inference_protected": False, "gc_objects_collected": collected}

    async def _strategy_task_recovery(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Recover an interrupted task without blindly re-executing uncertain mutating actions."""
        task_id = context.get("task_id")
        if not task_id:
            return {"recovered": False, "reason": "No task_id in recovery context"}

        status_obj = central_supervisor.get_task_status(task_id)
        if not status_obj:
            return {"recovered": False, "reason": f"Task '{task_id}' not found"}

        # Check if task is in OUTCOME_UNCERTAIN state or mutating tool timed out
        is_uncertain = (
            context.get("outcome_uncertain", False)
            or context.get("state") == "OUTCOME_UNCERTAIN"
            or context.get("failure_category") == FailureCategory.OUTCOME_UNCERTAIN.value
        )
        if is_uncertain:
            # Mutating action outcome is uncertain -> Do NOT retry blindly! Require operator reconciliation.
            await central_supervisor.pause_task(task_id, reason="Outcome uncertain on previous tool action. Operator review required.")
            return {
                "recovered": True,
                "reconciliation_required": True,
                "task_id": task_id,
                "status": "PAUSED_FOR_OPERATOR_REVIEW",
                "action": "Flagged for manual operator review"
            }

        # Otherwise, safe to resume or unblock
        resumed = await central_supervisor.resume_task(task_id)
        return {"recovered": resumed, "task_id": task_id, "status": "RESUMED"}

    async def _strategy_worker_restart(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Restart an eligible crashed worker instance."""
        from backend.app.automation.orchestration.worker_lifecycle import worker_lifecycle_manager
        worker_id = context.get("worker_id", "windows_desktop_worker")
        restarted = worker_lifecycle_manager.restart_worker(worker_id)
        return {"worker_id": worker_id, "restarted": restarted}

    async def _strategy_code_patch(self, patch: Optional[CodePatch], recovery_id: str, risk_tier: RepairRiskTier) -> Dict[str, Any]:
        """Safely apply code patch with strict allowlists, approval validation, and rollback."""
        if not patch:
            raise ValueError("No CodePatch provided for CODE_PATCH_APPLICATION strategy.")

        # Strict safety validation (path allowlists, size bounds, protected paths)
        is_safe, safety_err = safe_patcher.validate_patch_safety(patch, risk_tier)
        if not is_safe:
            raise RuntimeError(f"Patch safety validation failed: {safety_err}")

        applied, err, backup_path = safe_patcher.apply_patch(patch, recovery_id)
        if not applied or not backup_path:
            raise RuntimeError(f"Patch application failed: {err}")

        # If test command provided, validate
        if patch.test_command:
            ok, out = safe_patcher.run_validation_command(patch.test_command)
            if not ok:
                safe_patcher.rollback(patch.target_file, backup_path)
                raise RuntimeError(f"Validation command failed after patch. Rolled back. Output: {out[:200]}")

        return {"patch_applied": True, "target_file": patch.target_file, "backup": str(backup_path)}

    # =========================================================================
    # Master Execution Engine
    # =========================================================================

    async def execute_recovery(
        self,
        incident_id: str,
        subsystem: SubsystemType,
        failure_category: FailureCategory,
        severity: FailureSeverity,
        strategy: RecoveryStrategyType,
        risk_tier: RepairRiskTier = RepairRiskTier.LOW,
        context: Optional[Dict[str, Any]] = None,
        patch: Optional[CodePatch] = None,
        task_id: Optional[str] = None,
        approval_id: Optional[str] = None,
    ) -> RecoveryActionRecord:
        """Execute recovery under strict CentralSupervisor governance, circuit breakers, and verification."""
        # Concurrency: Serialize recovery attempts per subsystem to prevent duplicate race conditions
        lock = self._subsystem_locks.setdefault(subsystem, asyncio.Lock())
        async with lock:
            start_ts = time.perf_counter()
            recovery_id = f"REC-{uuid.uuid4().hex[:10]}"
            circuit_key = f"{subsystem.value}:{strategy.value}"
            exec_context = dict(context or {})
            if task_id:
                exec_context["task_id"] = task_id

            # 1. Gate: Central Supervisor Emergency Lockout Check
            if central_supervisor.is_emergency_locked:
                dur_ms = (time.perf_counter() - start_ts) * 1000.0
                logger.warning(f"Recovery '{recovery_id}' REJECTED: CentralSupervisor is emergency-locked.")
                rec = RecoveryActionRecord(
                    recovery_id=recovery_id,
                    incident_id=incident_id,
                    subsystem=subsystem,
                    failure_category=failure_category,
                    severity=severity,
                    strategy=strategy,
                    status=RepairStatus.REJECTED,
                    risk_tier=risk_tier,
                    error_message="Recovery blocked: CentralSupervisor is locked in EMERGENCY_STOP state.",
                    duration_ms=round(dur_ms, 2)
                )
                await self_healing_repo.save_recovery_action(rec)
                return rec

            # 2. Gate: Circuit Breaker Check (Prevents infinite recovery loops)
            if self._is_circuit_broken(circuit_key):
                dur_ms = (time.perf_counter() - start_ts) * 1000.0
                msg = f"Circuit breaker TRIPPED for [{circuit_key}]: Exceeded {self.max_failures} failures in {self.cooldown_seconds}s. Automated recovery suspended."
                logger.critical(msg)
                rec = RecoveryActionRecord(
                    recovery_id=recovery_id,
                    incident_id=incident_id,
                    subsystem=subsystem,
                    failure_category=failure_category,
                    severity=severity,
                    strategy=strategy,
                    status=RepairStatus.CIRCUIT_BROKEN,
                    risk_tier=risk_tier,
                    error_message=msg,
                    duration_ms=round(dur_ms, 2)
                )
                await self_healing_repo.save_recovery_action(rec)
                return rec

            # 3. Gate: Supervisor Approval Gate for PROTECTED Tier actions
            if risk_tier == RepairRiskTier.PROTECTED:
                if not approval_id or not task_id:
                    dur_ms = (time.perf_counter() - start_ts) * 1000.0
                    rec = RecoveryActionRecord(
                        recovery_id=recovery_id,
                        incident_id=incident_id,
                        subsystem=subsystem,
                        failure_category=failure_category,
                        severity=severity,
                        strategy=strategy,
                        status=RepairStatus.PENDING_APPROVAL,
                        risk_tier=risk_tier,
                        task_id=task_id,
                        error_message="Recovery requires explicit CentralSupervisor approval token due to PROTECTED risk tier.",
                        duration_ms=round(dur_ms, 2)
                    )
                    await self_healing_repo.save_recovery_action(rec)
                    return rec

                # Verify and consume the approval token
                consumed, auth_err = central_supervisor.consume_approval(
                    approval_id=approval_id,
                    task_id=task_id,
                    tool_name=f"recovery_{strategy.value.lower()}",
                    arguments={"incident_id": incident_id, "strategy": strategy.value}
                )
                if not consumed:
                    dur_ms = (time.perf_counter() - start_ts) * 1000.0
                    rec = RecoveryActionRecord(
                        recovery_id=recovery_id,
                        incident_id=incident_id,
                        subsystem=subsystem,
                        failure_category=failure_category,
                        severity=severity,
                        strategy=strategy,
                        status=RepairStatus.REJECTED,
                        risk_tier=risk_tier,
                        task_id=task_id,
                        approval_id=approval_id,
                        error_message=f"Supervisor approval token verification failed: {auth_err}",
                        duration_ms=round(dur_ms, 2)
                    )
                    await self_healing_repo.save_recovery_action(rec)
                    return rec

            # Re-check Emergency Lockout immediately before physical strategy dispatch
            if central_supervisor.is_emergency_locked:
                dur_ms = (time.perf_counter() - start_ts) * 1000.0
                rec = RecoveryActionRecord(
                    recovery_id=recovery_id,
                    incident_id=incident_id,
                    subsystem=subsystem,
                    failure_category=failure_category,
                    severity=severity,
                    strategy=strategy,
                    status=RepairStatus.REJECTED,
                    risk_tier=risk_tier,
                    task_id=task_id,
                    approval_id=approval_id,
                    error_message="Recovery blocked: CentralSupervisor is locked in EMERGENCY_STOP state.",
                    duration_ms=round(dur_ms, 2)
                )
                await self_healing_repo.save_recovery_action(rec)
                return rec

            # 4. Strategy Execution
            strategy_res: Dict[str, Any] = {}
            try:
                if strategy == RecoveryStrategyType.SQLITE_WAL_CHECKPOINT_RECONNECT:
                    strategy_res = await self._strategy_sqlite_reconnect()
                elif strategy == RecoveryStrategyType.OLLAMA_CLIENT_SESSION_RESET:
                    strategy_res = await self._strategy_ollama_reset()
                elif strategy == RecoveryStrategyType.MCP_TOOL_HANDLER_RECONNECT:
                    strategy_res = await self._strategy_mcp_reconnect()
                elif strategy == RecoveryStrategyType.VRAM_PRESSURE_RELIEF:
                    strategy_res = await self._strategy_vram_relief()
                elif strategy == RecoveryStrategyType.INTERRUPTED_TASK_RECOVERY:
                    strategy_res = await self._strategy_task_recovery(exec_context)
                elif strategy == RecoveryStrategyType.WORKER_DAEMON_RESTART:
                    strategy_res = await self._strategy_worker_restart(exec_context)
                elif strategy == RecoveryStrategyType.CODE_PATCH_APPLICATION:
                    strategy_res = await self._strategy_code_patch(patch, recovery_id, risk_tier)
                elif strategy == RecoveryStrategyType.MANUAL_RECONCILIATION_REQUIRED:
                    strategy_res = {"action": "Flagged for manual operator review", "reconciliation_pending": True}
                else:
                    raise ValueError(f"Unrecognized recovery strategy: {strategy}")
            except Exception as exc:
                dur_ms = (time.perf_counter() - start_ts) * 1000.0
                self._record_failure(circuit_key)
                logger.error(f"Recovery strategy execution crashed: {exc}")
                rec = RecoveryActionRecord(
                    recovery_id=recovery_id,
                    incident_id=incident_id,
                    subsystem=subsystem,
                    failure_category=failure_category,
                    severity=severity,
                    strategy=strategy,
                    status=RepairStatus.FAILED,
                    risk_tier=risk_tier,
                    task_id=task_id,
                    approval_id=approval_id,
                    error_message=str(exc),
                    duration_ms=round(dur_ms, 2)
                )
                await self_healing_repo.save_recovery_action(rec)
                return rec

            # 5. Closed-Loop Post-Recovery Physical Verification
            verified, verif_details = await recovery_verifier.verify_subsystem(subsystem, exec_context)
            dur_ms = (time.perf_counter() - start_ts) * 1000.0

            if verified:
                status = RepairStatus.VERIFIED_SUCCESS
                # Update Recovery Memory Playbook
                playbook_fp = f"{subsystem.value}:{failure_category.value}"
                existing_pb = await self_healing_repo.get_playbook(playbook_fp)
                if existing_pb:
                    existing_pb.success_count += 1
                    existing_pb.last_verified_at = time.time()
                    existing_pb.avg_recovery_ms = round((existing_pb.avg_recovery_ms + dur_ms) / 2.0, 2)
                    await self_healing_repo.save_playbook(existing_pb)
                else:
                    new_pb = RecoveryPlaybook(
                        fingerprint=playbook_fp,
                        subsystem=subsystem,
                        failure_category=failure_category,
                        verified_strategy=strategy,
                        success_count=1,
                        failure_count=0,
                        avg_recovery_ms=round(dur_ms, 2)
                    )
                    await self_healing_repo.save_playbook(new_pb)

                logger.info(f"Recovery [{recovery_id}] successfully VERIFIED in {round(dur_ms, 2)}ms.")
            else:
                self._record_failure(circuit_key)
                status = RepairStatus.FAILED
                logger.error(f"Recovery [{recovery_id}] executed but post-recovery verification FAILED.")

            rec = RecoveryActionRecord(
                recovery_id=recovery_id,
                incident_id=incident_id,
                subsystem=subsystem,
                failure_category=failure_category,
                severity=severity,
                strategy=strategy,
                status=status,
                risk_tier=risk_tier,
                approval_id=approval_id,
                task_id=task_id,
                verified=verified,
                verification_details={"strategy_result": strategy_res, "verification_probe": verif_details},
                duration_ms=round(dur_ms, 2)
            )
            await self_healing_repo.save_recovery_action(rec)

            # Emit recovery event on shared event bus
            await event_bus.publish(
                ABHIEvent(
                    category=EventCategory.AUTOMATION,
                    event_type="RECOVERY_COMPLETED" if verified else "RECOVERY_FAILED",
                    source="RecoveryCoordinator",
                    correlation_id=incident_id,
                    data={
                        "recovery_id": recovery_id,
                        "subsystem": subsystem.value,
                        "strategy": strategy.value,
                        "verified": verified,
                        "duration_ms": round(dur_ms, 2)
                    }
                )
            )
            return rec


recovery_coordinator = RecoveryCoordinator()
