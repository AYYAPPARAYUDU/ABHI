"""Data Models and State Representations for the Task DAG Planner."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class NodeStatus(str, Enum):
    PENDING = "PENDING"
    WAITING_CONSENT = "WAITING_CONSENT"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class DAGNode(BaseModel):
    """An individual execution node within a Task DAG."""
    node_id: str
    title: str
    agent_id: str
    action: str
    params: Dict[str, Any] = Field(default_factory=dict)
    dependencies: List[str] = Field(default_factory=list, description="IDs of prerequisite nodes")
    status: NodeStatus = Field(default=NodeStatus.PENDING)
    risk_tier: str = Field(default="Tier 1", description="Tier 1 (Safe), Tier 2 (Cautious), Tier 3 (Critical)")
    retry_count: int = 0
    max_retries: int = 3
    result_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    execution_duration_ms: int = 0
    condition: Optional[str] = Field(default=None, description="Optional condition expression, e.g. 'upstream_success', 'has_results', or 'ctx.key == val'")
    condition_target: Optional[str] = Field(default=None, description="Target node_id or context key for condition evaluation")
    skipped_reason: Optional[str] = Field(default=None, description="Reason if node was skipped")
    assigned_model: Optional[str] = Field(default=None, description="Target model name, e.g. 'abhi:latest'")
    is_outcome_uncertain: bool = Field(default=False, description="Flag for non-idempotent mutating actions with uncertain outcome")


class TaskDAG(BaseModel):
    """Directed Acyclic Graph representing a decomposed multi-step plan."""
    dag_id: str
    task_id: str
    goal: str
    nodes: Dict[str, DAGNode] = Field(default_factory=dict)
    created_at_ts: int = 0

    @property
    def is_complete(self) -> bool:
        """Return True if all nodes are successfully completed or skipped."""
        if not self.nodes:
            return False
        return all(node.status in [NodeStatus.COMPLETED, NodeStatus.SKIPPED] for node in self.nodes.values())

    @property
    def is_failed(self) -> bool:
        """Return True if any node failed and exceeded retry budget."""
        return any(node.status == NodeStatus.FAILED for node in self.nodes.values())

    def evaluate_condition(self, node: DAGNode, context: Optional[Dict[str, Any]] = None) -> bool:
        """Evaluate conditional execution branch for a DAG node."""
        if not node.condition:
            return True

        cond = node.condition.strip()
        ctx = context or {}

        # 1. Preset condition shorthands
        if cond == "upstream_success":
            for dep_id in node.dependencies:
                dep_node = self.nodes.get(dep_id)
                if not dep_node or dep_node.status != NodeStatus.COMPLETED:
                    return False
            return True

        if cond == "has_results":
            target_id = node.condition_target or (node.dependencies[0] if node.dependencies else None)
            if target_id and target_id in self.nodes:
                target_node = self.nodes[target_id]
                res = target_node.result_data or {}
                return bool(res and any(res.values()))
            return False

        if cond == "has_error":
            target_id = node.condition_target or (node.dependencies[0] if node.dependencies else None)
            if target_id and target_id in self.nodes:
                return bool(self.nodes[target_id].error_message)
            return False

        # 2. Key-value or boolean context evaluation
        if cond in ctx:
            return bool(ctx[cond])

        # 3. Simple equality check (e.g. 'status == success' or 'action == write')
        if "==" in cond:
            left, right = [p.strip() for p in cond.split("==", 1)]
            val = ctx.get(left)
            return str(val).lower() == right.lower().strip("\"'")

        if "!=" in cond:
            left, right = [p.strip() for p in cond.split("!=", 1)]
            val = ctx.get(left)
            return str(val).lower() != right.lower().strip("\"'")

        return True

    def get_runnable_nodes(self, context: Optional[Dict[str, Any]] = None) -> List[DAGNode]:
        """Return all nodes whose dependencies have completed and conditions are satisfied."""
        changed = True
        while changed:
            changed = False
            for node in self.nodes.values():
                if node.status != NodeStatus.PENDING:
                    continue

                # Check if all prerequisite dependencies are in COMPLETED or SKIPPED
                deps_met = all(
                    self.nodes[dep_id].status in [NodeStatus.COMPLETED, NodeStatus.SKIPPED]
                    for dep_id in node.dependencies
                    if dep_id in self.nodes
                )
                if deps_met:
                    # Evaluate conditional branch
                    if not self.evaluate_condition(node, context):
                        node.status = NodeStatus.SKIPPED
                        node.skipped_reason = f"Condition '{node.condition}' evaluated to False"
                        changed = True  # Re-evaluate as skipping this node might unblock dependents

        # Return all pending nodes whose dependencies are satisfied
        runnable = []
        for node in self.nodes.values():
            if node.status != NodeStatus.PENDING:
                continue

            deps_met = all(
                self.nodes[dep_id].status in [NodeStatus.COMPLETED, NodeStatus.SKIPPED]
                for dep_id in node.dependencies
                if dep_id in self.nodes
            )
            if deps_met:
                runnable.append(node)
        return runnable

    def update_node_status(
        self,
        node_id: str,
        status: NodeStatus,
        result_data: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None,
        duration_ms: int = 0
    ) -> None:
        """Update node status and record results."""
        if node_id in self.nodes:
            node = self.nodes[node_id]
            node.status = status
            if result_data is not None:
                node.result_data = result_data
            if error_message is not None:
                node.error_message = error_message
            if duration_ms > 0:
                node.execution_duration_ms = duration_ms
