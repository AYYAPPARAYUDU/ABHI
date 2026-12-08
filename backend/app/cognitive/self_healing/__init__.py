"""Self-Healing Engineering Core Package (Phase B)."""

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
from backend.app.cognitive.self_healing.patcher import safe_patcher
from backend.app.cognitive.self_healing.persistence import self_healing_repo
from backend.app.cognitive.self_healing.recovery import recovery_coordinator
from backend.app.cognitive.self_healing.verifier import recovery_verifier

__all__ = [
    # Enums and Models
    "SubsystemType",
    "FailureCategory",
    "FailureSeverity",
    "RecoveryStrategyType",
    "RecoveryActionRecord",
    "RecoveryPlaybook",
    "SubsystemHealthReport",
    "RepairRiskTier",
    "RepairStatus",
    "DefectSource",
    "DefectReport",
    "DiagnosisHypothesis",
    "CodePatch",
    "RepairRecord",
    # Singletons / Components
    "defect_detector",
    "diagnosis_engine",
    "health_watchdog",
    "recovery_coordinator",
    "recovery_verifier",
    "safe_patcher",
    "self_healing_repo",
    "self_healing_engine",
]
