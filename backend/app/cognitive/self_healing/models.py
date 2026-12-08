"""Data models for Self-Healing Engineering Core (Phase B Architecture)."""

from datetime import datetime, timezone
from enum import Enum
import time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RepairRiskTier(str, Enum):
    LOW = "LOW"            # Scoped safe recovery / read-only reset -> Auto-eligible
    MEDIUM = "MEDIUM"      # Service reconnect, resource eviction -> Supervised
    PROTECTED = "PROTECTED" # Critical system modification, DB reset, process kill -> Requires CentralSupervisor approval


class RepairStatus(str, Enum):
    DETECTED = "DETECTED"
    DIAGNOSING = "DIAGNOSING"
    DIAGNOSED = "DIAGNOSED"
    VALIDATING = "VALIDATING"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPLYING = "APPLYING"
    APPLIED = "APPLIED"
    VERIFYING = "VERIFYING"
    VERIFIED_SUCCESS = "VERIFIED_SUCCESS"
    ROLLED_BACK = "ROLLED_BACK"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    CIRCUIT_BROKEN = "CIRCUIT_BROKEN"


class FailureCategory(str, Enum):
    """Failure classification taxonomy for Phase B."""
    TRANSIENT = "TRANSIENT"                  # Network blip, momentary lock, temporary socket disconnect
    PERSISTENT = "PERSISTENT"                # Missing file, malformed config, repeating crash
    CRITICAL = "CRITICAL"                    # VRAM exhaustion (>7.8GB), disk full, database lock
    SECURITY_RELATED = "SECURITY_RELATED"    # Emergency stop lockout, permission violation, unapproved Tier 3 action
    OUTCOME_UNCERTAIN = "OUTCOME_UNCERTAIN"  # Mutating tool timeout, interrupted execution with unknown OS side-effect


class FailureSeverity(str, Enum):
    LOW = "LOW"         # Non-blocking, isolated to single telemetry probe
    MEDIUM = "MEDIUM"   # Feature degraded, fallback active
    HIGH = "HIGH"       # Core workflow or active task blocked
    FATAL = "FATAL"     # Whole system threatened or data loss risk


class SubsystemType(str, Enum):
    DATABASE_SQLITE = "DATABASE_SQLITE"
    OLLAMA_DAEMON = "OLLAMA_DAEMON"
    MCP_REGISTRY = "MCP_REGISTRY"
    HARDWARE_RESOURCES = "HARDWARE_RESOURCES"
    WORKER_LIFECYCLE = "WORKER_LIFECYCLE"
    TASK_WORKFLOW = "TASK_WORKFLOW"


class RecoveryStrategyType(str, Enum):
    SQLITE_WAL_CHECKPOINT_RECONNECT = "SQLITE_WAL_CHECKPOINT_RECONNECT"
    OLLAMA_CLIENT_SESSION_RESET = "OLLAMA_CLIENT_SESSION_RESET"
    MCP_TOOL_HANDLER_RECONNECT = "MCP_TOOL_HANDLER_RECONNECT"
    VRAM_PRESSURE_RELIEF = "VRAM_PRESSURE_RELIEF"
    INTERRUPTED_TASK_RECOVERY = "INTERRUPTED_TASK_RECOVERY"
    WORKER_DAEMON_RESTART = "WORKER_DAEMON_RESTART"
    CODE_PATCH_APPLICATION = "CODE_PATCH_APPLICATION"
    MANUAL_RECONCILIATION_REQUIRED = "MANUAL_RECONCILIATION_REQUIRED"


class DefectSource(str, Enum):
    BACKEND_EXCEPTION = "BACKEND_EXCEPTION"
    TEST_FAILURE = "TEST_FAILURE"
    FRONTEND_TELEMETRY = "FRONTEND_TELEMETRY"
    VERIFICATION_FAILURE = "VERIFICATION_FAILURE"
    THREEJS_RUNTIME = "THREEJS_RUNTIME"
    API_ERROR = "API_ERROR"
    HEALTH_WATCHDOG = "HEALTH_WATCHDOG"
    TOOL_TIMEOUT = "TOOL_TIMEOUT"


class DefectReport(BaseModel):
    """Captured defect report with sanitized runtime telemetry."""
    defect_id: str
    source: DefectSource
    error_type: str
    message: str
    stack_trace: Optional[str] = None
    component: str = "unknown"
    subsystem: SubsystemType = SubsystemType.TASK_WORKFLOW
    failure_category: FailureCategory = FailureCategory.TRANSIENT
    severity: FailureSeverity = FailureSeverity.MEDIUM
    reproduction_command: Optional[str] = None
    sanitized_context: Dict[str, Any] = Field(default_factory=dict)
    detected_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    occurrence_count: int = 1


class DiagnosisHypothesis(BaseModel):
    """Structured fault diagnosis output."""
    defect_id: str
    subsystem: SubsystemType
    failure_category: FailureCategory
    severity: FailureSeverity
    root_cause_hypothesis: str
    recommended_strategy: RecoveryStrategyType
    affected_files: List[str] = Field(default_factory=list)
    confidence_score: float = 0.0
    suggested_fix_summary: str
    reproduction_strategy: str
    risk_tier: RepairRiskTier = RepairRiskTier.LOW
    requires_approval: bool = False
    playbook_matched: bool = False


class CodePatch(BaseModel):
    """Specific targeted file patch for defect resolution."""
    patch_id: str
    defect_id: str
    target_file: str
    original_snippet: str
    replacement_snippet: str
    reasoning: str
    test_command: Optional[str] = None


class RepairRecord(BaseModel):
    """Persistent audit log of a self-healing defect lifecycle."""
    repair_id: str
    defect_id: str
    status: RepairStatus
    risk_tier: RepairRiskTier
    defect_summary: str
    affected_files: List[str] = Field(default_factory=list)
    patches: List[CodePatch] = Field(default_factory=list)
    test_results: Dict[str, Any] = Field(default_factory=dict)
    rollback_available: bool = True
    backup_paths: Dict[str, str] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: Optional[datetime] = None
    error_message: Optional[str] = None


class RecoveryActionRecord(BaseModel):
    """Record of an autonomous runtime recovery attempt."""
    recovery_id: str
    incident_id: str
    subsystem: SubsystemType
    failure_category: FailureCategory
    severity: FailureSeverity
    strategy: RecoveryStrategyType
    status: RepairStatus = RepairStatus.APPLYING
    risk_tier: RepairRiskTier = RepairRiskTier.LOW
    approval_id: Optional[str] = None
    task_id: Optional[str] = None
    verified: bool = False
    verification_details: Dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None
    duration_ms: float = 0.0
    timestamp: float = Field(default_factory=time.time)


class RecoveryPlaybook(BaseModel):
    """Historical verified recovery procedure for instant resolution of recurring faults."""
    fingerprint: str
    subsystem: SubsystemType
    failure_category: FailureCategory
    verified_strategy: RecoveryStrategyType
    success_count: int = 1
    failure_count: int = 0
    avg_recovery_ms: float = 0.0
    last_verified_at: float = Field(default_factory=time.time)


class SubsystemHealthReport(BaseModel):
    """Health check outcome for an individual subsystem."""
    subsystem: SubsystemType
    healthy: bool
    status_text: str
    latency_ms: float = 0.0
    details: Dict[str, Any] = Field(default_factory=dict)
    last_checked_at: float = Field(default_factory=time.time)
