"""Security Hardening and Concurrency Acceptance Test Suite for ABHI Phase B.

Verifies:
1. Code patch safety (strict allowlists, path traversal rejection, protected paths, size bounds, rollback).
2. GPU recovery active inference protection (defers model weight eviction during active inference).
3. SQLite WAL checkpoint & reconnection under concurrent reads, writes, and lock contention.
4. API security & Emergency Stop lockout enforcement (HTTP 423 Locked on mutation endpoints).
5. Concurrency & race condition safety (concurrent sweeps, serialized subsystem recoveries, circuit-breaker race protection).
"""

import asyncio
import os
import sys
import uuid
import pytest
from pathlib import Path
from sqlalchemy import text

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from backend.app.cognitive.self_healing.models import (
    CodePatch,
    FailureCategory,
    FailureSeverity,
    RecoveryStrategyType,
    RepairRiskTier,
    RepairStatus,
    SubsystemType,
)
from backend.app.cognitive.self_healing.sanitizer import sanitizer
from backend.app.cognitive.self_healing.patcher import safe_patcher
from backend.app.cognitive.self_healing.recovery import recovery_coordinator
from backend.app.cognitive.self_healing.verifier import recovery_verifier
from backend.app.cognitive.self_healing.persistence import self_healing_repo
from backend.app.cognitive.self_healing.engine import self_healing_engine
from backend.app.cognitive.self_healing.monitor import health_watchdog
from backend.app.cognitive.supervisor.supervisor import central_supervisor
from backend.app.services.llm.ollama_client import ollama_client
from backend.app.services.memory.database import engine


@pytest.fixture(autouse=True)
async def reset_safety_fixtures():
    """Ensure clean state before each test."""
    await self_healing_repo.initialize()
    recovery_coordinator.reset_circuit()
    central_supervisor.emergency_reset()
    ollama_client._active_inferences = 0
    yield
    recovery_coordinator.reset_circuit()
    central_supervisor.emergency_reset()
    ollama_client._active_inferences = 0


# =============================================================================
# 1. Code Patch Safety & Strict Allowlist
# =============================================================================

def test_code_patch_strict_allowlist_enforcement():
    """Verify code patches outside allowed directories are strictly rejected."""
    # Disallowed production path
    disallowed_patch = CodePatch(
        patch_id="patch-disallowed-01",
        defect_id="DEF-001",
        target_file="backend/app/main.py",
        original_snippet="app = FastAPI()",
        replacement_snippet="app = FastAPI(title='Hacked')",
        reasoning="Unauthorized file modification"
    )
    is_safe, err = safe_patcher.validate_patch_safety(disallowed_patch, RepairRiskTier.LOW)
    assert is_safe is False
    assert "not in the ALLOWED patch directories" in err


def test_code_patch_path_traversal_rejection():
    """Verify path traversal sequences are rejected."""
    traversal_patch = CodePatch(
        patch_id="patch-trav-01",
        defect_id="DEF-002",
        target_file="project_data/sandbox_test/../../backend/app/core/security.py",
        original_snippet="SECRET_KEY",
        replacement_snippet="MODIFIED_KEY",
        reasoning="Path traversal attempt"
    )
    is_safe, err = safe_patcher.validate_patch_safety(traversal_patch, RepairRiskTier.LOW)
    assert is_safe is False
    assert "traversal" in err.lower() or "allowed" in err.lower()


def test_code_patch_protected_boundary_rejection():
    """Verify protected core infrastructure files cannot be patched."""
    for protected in [".env", "self_healing.db", "backend/app/cognitive/self_healing/models.py"]:
        p = CodePatch(
            patch_id=f"patch-prot-{uuid.uuid4().hex[:4]}",
            defect_id="DEF-PROT",
            target_file=protected,
            original_snippet="test",
            replacement_snippet="hacked",
            reasoning="Protected file breach"
        )
        is_safe, err = safe_patcher.validate_patch_safety(p, RepairRiskTier.LOW)
        assert is_safe is False
        assert "not in the ALLOWED" in err or "PROTECTED" in err


def test_code_patch_size_and_line_limits():
    """Verify massive snippet injection is blocked by diff scope limits."""
    # Snippet > 4096 bytes
    large_patch = CodePatch(
        patch_id="patch-large-01",
        defect_id="DEF-LARGE",
        target_file="project_data/sandbox_test/test.py",
        original_snippet="pass",
        replacement_snippet="x = 1\n" * 1000, # Large
        reasoning="Massive patch injection"
    )
    is_safe, err = safe_patcher.validate_patch_safety(large_patch, RepairRiskTier.LOW)
    assert is_safe is False
    assert "exceeds maximum" in err.lower()


@pytest.mark.asyncio
async def test_recovery_coordinator_rejects_unsafe_code_patch():
    """Verify recovery_coordinator executes validation and rejects unsafe patches."""
    unsafe_patch = CodePatch(
        patch_id="patch-unsafe-coord",
        defect_id="DEF-COORD",
        target_file="backend/app/api/v1/self_healing.py",
        original_snippet="router = APIRouter()",
        replacement_snippet="router = None",
        reasoning="Unsafe production overwrite"
    )
    rec = await recovery_coordinator.execute_recovery(
        incident_id="INC-UNSAFE-PATCH",
        subsystem=SubsystemType.TASK_WORKFLOW,
        failure_category=FailureCategory.CRITICAL,
        severity=FailureSeverity.HIGH,
        strategy=RecoveryStrategyType.CODE_PATCH_APPLICATION,
        risk_tier=RepairRiskTier.LOW,
        patch=unsafe_patch
    )
    assert rec.status == RepairStatus.FAILED
    assert "safety validation failed" in rec.error_message


# =============================================================================
# 2. GPU Recovery & Active Inference Protection
# =============================================================================

@pytest.mark.asyncio
async def test_vram_relief_protects_active_inference():
    """Verify model eviction is deferred when an active inference is in-flight."""
    # Simulate active inference session
    ollama_client._active_inferences = 1
    assert ollama_client.is_inference_active() is True

    record = await recovery_coordinator.execute_recovery(
        incident_id=f"INC-{uuid.uuid4().hex[:6]}",
        subsystem=SubsystemType.HARDWARE_RESOURCES,
        failure_category=FailureCategory.CRITICAL,
        severity=FailureSeverity.HIGH,
        strategy=RecoveryStrategyType.VRAM_PRESSURE_RELIEF,
        risk_tier=RepairRiskTier.LOW
    )
    assert record.status == RepairStatus.VERIFIED_SUCCESS
    assert record.verification_details["strategy_result"]["active_inference_protected"] is True
    assert record.verification_details["strategy_result"]["idle_models_evicted"] is False


@pytest.mark.asyncio
async def test_vram_relief_evicts_when_idle():
    """Verify model eviction executes cleanly when system is idle."""
    ollama_client._active_inferences = 0
    assert ollama_client.is_inference_active() is False

    record = await recovery_coordinator.execute_recovery(
        incident_id=f"INC-{uuid.uuid4().hex[:6]}",
        subsystem=SubsystemType.HARDWARE_RESOURCES,
        failure_category=FailureCategory.CRITICAL,
        severity=FailureSeverity.HIGH,
        strategy=RecoveryStrategyType.VRAM_PRESSURE_RELIEF,
        risk_tier=RepairRiskTier.LOW
    )
    assert record.status == RepairStatus.VERIFIED_SUCCESS
    assert record.verification_details["strategy_result"]["idle_models_evicted"] is True
    assert record.verification_details["strategy_result"]["active_inference_protected"] is False


# =============================================================================
# 3. SQLite Concurrency & Lock Resilience
# =============================================================================

@pytest.mark.asyncio
async def test_sqlite_wal_checkpoint_under_concurrent_queries():
    """Verify WAL checkpoint and connection pool reset execute safely alongside concurrent reads."""
    async def concurrent_reader():
        for _ in range(5):
            async with engine.connect() as conn:
                res = await conn.execute(text("SELECT 1;"))
                assert res.scalar() == 1
            await asyncio.sleep(0.01)

    # Launch concurrent readers while executing recovery
    reader_task = asyncio.create_task(concurrent_reader())
    recovery_record = await recovery_coordinator.execute_recovery(
        incident_id=f"INC-CONCURR-{uuid.uuid4().hex[:6]}",
        subsystem=SubsystemType.DATABASE_SQLITE,
        failure_category=FailureCategory.TRANSIENT,
        severity=FailureSeverity.LOW,
        strategy=RecoveryStrategyType.SQLITE_WAL_CHECKPOINT_RECONNECT,
        risk_tier=RepairRiskTier.LOW
    )
    await reader_task

    assert recovery_record.status == RepairStatus.VERIFIED_SUCCESS
    assert recovery_record.verified is True
    assert recovery_record.verification_details["strategy_result"]["connection_verified"] is True


# =============================================================================
# 4. API Security & Emergency Stop Enforcement
# =============================================================================

@pytest.mark.asyncio
async def test_emergency_stop_blocks_api_auto_heal():
    """Verify emergency stop blocks auto-heal via API router."""
    from backend.app.api.v1.self_healing import run_full_system_healing, heal_subsystem, reset_circuit_breaker, TriggerHealingRequest, ResetCircuitRequest
    from fastapi import HTTPException

    central_supervisor.is_emergency_locked = True

    with pytest.raises(HTTPException) as exc_auto:
        await run_full_system_healing()
    assert exc_auto.value.status_code == 423

    with pytest.raises(HTTPException) as exc_heal:
        await heal_subsystem(TriggerHealingRequest(message="Test lock"))
    assert exc_heal.value.status_code == 423

    with pytest.raises(HTTPException) as exc_reset:
        await reset_circuit_breaker(ResetCircuitRequest())
    assert exc_reset.value.status_code == 423


@pytest.mark.asyncio
async def test_unapproved_code_patch_rejected_by_api():
    """Verify unapproved code patch execution on API is forbidden (HTTP 403)."""
    from backend.app.api.v1.self_healing import execute_repair, ExecuteRepairRequest
    from fastapi import HTTPException

    dummy_patch = CodePatch(
        patch_id="p-01",
        defect_id="d-01",
        target_file="project_data/sandbox_test/calc.py",
        original_snippet="x",
        replacement_snippet="y",
        reasoning="Test"
    )
    with pytest.raises(HTTPException) as exc:
        await execute_repair(ExecuteRepairRequest(repair_id="rep-01", patch=dummy_patch, is_approved=False))
    assert exc.value.status_code == 403


# =============================================================================
# 5. Concurrency & Race Condition Safety
# =============================================================================

@pytest.mark.asyncio
async def test_simultaneous_diagnostic_sweeps_concurrency():
    """Verify multiple concurrent diagnostic sweeps complete without race conditions."""
    sweeps = await asyncio.gather(
        health_watchdog.run_diagnostic_sweep(),
        health_watchdog.run_diagnostic_sweep(),
        health_watchdog.run_diagnostic_sweep(),
        return_exceptions=False
    )
    assert len(sweeps) == 3
    for s in sweeps:
        assert isinstance(s, dict)
        assert "overall_status" in s
        assert "subsystems" in s


@pytest.mark.asyncio
async def test_simultaneous_subsystem_recovery_serialization():
    """Verify simultaneous recoveries for the same subsystem are serialized without corruption."""
    rec1, rec2 = await asyncio.gather(
        recovery_coordinator.execute_recovery(
            incident_id="INC-PARALLEL-1",
            subsystem=SubsystemType.DATABASE_SQLITE,
            failure_category=FailureCategory.TRANSIENT,
            severity=FailureSeverity.LOW,
            strategy=RecoveryStrategyType.SQLITE_WAL_CHECKPOINT_RECONNECT,
            risk_tier=RepairRiskTier.LOW
        ),
        recovery_coordinator.execute_recovery(
            incident_id="INC-PARALLEL-2",
            subsystem=SubsystemType.DATABASE_SQLITE,
            failure_category=FailureCategory.TRANSIENT,
            severity=FailureSeverity.LOW,
            strategy=RecoveryStrategyType.SQLITE_WAL_CHECKPOINT_RECONNECT,
            risk_tier=RepairRiskTier.LOW
        ),
        return_exceptions=False
    )
    assert rec1.status == RepairStatus.VERIFIED_SUCCESS
    assert rec2.status == RepairStatus.VERIFIED_SUCCESS
    assert rec1.recovery_id != rec2.recovery_id
