"""Self-Healing and Autonomous Software Repair API Endpoints (Phase B)."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from backend.app.cognitive.self_healing.models import (
    CodePatch,
    DefectReport,
    DefectSource,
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
from backend.app.cognitive.self_healing.engine import self_healing_engine
from backend.app.cognitive.self_healing.monitor import health_watchdog
from backend.app.cognitive.self_healing.persistence import self_healing_repo
from backend.app.cognitive.supervisor.supervisor import central_supervisor

router = APIRouter(prefix="/self-healing", tags=["Self-Healing Engineering Core"])


class IngestDefectRequest(BaseModel):
    source: DefectSource = DefectSource.FRONTEND_TELEMETRY
    error_type: str
    message: str
    stack_trace: Optional[str] = None
    component: str = "frontend"
    reproduction_command: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


class InitiateRepairRequest(BaseModel):
    defect_id: str
    candidate_files: Optional[List[str]] = None


class ExecuteRepairRequest(BaseModel):
    repair_id: str
    patch: CodePatch
    test_command: Optional[str] = None
    is_approved: bool = False


class RollbackRequest(BaseModel):
    repair_id: str


class TriggerHealingRequest(BaseModel):
    subsystem: Optional[SubsystemType] = None
    error_type: str = "RuntimeError"
    message: str
    component: str = "system"
    context: Optional[Dict[str, Any]] = None
    task_id: Optional[str] = None
    approval_id: Optional[str] = None


class ResetCircuitRequest(BaseModel):
    subsystem: Optional[SubsystemType] = None


@router.get("/status")
async def get_self_healing_status():
    """Retrieve self-healing operational status, circuit breaker states, and defect counts."""
    base_status = self_healing_engine.get_healing_status()
    records = await self_healing_repo.list_records(limit=5)
    actions = await self_healing_repo.list_recovery_actions(limit=5)
    playbooks = await self_healing_repo.list_playbooks()
    return {
        **base_status,
        "total_repairs_recorded": len(records),
        "total_playbooks_cached": len(playbooks),
        "recent_repairs": [r.model_dump() for r in records],
        "recent_recovery_actions": [a.model_dump() for a in actions]
    }


@router.get("/health-sweep", response_model=Dict[str, Any])
async def run_health_sweep():
    """Run an immediate diagnostic health sweep across all subsystems."""
    return await health_watchdog.run_diagnostic_sweep()


@router.post("/auto-heal")
async def run_full_system_healing(approval_id: Optional[str] = Query(None)):
    """Diagnose all unhealthy subsystems and autonomously execute verified recoveries."""
    if central_supervisor.is_emergency_locked:
        raise HTTPException(status_code=423, detail="System recovery locked: CentralSupervisor emergency stop is active.")
    return await self_healing_engine.run_full_system_healing(approval_id=approval_id)


@router.post("/heal-subsystem", response_model=RecoveryActionRecord)
async def heal_subsystem(req: TriggerHealingRequest):
    """Trigger autonomous fault diagnosis and recovery for a specific incident."""
    if central_supervisor.is_emergency_locked:
        raise HTTPException(status_code=423, detail="Subsystem recovery locked: CentralSupervisor emergency stop is active.")
    return await self_healing_engine.handle_subsystem_fault(
        subsystem=req.subsystem,
        error_type=req.error_type,
        message=req.message,
        component=req.component,
        context=req.context,
        task_id=req.task_id,
        approval_id=req.approval_id
    )


@router.get("/playbooks", response_model=List[RecoveryPlaybook])
async def list_recovery_playbooks():
    """List all verified recovery playbooks stored in memory."""
    return await self_healing_repo.list_playbooks()


@router.get("/actions", response_model=List[RecoveryActionRecord])
async def list_recovery_actions(limit: int = Query(50, ge=1, le=200)):
    """List recent recovery actions and their execution records."""
    return await self_healing_repo.list_recovery_actions(limit=limit)


@router.post("/circuit-breaker/reset")
async def reset_circuit_breaker(req: ResetCircuitRequest):
    """Reset circuit breaker counters for a subsystem or all subsystems."""
    if central_supervisor.is_emergency_locked:
        raise HTTPException(status_code=423, detail="Circuit breaker reset denied: CentralSupervisor emergency stop is active.")
    self_healing_engine.reset_circuit_breaker(req.subsystem)
    return {
        "status": "success",
        "message": f"Circuit breaker reset for {req.subsystem.value if req.subsystem else 'all subsystems'}."
    }


# =============================================================================
# Legacy & Auxiliary AST Code Patching Endpoints (Retained for Compatibility)
# =============================================================================

@router.get("/defects", response_model=List[DefectReport])
async def list_active_defects():
    """List all currently active / unresolved defects."""
    return defect_detector.list_active_defects()


@router.post("/defects", response_model=DefectReport)
async def report_defect(req: IngestDefectRequest):
    """Ingest a runtime defect report with sanitization and deduplication."""
    return defect_detector.record_defect(
        source=req.source,
        error_type=req.error_type,
        message=req.message,
        stack_trace=req.stack_trace,
        component=req.component,
        reproduction_command=req.reproduction_command,
        context=req.context
    )


@router.get("/history", response_model=List[RepairRecord])
async def list_repair_history(limit: int = Query(50, ge=1, le=200)):
    """List historical self-healing repair attempts and outcomes."""
    return await self_healing_repo.list_records(limit=limit)


@router.post("/diagnose")
async def diagnose_defect(req: InitiateRepairRequest):
    """Diagnose defect using local LLM without applying changes."""
    defect = defect_detector.get_defect(req.defect_id)
    if not defect:
        raise HTTPException(status_code=404, detail=f"Defect '{req.defect_id}' not found.")

    record, diagnosis = await self_healing_engine.initiate_repair_workflow(
        defect=defect,
        candidate_files=req.candidate_files
    )
    return {
        "repair_record": record.model_dump(),
        "diagnosis": diagnosis.model_dump()
    }


@router.post("/execute", response_model=RepairRecord)
async def execute_repair(req: ExecuteRepairRequest):
    """Apply validated patch with automated tests, approval enforcement, and rollback safety."""
    if central_supervisor.is_emergency_locked:
        raise HTTPException(status_code=423, detail="Code repair locked: CentralSupervisor emergency stop is active.")
    if not req.is_approved:
        raise HTTPException(
            status_code=403,
            detail="Autonomous code patching is disabled without explicit operator approval (is_approved=True)."
        )
    try:
        return await self_healing_engine.execute_repair(
            repair_id=req.repair_id,
            patch=req.patch,
            test_command=req.test_command,
            is_approved=req.is_approved
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Self-repair execution failed: {str(e)}")


@router.post("/rollback")
async def rollback_repair(req: RollbackRequest):
    """Roll back a previous self-repair modification."""
    if central_supervisor.is_emergency_locked:
        raise HTTPException(status_code=423, detail="Rollback locked: CentralSupervisor emergency stop is active.")
    ok = await self_healing_engine.rollback_repair(req.repair_id)
    if not ok:
        raise HTTPException(status_code=400, detail=f"Rollback failed or no backup available for '{req.repair_id}'.")
    return {"status": "success", "repair_id": req.repair_id, "message": "Successfully rolled back."}
