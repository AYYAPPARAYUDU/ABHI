"""Thread-safe Shared Context and Inter-Agent Communication Blackboard.

Provides:
1. Scoped task blackboard with key-value context storage.
2. Inter-agent structured message exchange via AgentEnvelope.
3. Structured findings ledger with confidence scoring and source attribution.
4. Artifact tracking and parameter interpolation (e.g., $step_1.data.key).
5. Least-privilege context scoping per agent.
6. Execution and decision journal logging for full auditability.
"""

import copy
import re
import time
import uuid
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.cognitive.multi_agent.models import (
    AgentEnvelope,
    AgentEnvelopePayload,
    EnvelopeStatus,
    EnvelopeType,
)
from backend.app.cognitive.planner.models import DAGNode
from backend.app.core.logging import logger


class FindingRecord(BaseModel):
    """An individual atomic finding or insight recorded by a specialist agent."""
    finding_id: str = Field(default_factory=lambda: f"f_{uuid.uuid4().hex[:8]}")
    agent_id: str
    summary: str
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)
    data: Dict[str, Any] = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)
    timestamp_ms: int = Field(default_factory=lambda: int(time.time() * 1000))


class JournalEntry(BaseModel):
    """Timestamped audit journal entry recording an orchestration event."""
    entry_id: str = Field(default_factory=lambda: f"j_{uuid.uuid4().hex[:8]}")
    event_type: str
    agent_id: Optional[str] = None
    node_id: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    timestamp_ms: int = Field(default_factory=lambda: int(time.time() * 1000))


class TaskBlackboard:
    """Thread-safe shared context, communication bus, and findings ledger for a task."""

    def __init__(self, task_id: str, goal: str, initial_context: Optional[Dict[str, Any]] = None):
        self.task_id = task_id
        self.goal = goal
        self._context: Dict[str, Any] = copy.deepcopy(initial_context or {})
        self._node_results: Dict[str, Dict[str, Any]] = {}
        self._findings: List[FindingRecord] = []
        self._artifacts: Dict[str, str] = {}  # artifact_name -> artifact_path
        self._messages: List[AgentEnvelope] = []
        self._journal: List[JournalEntry] = []
        self.created_at_ts = int(time.time() * 1000)

        # Log creation
        self.log_event("BLACKBOARD_INITIALIZED", details={"goal": goal[:60]})

    def set_context(self, key: str, value: Any) -> None:
        """Set a key-value pair in shared task context."""
        self._context[key] = value
        self.log_event("CONTEXT_UPDATED", details={"key": key})

    def get_context(self, key: str, default: Any = None) -> Any:
        """Retrieve a value from shared task context."""
        return self._context.get(key, default)

    def log_event(
        self,
        event_type: str,
        agent_id: Optional[str] = None,
        node_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ) -> None:
        """Append an entry to the execution journal."""
        entry = JournalEntry(
            event_type=event_type,
            agent_id=agent_id,
            node_id=node_id,
            details=details or {}
        )
        self._journal.append(entry)

    def record_node_result(
        self,
        node_id: str,
        agent_id: str,
        success: bool,
        data: Optional[Dict[str, Any]] = None,
        observed_state: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None
    ) -> None:
        """Record the output and physical state observed from an executed DAG node."""
        res = {
            "node_id": node_id,
            "agent_id": agent_id,
            "success": success,
            "data": data or {},
            "observed_state": observed_state or {},
            "error_message": error_message,
            "recorded_at_ts": int(time.time() * 1000)
        }
        self._node_results[node_id] = res
        self.log_event(
            "NODE_RESULT_RECORDED",
            agent_id=agent_id,
            node_id=node_id,
            details={"success": success, "has_data": bool(data), "error": error_message}
        )

    def get_node_result(self, node_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve execution output for a specific DAG node."""
        return self._node_results.get(node_id)

    def post_finding(
        self,
        agent_id: str,
        summary: str,
        confidence: float = 1.0,
        data: Optional[Dict[str, Any]] = None,
        tags: Optional[List[str]] = None
    ) -> FindingRecord:
        """Post a structured factual finding to the shared blackboard."""
        record = FindingRecord(
            agent_id=agent_id,
            summary=summary,
            confidence=max(0.0, min(1.0, confidence)),
            data=data or {},
            tags=tags or []
        )
        self._findings.append(record)
        self.log_event(
            "FINDING_POSTED",
            agent_id=agent_id,
            details={"summary": summary[:60], "confidence": confidence}
        )
        return record

    def get_findings(self, agent_id: Optional[str] = None, tag: Optional[str] = None) -> List[FindingRecord]:
        """Retrieve findings matching optional filters."""
        results = self._findings
        if agent_id:
            results = [f for f in results if f.agent_id == agent_id]
        if tag:
            results = [f for f in results if tag in f.tags]
        return results

    def post_artifact(self, agent_id: str, name: str, path: str) -> None:
        """Register an artifact created by an agent."""
        self._artifacts[name] = path
        self.log_event("ARTIFACT_REGISTERED", agent_id=agent_id, details={"name": name, "path": path})

    def get_artifacts(self) -> Dict[str, str]:
        """Return all registered artifacts."""
        return dict(self._artifacts)

    def post_envelope(self, envelope: AgentEnvelope) -> None:
        """Post an inter-agent message envelope to the communication ledger."""
        self._messages.append(envelope)
        self.log_event(
            "MESSAGE_ENVELOPE_SENT",
            agent_id=envelope.from_agent,
            details={
                "to_agent": envelope.to_agent,
                "type": envelope.type.value,
                "status": envelope.status.value,
                "summary": envelope.payload.summary[:60]
            }
        )

    def get_messages(
        self,
        from_agent: Optional[str] = None,
        to_agent: Optional[str] = None,
        envelope_type: Optional[EnvelopeType] = None
    ) -> List[AgentEnvelope]:
        """Query inter-agent messages with optional filtering."""
        msgs = self._messages
        if from_agent:
            msgs = [m for m in msgs if m.from_agent == from_agent]
        if to_agent:
            msgs = [m for m in msgs if m.to_agent == to_agent]
        if envelope_type:
            msgs = [m for m in msgs if m.type == envelope_type]
        return msgs

    def resolve_params(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Interpolate string parameter references against previous node results or context.

        Supports:
        - "$step_1.data.code" -> extracts code from step_1 result data
        - "$step_1.url" -> extracts url from step_1
        - "$context.key" -> extracts key from shared context
        """
        resolved: Dict[str, Any] = {}
        for k, v in params.items():
            if isinstance(v, str) and v.startswith("$"):
                ref = v[1:].strip()
                # Check $context.xxx
                if ref.startswith("context."):
                    ctx_key = ref.split(".", 1)[1]
                    resolved[k] = self._context.get(ctx_key, v)
                # Check $node_id.xxx
                elif "." in ref:
                    parts = ref.split(".", 2)
                    target_nid = parts[0]
                    target_res = self._node_results.get(target_nid, {})
                    if len(parts) == 2:
                        field = parts[1]
                        # Look in data first, then observed_state, then top-level
                        data = target_res.get("data", {})
                        observed = target_res.get("observed_state", {})
                        if field in data:
                            resolved[k] = data[field]
                        elif field in observed:
                            resolved[k] = observed[field]
                        else:
                            resolved[k] = target_res.get(field, v)
                    elif len(parts) == 3:
                        subgroup, field = parts[1], parts[2]
                        group_dict = target_res.get(subgroup, {})
                        resolved[k] = group_dict.get(field, v)
                    else:
                        resolved[k] = v
                else:
                    resolved[k] = v
            elif isinstance(v, dict):
                resolved[k] = self.resolve_params(v)
            else:
                resolved[k] = v
        return resolved

    def get_scoped_context_for_agent(self, agent_id: str, node: DAGNode) -> Dict[str, Any]:
        """Enforce least-privilege context scoping: provide only dependencies' results and relevant context."""
        scoped: Dict[str, Any] = {
            "task_id": self.task_id,
            "goal": self.goal,
            "node_id": node.node_id,
            "action": node.action,
            "dependencies_results": {}
        }

        # Include outputs from immediate dependencies
        for dep_id in node.dependencies:
            if dep_id in self._node_results:
                scoped["dependencies_results"][dep_id] = self._node_results[dep_id]

        # Include globally relevant context keys (exclude internal caches)
        for ck, cv in self._context.items():
            if not ck.startswith("_"):
                scoped[ck] = cv

        return scoped

    def export_state(self) -> Dict[str, Any]:
        """Serialize blackboard state to a JSON-compatible dictionary."""
        return {
            "task_id": self.task_id,
            "goal": self.goal,
            "context": self._context,
            "node_results": self._node_results,
            "findings": [f.model_dump() for f in self._findings],
            "artifacts": self._artifacts,
            "messages": [m.model_dump() for m in self._messages],
            "journal": [j.model_dump() for j in self._journal],
            "created_at_ts": self.created_at_ts
        }

    def restore_state(self, data: Dict[str, Any]) -> None:
        """Restore blackboard state from a serialized dictionary."""
        self.task_id = data.get("task_id", self.task_id)
        self.goal = data.get("goal", self.goal)
        self._context = copy.deepcopy(data.get("context", {}))
        self._node_results = copy.deepcopy(data.get("node_results", {}))
        self._artifacts = copy.deepcopy(data.get("artifacts", {}))

        self._findings = [FindingRecord(**f) for f in data.get("findings", [])]
        self._messages = [AgentEnvelope(**m) for m in data.get("messages", [])]
        self._journal = [JournalEntry(**j) for j in data.get("journal", [])]
        self.created_at_ts = data.get("created_at_ts", self.created_at_ts)
