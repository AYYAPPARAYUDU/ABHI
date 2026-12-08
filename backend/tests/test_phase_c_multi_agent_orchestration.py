"""Comprehensive Integration and Acceptance Test Suite for Phase C: Advanced Multi-Agent Orchestration.

Tests:
1. Dynamic agent squad selection based on task domain requirements.
2. Parallel and dependent TaskDAG execution with bounded concurrency.
3. Conditional branching (skipping unneeded branches, continuing satisfied paths).
4. Shared context blackboard, least-privilege scoping, and parameter interpolation.
5. Structured inter-agent communication via AgentEnvelope and findings ledger.
6. Contradiction detection and physical evidence arbitration in result aggregator.
7. Supervisor governance: anti-self-approval enforcement and emergency stop halt.
8. Resource governor: concurrency limits and proactive VRAM pressure management.
9. Phase B self-healing recovery integration during agent execution failures.
10. Task persistence and safe resumption after interruption or restart.
"""

import asyncio
import os
import pytest
import time
import uuid
from typing import Any, Dict

from backend.app.cognitive.multi_agent.aggregator import (
    AggregationResult,
    multi_agent_aggregator,
)
from backend.app.cognitive.multi_agent.blackboard import TaskBlackboard
from backend.app.cognitive.multi_agent.dynamic_selector import (
    DynamicAgentSelector,
    dynamic_agent_selector,
)
from backend.app.cognitive.multi_agent.models import (
    AgentEnvelope,
    AgentEnvelopePayload,
    EnvelopeStatus,
    EnvelopeType,
)
from backend.app.cognitive.multi_agent.orchestrator import (
    AutonomousMultiAgentOrchestrator,
    multi_agent_orchestrator,
)
from backend.app.cognitive.multi_agent.scheduler import (
    MultiAgentResourceScheduler,
    resource_scheduler,
)
from backend.app.cognitive.planner.models import DAGNode, NodeStatus, TaskDAG
from backend.app.cognitive.registry.base_agent import BaseAgent
from backend.app.cognitive.registry.models import AgentMetadata, AgentTaskRequest, AgentTaskResult
from backend.app.cognitive.registry.registry import agent_registry
from backend.app.cognitive.supervisor.supervisor import (
    ApprovalStatus,
    CentralSupervisor,
    SupervisorState,
    central_supervisor,
)
from backend.app.services.memory.repository import memory_repo


@pytest.fixture(autouse=True)
def reset_supervisor_and_scheduler():
    central_supervisor.emergency_reset()
    multi_agent_orchestrator.clear_history()


# -----------------------------------------------------------------------------
# 1. Dynamic Agent Selection Tests
# -----------------------------------------------------------------------------
def test_dynamic_agent_selection_by_domain():
    """Verify that DynamicAgentSelector selects minimal, specialized agents rather than all agents."""
    # Coding goal
    coding_squad = dynamic_agent_selector.select_agents("write a python script for quicksort")
    agent_ids = [a.agent_id for a in coding_squad]
    assert "coding_agent" in agent_ids or "agent_4_system" in agent_ids
    assert "agent_8_qa_critic" in agent_ids  # QA verifier automatically included
    assert "media_studio_agent" not in agent_ids  # Unrelated agent omitted

    # Web browsing goal
    browse_squad = dynamic_agent_selector.select_agents("browse to https://docs.python.org and search for asyncio")
    browse_ids = [a.agent_id for a in browse_squad]
    assert "browser_agent" in browse_ids or "agent_2_browser" in browse_ids
    assert "agent_8_qa_critic" in browse_ids

    # Research goal
    research_squad = dynamic_agent_selector.select_agents("research quantum error correction papers")
    research_ids = [a.agent_id for a in research_squad]
    assert "rag_agent" in research_ids or "agent_5_researcher" in research_ids


def test_dynamic_selector_enforces_security_for_destructive_intent():
    """Verify that destructive or security-sensitive intent automatically includes agent_9_security."""
    sec_squad = dynamic_agent_selector.select_agents("delete all temporary files and reset auth token")
    sec_ids = [a.agent_id for a in sec_squad]
    assert "agent_9_security" in sec_ids


# -----------------------------------------------------------------------------
# 2. Shared Context Blackboard & Parameter Interpolation
# -----------------------------------------------------------------------------
def test_blackboard_context_and_param_resolution():
    """Verify blackboard parameter interpolation ($step_1.data.code, $context.url)."""
    bb = TaskBlackboard(task_id="t_bb_1", goal="Test parameter interpolation")
    bb.set_context("target_host", "127.0.0.1")

    # Record node 1 result
    bb.record_node_result(
        node_id="step_1",
        agent_id="coding_agent",
        success=True,
        data={"code": "print('hello')", "tokens": 42},
        observed_state={"file": "test.py"}
    )

    # Interpolate params for step 2
    raw_params = {
        "script": "$step_1.data.code",
        "host": "$context.target_host",
        "tokens": "$step_1.data.tokens",
        "literal": "static_value"
    }
    resolved = bb.resolve_params(raw_params)

    assert resolved["script"] == "print('hello')"
    assert resolved["host"] == "127.0.0.1"
    assert resolved["tokens"] == 42
    assert resolved["literal"] == "static_value"


def test_blackboard_least_privilege_context_scoping():
    """Verify get_scoped_context_for_agent only exposes immediate dependencies."""
    bb = TaskBlackboard(task_id="t_scope", goal="Test least privilege scoping")
    bb.record_node_result("step_1", "agent_1", True, data={"key1": "val1"})
    bb.record_node_result("step_2", "agent_2", True, data={"key2": "val2"})

    # Node 3 depends only on step_2
    node_3 = DAGNode(
        node_id="step_3",
        title="Dependent step",
        agent_id="coding_agent",
        action="read_file",
        dependencies=["step_2"]
    )

    scoped = bb.get_scoped_context_for_agent("coding_agent", node_3)
    assert "step_2" in scoped["dependencies_results"]
    assert "step_1" not in scoped["dependencies_results"]


# -----------------------------------------------------------------------------
# 3. DAG Execution with Conditional Branching
# -----------------------------------------------------------------------------
def test_dag_conditional_branching_evaluation():
    """Verify conditional branches: satisfied conditions run, unsatisfied conditions skip."""
    n1 = DAGNode(node_id="step_1", title="Step 1", agent_id="coding_agent", action="check", status=NodeStatus.PENDING)
    n_true = DAGNode(
        node_id="step_branch_true",
        title="Runs on true",
        agent_id="coding_agent",
        action="execute",
        dependencies=["step_1"],
        condition="has_results",
        condition_target="step_1",
        status=NodeStatus.PENDING
    )
    n_false = DAGNode(
        node_id="step_branch_false",
        title="Runs on error",
        agent_id="coding_agent",
        action="recover",
        dependencies=["step_1"],
        condition="has_error",
        condition_target="step_1",
        status=NodeStatus.PENDING
    )

    dag = TaskDAG(
        dag_id="dag_cond",
        task_id="task_cond",
        goal="Test conditional branching",
        nodes={"step_1": n1, "step_branch_true": n_true, "step_branch_false": n_false}
    )

    # Initial: only step_1 runnable
    assert [n.node_id for n in dag.get_runnable_nodes()] == ["step_1"]

    # Step 1 completes with results (no error)
    dag.update_node_status("step_1", NodeStatus.COMPLETED, result_data={"found": True})

    # Evaluate runnable nodes: step_branch_true should be runnable, step_branch_false should be SKIPPED
    runnables = dag.get_runnable_nodes()
    assert len(runnables) == 1
    assert runnables[0].node_id == "step_branch_true"
    assert dag.nodes["step_branch_false"].status == NodeStatus.SKIPPED


# -----------------------------------------------------------------------------
# 4. Multi-Agent DAG Execution & Parallel Wavefronts
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_multi_agent_dag_parallel_and_sequential_execution():
    """Verify parallel wavefront execution of independent nodes and sequential joins."""
    n1 = DAGNode(node_id="p1", title="Parallel Task 1", agent_id="coding_agent", action="list_directory", params={"path": "."}, status=NodeStatus.PENDING)
    n2 = DAGNode(node_id="p2", title="Parallel Task 2", agent_id="coding_agent", action="list_directory", params={"path": "backend"}, status=NodeStatus.PENDING)
    n3 = DAGNode(node_id="join", title="Join Step", agent_id="coding_agent", action="list_directory", params={"path": "backend/app"}, dependencies=["p1", "p2"], status=NodeStatus.PENDING)

    dag = TaskDAG(
        dag_id="dag_wavefront",
        task_id="t_wave",
        goal="Execute parallel wavefront",
        nodes={"p1": n1, "p2": n2, "join": n3}
    )

    res = await multi_agent_orchestrator.execute_multi_agent_dag(
        task_id="t_wave",
        goal="Execute parallel wavefront",
        dag=dag
    )

    assert res.success is True
    assert res.steps_completed == 3
    assert dag.is_complete is True
    assert dag.nodes["p1"].status == NodeStatus.COMPLETED
    assert dag.nodes["p2"].status == NodeStatus.COMPLETED
    assert dag.nodes["join"].status == NodeStatus.COMPLETED


# -----------------------------------------------------------------------------
# 5. Contradiction Detection & Arbitration
# -----------------------------------------------------------------------------
def test_aggregator_contradiction_detection_and_arbitration():
    """Verify that multi_agent_aggregator resolves conflicting agent findings with physical proof."""
    bb = TaskBlackboard(task_id="t_contra", goal="Test contradiction resolution")
    dag = TaskDAG(dag_id="d1", task_id="t_contra", goal="Test contradiction resolution")

    # Agent A reports file exists with confidence 0.95
    bb.post_finding(
        agent_id="agent_4_system",
        summary="Physical file exists on disk and is clean.",
        confidence=0.95,
        tags=["file_integrity"]
    )
    # Agent B reports file not found with confidence 0.40
    bb.post_finding(
        agent_id="agent_5_researcher",
        summary="File not found in search index.",
        confidence=0.40,
        tags=["file_integrity"]
    )

    contradictions = multi_agent_aggregator.detect_and_resolve_contradictions(bb, dag)
    assert len(contradictions) == 1
    conflict = contradictions[0]
    assert conflict["topic"] == "file_integrity"
    assert conflict["arbitrated_winner"] == "agent_4_system"
    assert "clean" in conflict["winning_claim"]


# -----------------------------------------------------------------------------
# 6. Supervisor Governance: Anti-Self-Approval & Emergency Stop
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_anti_self_approval_enforcement():
    """Verify that an agent cannot approve its own Tier 3 tool request."""
    task_id = "t_sec_approval"
    req = await central_supervisor.request_tool_approval(
        task_id=task_id,
        tool_name="delete_database",
        arguments={"db": "test.db"},
        reason="Agent requesting maintenance"
    )

    # Attempt 1: Agent tries to approve its own request -> MUST BE REJECTED
    self_approve_ok = await central_supervisor.decide_tool_approval(
        approval_id=req.approval_id,
        approved=True,
        decision_by="agent_4_system"
    )
    assert self_approve_ok is False
    assert central_supervisor.get_approval_request(req.approval_id).status == ApprovalStatus.PENDING

    # Attempt 2: Operator explicitly approves -> GRANTED
    operator_approve_ok = await central_supervisor.decide_tool_approval(
        approval_id=req.approval_id,
        approved=True,
        decision_by="operator"
    )
    assert operator_approve_ok is True
    assert central_supervisor.get_approval_request(req.approval_id).status == ApprovalStatus.APPROVED


@pytest.mark.asyncio
async def test_emergency_stop_halts_multi_agent_orchestration():
    """Verify that triggering emergency stop blocks DAG node execution."""
    central_supervisor.is_emergency_locked = True

    n1 = DAGNode(node_id="step_emg", title="Must be blocked", agent_id="coding_agent", action="read_file", status=NodeStatus.PENDING)
    dag = TaskDAG(
        dag_id="dag_emg",
        task_id="t_emg",
        goal="Emergency stop block test",
        nodes={"step_emg": n1}
    )

    bb = TaskBlackboard(task_id="t_emg", goal="Emergency stop block test")
    res = await multi_agent_orchestrator.execute_multi_agent_dag("t_emg", "Emergency stop block test", dag, bb)

    assert dag.nodes["step_emg"].status == NodeStatus.SKIPPED
    assert dag.nodes["step_emg"].skipped_reason == "Emergency Stop Active"
    central_supervisor.emergency_reset()


# -----------------------------------------------------------------------------
# 7. Resource Governor & RTX 5050 VRAM Constraints
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_resource_scheduler_concurrency_and_metrics():
    """Verify bounded concurrency and VRAM headroom monitoring."""
    metrics = resource_scheduler.get_resource_metrics()
    assert "cpu_percent" in metrics
    assert "ram_percent" in metrics
    assert "gpu_vram_used_mb" in metrics
    assert metrics["gpu_vram_total_mb"] >= 8000.0  # RTX 5050 8,151 MB

    # Test bounded inference leases
    async with resource_scheduler.acquire_llm_inference_lease():
        assert resource_scheduler._active_inferences == 1
    assert resource_scheduler._active_inferences == 0

    # Test DAG size guardrails
    valid, err = resource_scheduler.validate_plan_boundaries(node_count=5)
    assert valid is True
    invalid, err_inv = resource_scheduler.validate_plan_boundaries(node_count=15)
    assert invalid is False
    assert "exceeds safety limit" in err_inv


# -----------------------------------------------------------------------------
# 8. Phase B Self-Healing Recovery Integration
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_self_healing_recovery_integration_on_node_failure():
    """Verify that recoverable errors trigger Phase B self-healing and retries."""
    node = DAGNode(
        node_id="n_heal",
        title="Database read step",
        agent_id="coding_agent",
        action="read_file",
        params={"path": "non_existent_file_xyz_123.py"},
        status=NodeStatus.PENDING,
        max_retries=1
    )
    dag = TaskDAG(dag_id="d_heal", task_id="t_heal", goal="Self healing test", nodes={"n_heal": node})
    bb = TaskBlackboard(task_id="t_heal", goal="Self healing test")

    res = await multi_agent_orchestrator.execute_multi_agent_dag("t_heal", "Self healing test", dag, bb)
    # The node fails verification because file doesn't exist, retries once, then completes failure without crash
    assert node.retry_count >= 1
    assert dag.is_failed is True


# -----------------------------------------------------------------------------
# 9. Persistence & Interrupted Task Resumption
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_task_persistence_and_safe_resumption():
    """Verify that tasks can be persisted and resumed safely."""
    task_id = f"t_persist_resume_{uuid.uuid4().hex[:8]}"
    goal = "Persist and resume multi-agent pipeline"

    # 1. Create task record in SQLite
    n1 = DAGNode(node_id="step_done", title="Completed Step", agent_id="coding_agent", action="list_directory", params={"path": "."}, status=NodeStatus.COMPLETED)
    n2 = DAGNode(node_id="step_resume", title="Step to Resume", agent_id="coding_agent", action="list_directory", params={"path": "backend"}, status=NodeStatus.PENDING)
    dag = TaskDAG(dag_id="dag_res", task_id=task_id, goal=goal, nodes={"step_done": n1, "step_resume": n2})

    await memory_repo.create_task(goal=goal, task_id=task_id, dag_data=dag.model_dump())

    # 2. Resume task via multi_agent_orchestrator
    res = await multi_agent_orchestrator.resume_interrupted_task(task_id)
    assert res is not None
    assert res.success is True
    assert res.steps_completed == 2  # step_done was preserved, step_resume completed successfully


@pytest.mark.asyncio
async def test_outcome_uncertain_preserves_paused_state():
    """Verify that an OUTCOME_UNCERTAIN node pauses the task and prevents blind resumption."""
    task_id = f"t_uncertain_{uuid.uuid4().hex[:8]}"
    goal = "Mutating operation with uncertain outcome"

    n1 = DAGNode(
        node_id="step_mutate",
        title="Mutating Step",
        agent_id="coding_agent",
        action="write_file",
        is_outcome_uncertain=True,
        status=NodeStatus.FAILED
    )
    dag = TaskDAG(dag_id="dag_unc", task_id=task_id, goal=goal, nodes={"step_mutate": n1})
    await memory_repo.create_task(goal=goal, task_id=task_id, dag_data=dag.model_dump())

    # Attempt resumption
    res = await multi_agent_orchestrator.resume_interrupted_task(task_id)
    assert res is not None
    assert res.success is False
    assert "OUTCOME_UNCERTAIN" in res.summary_response or "uncertain" in res.summary_response
    assert res.verification_status == "VERIFIED: PAUSED"
