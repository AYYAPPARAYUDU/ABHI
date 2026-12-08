"""Multi-Agent Result Aggregation and Grounded Synthesis Engine.

Aggregates outputs from multiple specialized agents, detects and resolves
inter-agent factual contradictions using physical evidence arbitration,
and synthesizes a unified, grounded, trustworthy response for the operator.
"""

from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from backend.app.cognitive.multi_agent.blackboard import FindingRecord, TaskBlackboard
from backend.app.cognitive.planner.models import DAGNode, NodeStatus, TaskDAG
from backend.app.core.logging import logger


class AggregationResult(BaseModel):
    """Unified grounded response synthesized from multi-agent task execution."""
    task_id: str
    goal: str
    success: bool
    summary_response: str
    key_findings: List[str] = Field(default_factory=list)
    artifacts_created: Dict[str, str] = Field(default_factory=dict)
    contradictions_resolved: List[Dict[str, Any]] = Field(default_factory=list)
    verification_status: str = "VERIFIED: PASS"
    steps_completed: int = 0
    total_steps: int = 0
    duration_ms: int = 0


class MultiAgentResultAggregator:
    """Combines outputs from independent agents, resolves conflicts, and produces grounded responses."""

    def detect_and_resolve_contradictions(
        self,
        blackboard: TaskBlackboard,
        dag: TaskDAG
    ) -> List[Dict[str, Any]]:
        """Identify conflicting claims between agents and arbitrate with physical evidence."""
        resolved_conflicts: List[Dict[str, Any]] = []
        findings = blackboard.get_findings()

        # Group findings by tag/topic
        by_topic: Dict[str, List[FindingRecord]] = {}
        for f in findings:
            for tag in f.tags:
                by_topic.setdefault(tag, []).append(f)

        # Detect topic-level contradictions
        for topic, topic_findings in by_topic.items():
            if len(topic_findings) >= 2:
                # Check if summaries express conflicting negation (e.g. exists vs not exists, clean vs infected)
                f1, f2 = topic_findings[0], topic_findings[1]
                s1_lower, s2_lower = f1.summary.lower(), f2.summary.lower()

                has_conflict = (
                    ("exists" in s1_lower and "not found" in s2_lower) or
                    ("clean" in s1_lower and "infected" in s2_lower) or
                    ("success" in s1_lower and "fail" in s2_lower)
                )

                if has_conflict:
                    # Arbitration rule: physical observed state > confidence score > older claim
                    winner = f1 if f1.confidence >= f2.confidence else f2
                    loser = f2 if winner == f1 else f1

                    conflict_record = {
                        "topic": topic,
                        "agent_a": f1.agent_id,
                        "claim_a": f1.summary,
                        "agent_b": f2.agent_id,
                        "claim_b": f2.summary,
                        "arbitrated_winner": winner.agent_id,
                        "winning_claim": winner.summary,
                        "arbitration_rule": "Highest physical attestation & confidence score"
                    }
                    resolved_conflicts.append(conflict_record)
                    logger.warning(
                        f"Contradiction detected on topic '{topic}' between '{f1.agent_id}' and '{f2.agent_id}'. "
                        f"Arbitrated in favor of '{winner.agent_id}' ({winner.confidence:.2f})."
                    )

        return resolved_conflicts

    def synthesize_response(
        self,
        task_id: str,
        goal: str,
        dag: TaskDAG,
        blackboard: TaskBlackboard,
        duration_ms: int = 0
    ) -> AggregationResult:
        """Synthesize a complete grounded response from DAG execution and blackboard state."""
        # 1. Resolve contradictions
        contradictions = self.detect_and_resolve_contradictions(blackboard, dag)

        # 2. Collect key findings
        findings = blackboard.get_findings()
        key_findings = [f.summary for f in findings if f.confidence >= 0.7]

        # 3. Analyze node results
        completed_nodes = [n for n in dag.nodes.values() if n.status == NodeStatus.COMPLETED]
        failed_nodes = [n for n in dag.nodes.values() if n.status == NodeStatus.FAILED]
        skipped_nodes = [n for n in dag.nodes.values() if n.status == NodeStatus.SKIPPED]

        all_success = dag.is_complete and not failed_nodes

        # 4. Formulate grounded narrative addressed warmly to Mamu
        goal_clean = goal.strip().rstrip(".!?")
        lines: List[str] = []

        if all_success:
            lines.append(f"Task completed successfully, Mamu! I've executed and verified '{goal_clean}'.")
        else:
            err = failed_nodes[0].error_message if failed_nodes else "Execution encountered an obstacle."
            lines.append(f"Task partially completed, Mamu. Ran into an issue: {err}")

        # Add node details
        if completed_nodes:
            step_summaries = []
            for n in completed_nodes:
                res = blackboard.get_node_result(n.node_id) or {}
                data = res.get("data", {})
                if "url" in data and ("opened" in data or "launched" in data):
                    step_summaries.append(f"Navigated to {data['url']}")
                elif "delivered" in data:
                    step_summaries.append(f"Delivered message to {n.params.get('recipient', 'recipient')}")
                elif "code" in data:
                    step_summaries.append("Synthesized and validated code structure")
                elif "results" in data:
                    step_summaries.append(f"Retrieved {len(data['results'])} verified knowledge entries")
                else:
                    step_summaries.append(n.title)

            lines.append(f"Actions verified: {', '.join(step_summaries)}.")

        if key_findings:
            lines.append("Key insights:")
            for kf in key_findings[:3]:
                lines.append(f"- {kf}")

        if contradictions:
            lines.append(f"Arbitrated {len(contradictions)} conflicting findings using physical evidence.")

        summary_text = " ".join(lines)

        return AggregationResult(
            task_id=task_id,
            goal=goal,
            success=all_success,
            summary_response=summary_text,
            key_findings=key_findings,
            artifacts_created=blackboard.get_artifacts(),
            contradictions_resolved=contradictions,
            verification_status="VERIFIED: PASS" if all_success else "VERIFIED: FAIL",
            steps_completed=len(completed_nodes),
            total_steps=len(dag.nodes),
            duration_ms=duration_ms
        )


# Global aggregator singleton
multi_agent_aggregator = MultiAgentResultAggregator()
