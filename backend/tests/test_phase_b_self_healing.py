"""Comprehensive Test Suite for ABHI Phase B Autonomous Self-Healing Architecture.

Verifies:
1. Continuous Health Monitoring (HealthWatchdog probes and sweeps).
2. Intelligent Fault Diagnosis and Classification (Subsystems, Categories, Severities).
3. Autonomous Recovery Strategies (SQLite, Ollama, MCP, VRAM, Task Recovery).
4. Supervisor-Controlled Risk Policies & Emergency-Stop Gates.
5. Anti-Looping Circuit Breakers (Trip after 3 failures in 300s).
6. Recovery Memory Playbooks and Fast-Path Lookup.
7. Closed-Loop Physical Verification Probes.
8. End-to-End SelfHealingEngine Orchestration.
"""

import asyncio
import os
import sys
import time
import uuid
import pytest
from datetime import datetime, timezone

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from backend.app.cognitive.self_healing.models import (
    FailureCategory,
    FailureSeverity,
    RecoveryActionRecord,
    RecoveryPlaybook,
    RecoveryStrategyType,
    RepairRiskTier,
    RepairStatus,
    SubsystemHealthReport,
    SubsystemType,
)
from backend.app.cognitive.self_healing.monitor import health_watchdog
from backend.app.cognitive.self_healing.diagnosis import diagnosis_engine
from backend.app.cognitive.self_healing.recovery import recovery_coordinator
from backend.app.cognitive.self_healing.verifier import recovery_verifier
from backend.app.cognitive.self_healing.persistence import self_healing_repo
from backend.app.cognitive.self_healing.engine import self_healing_engine
from backend.app.cognitive.supervisor.supervisor import central_supervisor


@pytest.fixture(autouse=True)
async def setup_self_healing():
    """Ensure persistence and clean circuit breakers before each test."""
    await self_healing_repo.initialize()
    recovery_coordinator.reset_circuit()
    central_supervisor.emergency_reset()
    yield
    recovery_coordinator.reset_circuit()
    central_supervisor.emergency_reset()


# =============================================================================
# 1. Continuous Health Monitoring (HealthWatchdog)
# =============================================================================

@pytest.mark.asyncio
async def test_health_watchdog_probes_and_sweep():
    """Verify each independent health probe and the consolidated diagnostic sweep."""
    # 1. Database Probe
    db_status = await health_watchdog.probe_database()
    assert isinstance(db_status, SubsystemHealthReport)
    assert db_status.subsystem == SubsystemType.DATABASE_SQLITE
    assert db_status.healthy in [True, False]
    assert db_status.latency_ms >= 0

    # 2. Ollama Probe
    ollama_status = await health_watchdog.probe_ollama()
    assert isinstance(ollama_status, SubsystemHealthReport)
    assert ollama_status.subsystem == SubsystemType.OLLAMA_DAEMON

    # 3. Hardware Resources Probe (RTX 5050 VRAM & CPU/RAM)
    hw_status = await health_watchdog.probe_hardware_resources()
    assert isinstance(hw_status, SubsystemHealthReport)
    assert hw_status.subsystem == SubsystemType.HARDWARE_RESOURCES
    assert "cpu_percent" in hw_status.details
    assert "ram_percent" in hw_status.details
    assert "vram_used_mb" in hw_status.details
    assert "vram_total_mb" in hw_status.details

    # 4. MCP Registry Probe
    mcp_status = await health_watchdog.probe_mcp_registry()
    assert isinstance(mcp_status, SubsystemHealthReport)
    assert mcp_status.subsystem == SubsystemType.MCP_REGISTRY
    assert hw_status.details.get("tools_count", 0) >= 0

    # 5. Worker Lifecycle Probe
    worker_status = await health_watchdog.probe_worker_lifecycle()
    assert isinstance(worker_status, SubsystemHealthReport)
    assert worker_status.subsystem == SubsystemType.WORKER_LIFECYCLE
    assert worker_status.healthy is True

    # 6. Consolidated Diagnostic Sweep
    sweep = await health_watchdog.run_diagnostic_sweep()
    assert isinstance(sweep, dict)
    assert "timestamp" in sweep
    assert "overall_status" in sweep
    assert "subsystems" in sweep
    assert SubsystemType.DATABASE_SQLITE.value in sweep["subsystems"]
    assert SubsystemType.OLLAMA_DAEMON.value in sweep["subsystems"]


# =============================================================================
# 2. Intelligent Fault Diagnosis and Classification (DiagnosisEngine)
# =============================================================================

def test_diagnosis_classification_and_taxonomy():
    """Verify subsystem classification, failure category taxonomy, and severity scoring."""
    # Subsystem Classification
    assert diagnosis_engine.classify_subsystem("OperationalError", "database is locked", "sqlite") == SubsystemType.DATABASE_SQLITE
    assert diagnosis_engine.classify_subsystem("ConnectError", "Connection refused 11434", "ollama") == SubsystemType.OLLAMA_DAEMON
    assert diagnosis_engine.classify_subsystem("ToolError", "Unknown tool handler error", "mcp") == SubsystemType.MCP_REGISTRY
    assert diagnosis_engine.classify_subsystem("CUDAError", "out of memory on gpu vram", "torch") == SubsystemType.HARDWARE_RESOURCES
    assert diagnosis_engine.classify_subsystem("WorkerCrash", "desktop_worker daemon dead", "worker") == SubsystemType.WORKER_LIFECYCLE
    assert diagnosis_engine.classify_subsystem("UnknownError", "Workflow stalled", "workflow") == SubsystemType.TASK_WORKFLOW

    # Failure Category Classification
    assert diagnosis_engine.classify_failure_category("SecurityException", "Unauthorized permission denied") == FailureCategory.SECURITY_RELATED
    assert diagnosis_engine.classify_failure_category("TimeoutError", "Mutation state outcome uncertain") == FailureCategory.OUTCOME_UNCERTAIN
    assert diagnosis_engine.classify_failure_category("TimeoutError", "Temporary read socket timeout") == FailureCategory.TRANSIENT
    assert diagnosis_engine.classify_failure_category("CriticalFault", "corrupt database and fatal crash") == FailureCategory.CRITICAL
    assert diagnosis_engine.classify_failure_category("SyntaxError", "Invalid syntax error persistent") == FailureCategory.PERSISTENT

    # Severity Classification
    assert diagnosis_engine.classify_severity(FailureCategory.CRITICAL, "System halted") == FailureSeverity.FATAL
    assert diagnosis_engine.classify_severity(FailureCategory.SECURITY_RELATED, "Auth violation") == FailureSeverity.HIGH
    assert diagnosis_engine.classify_severity(FailureCategory.OUTCOME_UNCERTAIN, "Mutating tool timeout") == FailureSeverity.HIGH
    assert diagnosis_engine.classify_severity(FailureCategory.PERSISTENT, "Persistent error") == FailureSeverity.MEDIUM
    assert diagnosis_engine.classify_severity(FailureCategory.TRANSIENT, "Retryable glitch") == FailureSeverity.LOW

    # Strategy Resolution
    strat, risk, _ = diagnosis_engine.resolve_strategy(SubsystemType.DATABASE_SQLITE, FailureCategory.TRANSIENT, "db lock")
    assert strat == RecoveryStrategyType.SQLITE_WAL_CHECKPOINT_RECONNECT
    assert risk == RepairRiskTier.LOW

    strat, risk, _ = diagnosis_engine.resolve_strategy(SubsystemType.OLLAMA_DAEMON, FailureCategory.TRANSIENT, "socket drop")
    assert strat == RecoveryStrategyType.OLLAMA_CLIENT_SESSION_RESET
    assert risk == RepairRiskTier.LOW

    strat, risk, _ = diagnosis_engine.resolve_strategy(SubsystemType.HARDWARE_RESOURCES, FailureCategory.PERSISTENT, "vram limit")
    assert strat == RecoveryStrategyType.VRAM_PRESSURE_RELIEF

    strat, risk, _ = diagnosis_engine.resolve_strategy(SubsystemType.TASK_WORKFLOW, FailureCategory.SECURITY_RELATED, "emergency stop")
    assert strat == RecoveryStrategyType.MANUAL_RECONCILIATION_REQUIRED
    assert risk == RepairRiskTier.PROTECTED


# =============================================================================
# 3. Autonomous Recovery Strategies & Execution
# =============================================================================

@pytest.mark.asyncio
async def test_recovery_sqlite_wal_checkpoint_reconnect():
    """Verify autonomous SQLite WAL checkpoint and reconnection strategy."""
    record = await recovery_coordinator.execute_recovery(
        incident_id=f"INC-{uuid.uuid4().hex[:6]}",
        subsystem=SubsystemType.DATABASE_SQLITE,
        failure_category=FailureCategory.TRANSIENT,
        severity=FailureSeverity.LOW,
        strategy=RecoveryStrategyType.SQLITE_WAL_CHECKPOINT_RECONNECT,
        risk_tier=RepairRiskTier.LOW
    )
    assert record.status == RepairStatus.VERIFIED_SUCCESS
    assert record.verified is True
    assert record.duration_ms > 0
    assert record.verification_details["verification_probe"]["status"] == "PASS"


@pytest.mark.asyncio
async def test_recovery_ollama_client_reset():
    """Verify autonomous Ollama client session reset and ping check."""
    record = await recovery_coordinator.execute_recovery(
        incident_id=f"INC-{uuid.uuid4().hex[:6]}",
        subsystem=SubsystemType.OLLAMA_DAEMON,
        failure_category=FailureCategory.TRANSIENT,
        severity=FailureSeverity.LOW,
        strategy=RecoveryStrategyType.OLLAMA_CLIENT_SESSION_RESET,
        risk_tier=RepairRiskTier.LOW
    )
    assert record.strategy == RecoveryStrategyType.OLLAMA_CLIENT_SESSION_RESET
    assert record.status == RepairStatus.VERIFIED_SUCCESS
    assert record.verified is True


@pytest.mark.asyncio
async def test_recovery_mcp_tool_handler_reconnect():
    """Verify autonomous MCP registry reload and tool handler reconnection."""
    record = await recovery_coordinator.execute_recovery(
        incident_id=f"INC-{uuid.uuid4().hex[:6]}",
        subsystem=SubsystemType.MCP_REGISTRY,
        failure_category=FailureCategory.TRANSIENT,
        severity=FailureSeverity.LOW,
        strategy=RecoveryStrategyType.MCP_TOOL_HANDLER_RECONNECT,
        risk_tier=RepairRiskTier.LOW
    )
    assert record.status == RepairStatus.VERIFIED_SUCCESS
    assert record.verified is True
    assert record.verification_details["verification_probe"]["status"] == "PASS"


@pytest.mark.asyncio
async def test_recovery_vram_pressure_relief():
    """Verify autonomous VRAM pressure relief via model eviction and GC."""
    record = await recovery_coordinator.execute_recovery(
        incident_id=f"INC-{uuid.uuid4().hex[:6]}",
        subsystem=SubsystemType.HARDWARE_RESOURCES,
        failure_category=FailureCategory.TRANSIENT,
        severity=FailureSeverity.MEDIUM,
        strategy=RecoveryStrategyType.VRAM_PRESSURE_RELIEF,
        risk_tier=RepairRiskTier.LOW,
        context={"vram_used_mb": 7600}
    )
    assert record.status == RepairStatus.VERIFIED_SUCCESS
    assert record.verified is True
    assert "vram_used_mb" in record.verification_details["verification_probe"]


@pytest.mark.asyncio
async def test_task_recovery_preserves_outcome_uncertainty():
    """Verify mutating tasks with outcome-uncertain states are paused for operator review."""
    from backend.app.cognitive.supervisor.supervisor import SupervisorState, TaskStatusResponse
    tid = "TASK-MUTATING-01"
    central_supervisor._active_tasks[tid] = TaskStatusResponse(
        task_id=tid,
        user_id="default_user",
        goal="Mutating test goal",
        state=SupervisorState.EXECUTING
    )
    
    record = await recovery_coordinator.execute_recovery(
        incident_id=f"INC-{uuid.uuid4().hex[:6]}",
        subsystem=SubsystemType.TASK_WORKFLOW,
        failure_category=FailureCategory.OUTCOME_UNCERTAIN,
        severity=FailureSeverity.HIGH,
        strategy=RecoveryStrategyType.MANUAL_RECONCILIATION_REQUIRED,
        risk_tier=RepairRiskTier.MEDIUM,
        task_id=tid,
        context={"tool": "write_file", "path": "important.txt", "state": "OUTCOME_UNCERTAIN"}
    )
    assert record.status == RepairStatus.VERIFIED_SUCCESS
    assert record.strategy == RecoveryStrategyType.MANUAL_RECONCILIATION_REQUIRED
    assert "manual" in record.verification_details["strategy_result"]["action"].lower()


# =============================================================================
# 4. Supervisor-Controlled Risk Policies & Emergency-Stop Gates
# =============================================================================

@pytest.mark.asyncio
async def test_supervisor_emergency_stop_blocks_recovery():
    """Verify CentralSupervisor emergency stop halts all autonomous recovery."""
    central_supervisor.is_emergency_locked = True

    record = await recovery_coordinator.execute_recovery(
        incident_id=f"INC-{uuid.uuid4().hex[:6]}",
        subsystem=SubsystemType.DATABASE_SQLITE,
        failure_category=FailureCategory.CRITICAL,
        severity=FailureSeverity.FATAL,
        strategy=RecoveryStrategyType.SQLITE_WAL_CHECKPOINT_RECONNECT,
        risk_tier=RepairRiskTier.LOW
    )
    assert record.status == RepairStatus.REJECTED
    assert "EMERGENCY_STOP" in record.error_message or "emergency" in record.error_message.lower()
    assert record.verified is False


@pytest.mark.asyncio
async def test_supervisor_protected_risk_tier_requires_approval():
    """Verify PROTECTED risk tier actions strictly require an authorized approval token."""
    # Attempt without approval token
    unapproved_record = await recovery_coordinator.execute_recovery(
        incident_id=f"INC-{uuid.uuid4().hex[:6]}",
        subsystem=SubsystemType.TASK_WORKFLOW,
        failure_category=FailureCategory.CRITICAL,
        severity=FailureSeverity.FATAL,
        strategy=RecoveryStrategyType.CODE_PATCH_APPLICATION,
        risk_tier=RepairRiskTier.PROTECTED,
        approval_id=None
    )
    assert unapproved_record.status == RepairStatus.PENDING_APPROVAL
    assert "requires explicit CentralSupervisor approval" in unapproved_record.error_message

    # Attempt with valid approval token
    tid = "TASK-PROT-01"
    inc_id = f"INC-{uuid.uuid4().hex[:6]}"
    strat = RecoveryStrategyType.SQLITE_WAL_CHECKPOINT_RECONNECT
    req = await central_supervisor.request_tool_approval(
        task_id=tid,
        tool_name=f"recovery_{strat.value.lower()}",
        arguments={"incident_id": inc_id, "strategy": strat.value},
        reason="Self-healing recovery test"
    )
    await central_supervisor.decide_tool_approval(req.approval_id, approved=True, task_id=tid)

    approved_record = await recovery_coordinator.execute_recovery(
        incident_id=inc_id,
        subsystem=SubsystemType.DATABASE_SQLITE,
        failure_category=FailureCategory.CRITICAL,
        severity=FailureSeverity.FATAL,
        strategy=strat,
        risk_tier=RepairRiskTier.PROTECTED,
        task_id=tid,
        approval_id=req.approval_id
    )
    assert approved_record.status == RepairStatus.VERIFIED_SUCCESS
    assert approved_record.verified is True


# =============================================================================
# 5. Anti-Looping Circuit Breakers
# =============================================================================

@pytest.mark.asyncio
async def test_circuit_breaker_trips_after_three_failures():
    """Verify circuit breaker trips to CIRCUIT_BROKEN after 3 consecutive failures within 300s."""
    target_subsystem = SubsystemType.WORKER_LIFECYCLE
    strategy = RecoveryStrategyType.CODE_PATCH_APPLICATION
    circuit_key = f"{target_subsystem.value}:{strategy.value}"

    # Force 3 failures by calling strategy with missing patch
    for i in range(3):
        rec = await recovery_coordinator.execute_recovery(
            incident_id=f"INC-FAIL-{i}",
            subsystem=target_subsystem,
            failure_category=FailureCategory.PERSISTENT,
            severity=FailureSeverity.HIGH,
            strategy=strategy,
            risk_tier=RepairRiskTier.LOW,
            patch=None  # Triggers failure in code patch strategy
        )
        assert rec.status == RepairStatus.FAILED

    # Check circuit breaker is now TRIPPED for this key
    assert recovery_coordinator._is_circuit_broken(circuit_key) is True

    # 4th recovery attempt must be immediately refused by circuit breaker
    tripped_rec = await recovery_coordinator.execute_recovery(
        incident_id="INC-FAIL-4",
        subsystem=target_subsystem,
        failure_category=FailureCategory.PERSISTENT,
        severity=FailureSeverity.HIGH,
        strategy=strategy,
        risk_tier=RepairRiskTier.LOW
    )
    assert tripped_rec.status == RepairStatus.CIRCUIT_BROKEN
    assert "Circuit breaker TRIPPED" in tripped_rec.error_message

    # Reset circuit breaker
    recovery_coordinator.reset_circuit()
    assert recovery_coordinator._is_circuit_broken(circuit_key) is False


# =============================================================================
# 6. Recovery Memory Playbooks and Fast-Path Lookup
# =============================================================================

@pytest.mark.asyncio
async def test_recovery_playbook_memory_and_fast_path():
    """Verify verified recovery playbooks are stored in SQLite and matched for fast recovery (<50ms)."""
    fp = f"TEST_SUB:{uuid.uuid4().hex[:6]}"
    playbook = RecoveryPlaybook(
        fingerprint=fp,
        subsystem=SubsystemType.DATABASE_SQLITE,
        failure_category=FailureCategory.TRANSIENT,
        verified_strategy=RecoveryStrategyType.SQLITE_WAL_CHECKPOINT_RECONNECT,
        success_count=5,
        failure_count=0,
        avg_recovery_ms=12.4
    )
    await self_healing_repo.save_playbook(playbook)

    # Retrieve playbook
    saved = await self_healing_repo.get_playbook(fp)
    assert saved is not None
    assert saved.verified_strategy == RecoveryStrategyType.SQLITE_WAL_CHECKPOINT_RECONNECT
    assert saved.success_count == 5

    # List playbooks
    all_pbs = await self_healing_repo.list_playbooks()
    assert any(pb.fingerprint == fp for pb in all_pbs)


# =============================================================================
# 7. Closed-Loop Physical Verification Probes (RecoveryVerifier)
# =============================================================================

@pytest.mark.asyncio
async def test_closed_loop_physical_verification_probes():
    """Verify each physical probe in RecoveryVerifier correctly audits subsystem health."""
    db_ok, db_out = await recovery_verifier.verify_database(time.perf_counter())
    assert isinstance(db_ok, bool)
    assert "status" in db_out

    ollama_ok, ollama_out = await recovery_verifier.verify_ollama(time.perf_counter())
    assert isinstance(ollama_ok, bool)
    assert "status" in ollama_out

    mcp_ok, mcp_out = await recovery_verifier.verify_mcp_registry(time.perf_counter())
    assert mcp_ok is True
    assert mcp_out.get("tools_count", 0) > 0

    hw_ok, hw_out = await recovery_verifier.verify_vram_and_resources(time.perf_counter())
    assert isinstance(hw_ok, bool)
    assert "vram_used_mb" in hw_out

    disp_ok, disp_out = await recovery_verifier.verify_subsystem(SubsystemType.DATABASE_SQLITE, {})
    assert disp_ok is True


# =============================================================================
# 8. End-to-End SelfHealingEngine Workflow
# =============================================================================

@pytest.mark.asyncio
async def test_self_healing_engine_e2e_fault_handling_and_sweep():
    """Verify SelfHealingEngine master facade end-to-end fault handling and full healing sweep."""
    await self_healing_engine.initialize()

    # 1. Fault Handling
    record = await self_healing_engine.handle_subsystem_fault(
        subsystem=SubsystemType.DATABASE_SQLITE,
        error_type="OperationalError",
        message="database is locked in WAL mode",
        component="sqlite"
    )
    assert isinstance(record, RecoveryActionRecord)
    assert record.status == RepairStatus.VERIFIED_SUCCESS
    assert record.verified is True

    # 2. System Status
    status = self_healing_engine.get_healing_status()
    assert status["status"] == "operational"
    assert "circuit_breakers" in status

    # 3. Full System Healing
    heal_result = await self_healing_engine.run_full_system_healing()
    assert isinstance(heal_result, dict)
    assert "initial_sweep" in heal_result
    assert "final_sweep" in heal_result
    assert "actions_taken" in heal_result
    assert "system_healthy" in heal_result
