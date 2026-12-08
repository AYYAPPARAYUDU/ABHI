"""Fault Diagnostician & Failure Classifier (Phase B).

Diagnoses root causes, checks recovery memory playbooks, and classifies failures into taxonomy.
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from backend.app.cognitive.self_healing.models import (
    DefectReport,
    DiagnosisHypothesis,
    FailureCategory,
    FailureSeverity,
    RecoveryStrategyType,
    RepairRiskTier,
    SubsystemType,
)
from backend.app.cognitive.self_healing.persistence import self_healing_repo
from backend.app.cognitive.self_healing.sanitizer import sanitizer
from backend.app.core.logging import logger
from backend.app.services.llm.ollama_client import ollama_client


class DiagnosisEngine:
    """Diagnoses root causes from runtime evidence and recommends verified recovery strategies."""

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = (project_root or Path(__file__).resolve().parent.parent.parent.parent.parent).resolve()

    def classify_subsystem(self, error_type: str, message: str, component: str) -> SubsystemType:
        """Infer target subsystem from error characteristics."""
        combined = f"{error_type} {message} {component}".lower()
        if any(k in combined for k in ["sqlite", "database", "sqlalchemy", "db", "wal", "locked", "operationalerror"]):
            return SubsystemType.DATABASE_SQLITE
        if any(k in combined for k in ["ollama", "11434", "connection refused", "httpx", "llm", "client_session"]):
            return SubsystemType.OLLAMA_DAEMON
        if any(k in combined for k in ["mcp", "tool", "handler", "unknown_tool", "argument"]):
            return SubsystemType.MCP_REGISTRY
        if any(k in combined for k in ["vram", "cuda", "gpu", "out of memory", "oom", "memory_pressure", "ram_pressure"]):
            return SubsystemType.HARDWARE_RESOURCES
        if any(k in combined for k in ["worker", "daemon", "playwright", "desktop_worker"]):
            return SubsystemType.WORKER_LIFECYCLE
        return SubsystemType.TASK_WORKFLOW

    def classify_failure_category(self, error_type: str, message: str) -> FailureCategory:
        """Categorize failure into Phase B taxonomy."""
        combined = f"{error_type} {message}".lower()
        if any(k in combined for k in ["emergency_stop", "unauthorized", "consent", "permission", "security"]):
            return FailureCategory.SECURITY_RELATED
        if any(k in combined for k in ["outcome uncertain", "outcome_uncertain", "timed out", "non-idempotent"]):
            return FailureCategory.OUTCOME_UNCERTAIN
        if any(k in combined for k in ["oom", "cuda out of memory", "corrupt", "disk full", "fatal"]):
            return FailureCategory.CRITICAL
        if any(k in combined for k in ["filenotfound", "importerror", "syntaxerror", "attributeerror", "keyerror", "persistent"]):
            return FailureCategory.PERSISTENT
        # Default transient for socket blips, momentary locks, timeouts
        return FailureCategory.TRANSIENT

    def classify_severity(self, category: FailureCategory, error_type: str) -> FailureSeverity:
        """Determine severity level based on category and threat to system operation."""
        if category == FailureCategory.CRITICAL:
            return FailureSeverity.FATAL
        if category in [FailureCategory.SECURITY_RELATED, FailureCategory.OUTCOME_UNCERTAIN]:
            return FailureSeverity.HIGH
        if category == FailureCategory.PERSISTENT:
            return FailureSeverity.MEDIUM
        return FailureSeverity.LOW

    def resolve_strategy(
        self,
        subsystem: SubsystemType,
        category: FailureCategory,
        message: str
    ) -> Tuple[RecoveryStrategyType, RepairRiskTier, bool]:
        """Resolve optimal recovery strategy and risk tier."""
        # 1. Security / Outcome Uncertain -> Manual Reconciliation or no-op
        if category == FailureCategory.SECURITY_RELATED:
            return RecoveryStrategyType.MANUAL_RECONCILIATION_REQUIRED, RepairRiskTier.PROTECTED, True

        if category == FailureCategory.OUTCOME_UNCERTAIN:
            return RecoveryStrategyType.MANUAL_RECONCILIATION_REQUIRED, RepairRiskTier.MEDIUM, False

        # 2. Subsystem specific strategies
        if subsystem == SubsystemType.DATABASE_SQLITE:
            return RecoveryStrategyType.SQLITE_WAL_CHECKPOINT_RECONNECT, RepairRiskTier.LOW, False

        if subsystem == SubsystemType.OLLAMA_DAEMON:
            return RecoveryStrategyType.OLLAMA_CLIENT_SESSION_RESET, RepairRiskTier.LOW, False

        if subsystem == SubsystemType.MCP_REGISTRY:
            return RecoveryStrategyType.MCP_TOOL_HANDLER_RECONNECT, RepairRiskTier.LOW, False

        if subsystem == SubsystemType.HARDWARE_RESOURCES:
            return RecoveryStrategyType.VRAM_PRESSURE_RELIEF, RepairRiskTier.LOW, False

        if subsystem == SubsystemType.WORKER_LIFECYCLE:
            return RecoveryStrategyType.WORKER_DAEMON_RESTART, RepairRiskTier.LOW, False

        if subsystem == SubsystemType.TASK_WORKFLOW:
            return RecoveryStrategyType.INTERRUPTED_TASK_RECOVERY, RepairRiskTier.LOW, False

        return RecoveryStrategyType.CODE_PATCH_APPLICATION, RepairRiskTier.MEDIUM, True

    async def diagnose(
        self,
        defect: DefectReport,
        candidate_files: Optional[List[str]] = None
    ) -> DiagnosisHypothesis:
        """Diagnose root cause and recommend recovery strategy using memory playbooks or heuristic/LLM deduction."""
        subsystem = defect.subsystem if defect.subsystem != SubsystemType.TASK_WORKFLOW else self.classify_subsystem(defect.error_type, defect.message, defect.component)
        category = defect.failure_category if defect.failure_category != FailureCategory.TRANSIENT else self.classify_failure_category(defect.error_type, defect.message)
        severity = self.classify_severity(category, defect.error_type)

        fingerprint = f"{subsystem.value}:{category.value}"

        # 1. Check Recovery Memory Playbooks (Fast-path memory match)
        playbook = await self_healing_repo.get_playbook(fingerprint)
        if playbook and playbook.success_count >= 1:
            logger.info(f"Diagnosis matched verified recovery playbook [{fingerprint}] with {playbook.success_count} previous successes.")
            return DiagnosisHypothesis(
                defect_id=defect.defect_id,
                subsystem=subsystem,
                failure_category=category,
                severity=severity,
                root_cause_hypothesis=f"Recurring {category.value} failure in {subsystem.value} matching verified recovery playbook.",
                recommended_strategy=playbook.verified_strategy,
                affected_files=candidate_files or [],
                confidence_score=0.98,
                suggested_fix_summary=f"Execute verified playbook strategy: {playbook.verified_strategy.value}",
                reproduction_strategy="Verify subsystem probe post-execution.",
                risk_tier=RepairRiskTier.LOW,
                requires_approval=False,
                playbook_matched=True
            )

        # 2. Strategy Resolution
        strategy, risk_tier, requires_approval = self.resolve_strategy(subsystem, category, defect.message)

        root_cause = f"{category.value} fault in {subsystem.value}: {defect.message}"
        fix_summary = f"Execute autonomous recovery procedure: {strategy.value}"

        return DiagnosisHypothesis(
            defect_id=defect.defect_id,
            subsystem=subsystem,
            failure_category=category,
            severity=severity,
            root_cause_hypothesis=root_cause,
            recommended_strategy=strategy,
            affected_files=candidate_files or [],
            confidence_score=0.90,
            suggested_fix_summary=fix_summary,
            reproduction_strategy="Execute physical verification probe on subsystem.",
            risk_tier=risk_tier,
            requires_approval=requires_approval,
            playbook_matched=False
        )


diagnosis_engine = DiagnosisEngine()
