"""Self-Healing Engine (Phase B Unified Master Architecture).

Coordinates continuous health monitoring, automated root-cause diagnosis,
supervisor-governed recovery execution, closed-loop physical verification,
circuit breaker state management, and memory playbooks.
"""

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.app.cognitive.self_healing.models import (
    CodePatch,
    DefectReport,
    DiagnosisHypothesis,
    FailureCategory,
    FailureSeverity,
    RecoveryActionRecord,
    RecoveryPlaybook,
    RecoveryStrategyType,
    RepairRecord,
    RepairRiskTier,
    RepairStatus,
    SubsystemHealthReport,
    SubsystemType,
)
from backend.app.cognitive.self_healing.detection import defect_detector
from backend.app.cognitive.self_healing.diagnosis import diagnosis_engine
from backend.app.cognitive.self_healing.monitor import health_watchdog
from backend.app.cognitive.self_healing.patcher import safe_patcher
from backend.app.cognitive.self_healing.persistence import self_healing_repo
from backend.app.cognitive.self_healing.recovery import recovery_coordinator
from backend.app.cognitive.self_healing.verifier import recovery_verifier
from backend.app.core.logging import logger


class SelfHealingEngine:
    """End-to-end master coordinator for autonomous system healing and self-repair verification."""

    def __init__(self):
        self._pending_repairs: Dict[str, RepairRecord] = {}
        self.watchdog = health_watchdog
        self.diagnostician = diagnosis_engine
        self.coordinator = recovery_coordinator
        self.verifier = recovery_verifier
        self.repo = self_healing_repo

    async def initialize(self):
        """Initialize persistence and background health stores."""
        await self.repo.initialize()
        logger.info("SelfHealingEngine initialized successfully in Phase B mode.")

    # =========================================================================
    # Continuous Health Monitoring & Sweeps
    # =========================================================================

    async def run_health_sweep(self) -> SubsystemHealthReport:
        """Execute a full diagnostic sweep across all registered subsystems."""
        return await self.watchdog.run_diagnostic_sweep()

    # =========================================================================
    # Autonomous Fault Handling & Recovery Orchestration
    # =========================================================================

    async def handle_subsystem_fault(
        self,
        subsystem: Optional[SubsystemType] = None,
        error_type: str = "RuntimeError",
        message: str = "",
        component: str = "unknown",
        context: Optional[Dict[str, Any]] = None,
        task_id: Optional[str] = None,
        approval_id: Optional[str] = None,
        patch: Optional[CodePatch] = None
    ) -> RecoveryActionRecord:
        """Ingest a runtime error, diagnose root cause, select strategy, and execute recovery."""
        incident_id = f"INC-{uuid.uuid4().hex[:8]}"
        ctx = context or {}

        # 1. Infer subsystem if not explicitly provided
        target_subsystem = subsystem or self.diagnostician.classify_subsystem(error_type, message, component)

        # 2. Classify failure category & severity
        category = self.diagnostician.classify_failure_category(error_type, message)
        severity = self.diagnostician.classify_severity(category, message)

        # 3. Resolve strategy and required risk tier
        strategy, risk_tier, _ = self.diagnostician.resolve_strategy(target_subsystem, category, message)

        logger.info(
            f"Autonomous fault detected: [{incident_id}] subsystem={target_subsystem.value} "
            f"category={category.value} severity={severity.value} strategy={strategy.value} risk_tier={risk_tier.value}"
        )

        # 4. Route to recovery coordinator
        action_record = await self.coordinator.execute_recovery(
            incident_id=incident_id,
            subsystem=target_subsystem,
            failure_category=category,
            severity=severity,
            strategy=strategy,
            risk_tier=risk_tier,
            context=ctx,
            patch=patch,
            task_id=task_id,
            approval_id=approval_id,
        )

        return action_record

    async def run_full_system_healing(self, approval_id: Optional[str] = None) -> Dict[str, Any]:
        """Perform diagnostic sweep and autonomously heal all failing subsystems."""
        initial_sweep = await self.run_health_sweep()
        subsystems = initial_sweep.get("subsystems", {})
        actions_taken: List[RecoveryActionRecord] = []

        # Check SQLite Database
        db_info = subsystems.get(SubsystemType.DATABASE_SQLITE.value, {})
        if not db_info.get("healthy", False):
            err_msg = db_info.get("details", {}).get("error", "Database probe failed")
            rec = await self.handle_subsystem_fault(
                subsystem=SubsystemType.DATABASE_SQLITE,
                error_type="DatabaseUnavailable",
                message=err_msg,
                component="sqlite",
                approval_id=approval_id
            )
            actions_taken.append(rec)

        # Check Ollama Daemon
        ollama_info = subsystems.get(SubsystemType.OLLAMA_DAEMON.value, {})
        if not ollama_info.get("healthy", False):
            err_msg = ollama_info.get("details", {}).get("error", "Ollama daemon probe failed")
            rec = await self.handle_subsystem_fault(
                subsystem=SubsystemType.OLLAMA_DAEMON,
                error_type="OllamaConnectionRefused",
                message=err_msg,
                component="ollama",
                approval_id=approval_id
            )
            actions_taken.append(rec)

        # Check Hardware Resources (VRAM / RAM)
        hw_info = subsystems.get(SubsystemType.HARDWARE_RESOURCES.value, {})
        hw_details = hw_info.get("details", {})
        if hw_details.get("vram_pressure", False):
            rec = await self.handle_subsystem_fault(
                subsystem=SubsystemType.HARDWARE_RESOURCES,
                error_type="VRAMPressureExceeded",
                message=f"VRAM usage {hw_details.get('vram_used_mb')}MB exceeded warning threshold",
                component="hardware_monitor",
                context={"vram_used_mb": hw_details.get("vram_used_mb")},
                approval_id=approval_id
            )
            actions_taken.append(rec)

        # Check MCP Registry
        mcp_info = subsystems.get(SubsystemType.MCP_REGISTRY.value, {})
        if not mcp_info.get("healthy", False):
            rec = await self.handle_subsystem_fault(
                subsystem=SubsystemType.MCP_REGISTRY,
                error_type="MCPRegistryFault",
                message=mcp_info.get("status_text", "MCP Registry unhealthy"),
                component="mcp_registry",
                approval_id=approval_id
            )
            actions_taken.append(rec)

        # Run final verification sweep
        final_sweep = await self.run_health_sweep()
        final_subs = final_sweep.get("subsystems", {})
        all_healthy = (
            final_subs.get(SubsystemType.DATABASE_SQLITE.value, {}).get("healthy", False)
            and final_subs.get(SubsystemType.OLLAMA_DAEMON.value, {}).get("healthy", False)
            and not final_subs.get(SubsystemType.HARDWARE_RESOURCES.value, {}).get("details", {}).get("vram_pressure", False)
            and final_subs.get(SubsystemType.MCP_REGISTRY.value, {}).get("healthy", False)
        )

        return {
            "initial_sweep": initial_sweep,
            "actions_taken": [a.model_dump() for a in actions_taken],
            "final_sweep": final_sweep,
            "system_healthy": all_healthy
        }

    def get_healing_status(self) -> Dict[str, Any]:
        """Return operational summary of self-healing subsystem."""
        active_defects = defect_detector.list_active_defects()
        circuit_status = {
            subsystem.value: self.coordinator._is_circuit_broken(subsystem)
            for subsystem in SubsystemType
        }
        return {
            "status": "operational",
            "active_defects_count": len(active_defects),
            "circuit_breakers": circuit_status,
            "max_consecutive_failures": self.coordinator.max_failures,
            "circuit_cooldown_seconds": self.coordinator.cooldown_seconds,
        }

    def reset_circuit_breaker(self, subsystem: Optional[SubsystemType] = None):
        """Reset circuit breaker counters for a specific subsystem or all."""
        self.coordinator.reset_circuit(subsystem)

    # =========================================================================
    # Code Patching & AST Self-Repair (Auxiliary Strategy)
    # =========================================================================

    async def initiate_repair_workflow(
        self,
        defect: DefectReport,
        candidate_files: Optional[List[str]] = None,
        override_patch: Optional[CodePatch] = None
    ) -> Tuple[RepairRecord, DiagnosisHypothesis]:
        """Perform diagnosis and generate repair proposal."""
        repair_id = f"REP-{uuid.uuid4().hex[:8]}"

        # 1. Diagnose root cause
        diagnosis = await self.diagnostician.diagnose(defect, candidate_files)

        # 2. Formulate patch
        patches: List[CodePatch] = []
        if override_patch:
            patches.append(override_patch)

        record = RepairRecord(
            repair_id=repair_id,
            defect_id=defect.defect_id,
            status=RepairStatus.DIAGNOSED if not diagnosis.requires_approval else RepairStatus.PENDING_APPROVAL,
            risk_tier=diagnosis.risk_tier,
            defect_summary=f"[{defect.error_type}] {defect.message}",
            affected_files=diagnosis.affected_files,
            patches=patches,
            test_results={},
            rollback_available=True,
            backup_paths={},
            created_at=datetime.now(timezone.utc)
        )

        await self.repo.save_record(record)
        self._pending_repairs[repair_id] = record
        return record, diagnosis

    async def execute_repair(
        self,
        repair_id: str,
        patch: CodePatch,
        test_command: Optional[str] = None,
        is_approved: bool = False
    ) -> RepairRecord:
        """Apply patch, validate safety, execute tests, and verify or rollback."""
        record = await self.repo.get_record(repair_id) or self._pending_repairs.get(repair_id)
        if not record:
            raise ValueError(f"Repair record '{repair_id}' not found.")

        # Check safety & approval
        if record.risk_tier in [RepairRiskTier.MEDIUM, RepairRiskTier.PROTECTED] and not is_approved:
            record.status = RepairStatus.PENDING_APPROVAL
            record.error_message = f"Repair requires explicit approval due to {record.risk_tier.value} risk tier."
            await self.repo.save_record(record)
            return record

        # Validate patch constraints
        is_safe, safety_err = safe_patcher.validate_patch_safety(patch, record.risk_tier)
        if not is_safe:
            record.status = RepairStatus.REJECTED
            record.error_message = safety_err
            await self.repo.save_record(record)
            return record

        # Apply Patch
        record.status = RepairStatus.APPLYING
        applied, apply_err, backup_path = safe_patcher.apply_patch(patch, repair_id)
        if not applied or not backup_path:
            record.status = RepairStatus.FAILED
            record.error_message = f"Failed to apply patch: {apply_err}"
            await self.repo.save_record(record)
            return record

        record.patches = [patch]
        record.backup_paths[patch.target_file] = str(backup_path)

        # Run Validation Tests
        cmd = test_command or patch.test_command
        if cmd:
            record.status = RepairStatus.VERIFYING
            test_ok, test_output = safe_patcher.run_validation_command(cmd)
            record.test_results = {"command": cmd, "passed": test_ok, "output": test_output[:1000]}

            if not test_ok:
                # Test failed -> Rollback immediately!
                logger.warning(f"Self-repair validation failed for [{repair_id}]. Output:\n{test_output}\nRolling back...")
                safe_patcher.rollback(patch.target_file, backup_path)
                record.status = RepairStatus.ROLLED_BACK
                record.error_message = f"Validation test failed. Changes safely rolled back. Output: {test_output[:200]}"
                record.resolved_at = datetime.now(timezone.utc)
                await self.repo.save_record(record)
                return record

        # Validation passed
        record.status = RepairStatus.VERIFIED_SUCCESS
        record.resolved_at = datetime.now(timezone.utc)
        defect_detector.clear_resolved_defect(record.defect_id)
        await self.repo.save_record(record)
        logger.info(f"Self-repair [{repair_id}] successfully VERIFIED.")
        return record

    async def rollback_repair(self, repair_id: str) -> bool:
        """Manually rollback an applied repair."""
        record = await self.repo.get_record(repair_id)
        if not record or not record.backup_paths:
            return False

        all_ok = True
        for target_file, backup_str in record.backup_paths.items():
            ok = safe_patcher.rollback(target_file, Path(backup_str))
            if not ok:
                all_ok = False

        if all_ok:
            record.status = RepairStatus.ROLLED_BACK
            record.error_message = "Rolled back by operator."
            record.resolved_at = datetime.now(timezone.utc)
            await self.repo.save_record(record)
        return all_ok


self_healing_engine = SelfHealingEngine()
