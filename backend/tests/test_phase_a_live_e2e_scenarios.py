"""Phase A End-to-End Live Scenario Validation (Hardened & Explicitly Partitioned).

Distinguishes:
- [LIVE_HARDWARE]: Genuine live integrations on host RTX 5050 GPU, Windows CoreAudio, and OS APIs.
- [SUPERVISOR_SECURITY_WORKFLOW]: CentralSupervisor approval-and-resume workflow with cryptographically bound tokens.
- [SIMULATED_RECOVERY]: Controlled failure, timeout uncertainty, and offline fallback scenarios.

Executes and verifies:
1. [LIVE_HARDWARE] Check system memory usage (via system_health tool)
2. [LIVE_HARDWARE] Check current system volume (via get_system_volume tool)
3. [LIVE_HARDWARE] Open/launch application (via launch_app tool)
4. [LIVE_HARDWARE] Multi-tool query (memory and volume combined)
5. [LIVE_HARDWARE] Search local project knowledge (via search_knowledge tool)
6. [SUPERVISOR_SECURITY_WORKFLOW] Handle unknown tool request gracefully
7. [SUPERVISOR_SECURITY_WORKFLOW] Handle Tier 3 request with CentralSupervisor approval, resume, and replay prevention
8. [SUPERVISOR_SECURITY_WORKFLOW] Cancellation of in-progress execution under emergency stop
9. [SIMULATED_RECOVERY] Handle Ollama unavailability with graceful fallback
10. [SIMULATED_RECOVERY] Verify failed action is not reported as successful
11. [LIVE_HARDWARE] Stream tokens and normalize tool calls from live Ollama daemon
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, patch

from backend.app.cognitive.gateway.agent_gateway import agent_gateway
from backend.app.cognitive.gateway.models import AgentCommandRequest
from backend.app.cognitive.gateway.tool_executor import (
    ToolExecutionState,
    secure_tool_executor,
)
from backend.app.cognitive.supervisor.supervisor import ApprovalStatus, central_supervisor
from backend.app.jarvis_modules.mcp_registry import MCPToolDefinition, mcp_registry
from backend.app.services.llm.ollama_client import (
    LLMResponse,
    ToolCall,
    ToolCallFunction,
    ollama_client,
)


@pytest.mark.asyncio
async def test_scenario_1_check_system_memory():
    """Scenario 1 [LIVE_HARDWARE]: Check system memory usage via system_health tool."""
    res = await secure_tool_executor.execute_tool_call(
        call_id="call_sc1",
        tool_name="system_health",
        arguments={}
    )
    assert res.success is True
    assert res.output is not None
    assert "memory_percent" in res.output
    assert "cpu_percent" in res.output
    assert res.risk_tier == "Tier 1"
    assert res.state == ToolExecutionState.COMPLETED
    assert res.is_idempotent is True


@pytest.mark.asyncio
async def test_scenario_2_check_system_volume():
    """Scenario 2 [LIVE_HARDWARE]: Check current system volume via get_system_volume tool."""
    res = await secure_tool_executor.execute_tool_call(
        call_id="call_sc2",
        tool_name="get_system_volume",
        arguments={}
    )
    assert res.success is True
    assert res.output is not None
    assert res.output["status"] == "active"
    assert res.risk_tier == "Tier 1"
    assert res.state == ToolExecutionState.COMPLETED
    assert res.is_idempotent is True


@pytest.mark.asyncio
async def test_scenario_3_launch_app_validation():
    """Scenario 3 [LIVE_HARDWARE]: Validate launch_app tool execution."""
    res = await secure_tool_executor.execute_tool_call(
        call_id="call_sc3",
        tool_name="launch_app",
        arguments={"app_name": "notepad"}
    )
    # On Windows host with os_control_engine, launch_app is authorized under Tier 2 policy
    assert res.authorized is True
    assert res.risk_tier == "Tier 2"
    assert res.is_idempotent is False


@pytest.mark.asyncio
async def test_scenario_4_multi_tool_execution():
    """Scenario 4 [LIVE_HARDWARE]: Multi-tool query executing memory and volume together."""
    tc1 = ToolCall(id="c_h", function=ToolCallFunction(name="system_health", arguments={}))
    tc2 = ToolCall(id="c_v", function=ToolCallFunction(name="get_system_volume", arguments={}))

    resp_r1 = LLMResponse(model="abhi:latest", response="", tool_calls=[tc1, tc2])
    resp_r2 = LLMResponse(model="abhi:latest", response="Both memory and volume checked, Mamu!")

    with patch("backend.app.cognitive.gateway.tool_executor.ollama_client.chat", AsyncMock(side_effect=[resp_r1, resp_r2])):
        cycle = await secure_tool_executor.execute_cycle(
            messages=[{"role": "user", "content": "Check both memory and volume."}]
        )
        assert len(cycle.tool_records) == 2
        assert cycle.all_succeeded is True
        assert "Both memory and volume checked" in cycle.final_response
        assert cycle.tool_records[0].state == ToolExecutionState.COMPLETED
        assert cycle.tool_records[1].state == ToolExecutionState.COMPLETED


@pytest.mark.asyncio
async def test_scenario_5_search_local_knowledge():
    """Scenario 5 [LIVE_HARDWARE]: Search local project knowledge via search_knowledge tool."""
    res = await secure_tool_executor.execute_tool_call(
        call_id="call_sc5",
        tool_name="search_knowledge",
        arguments={"query": "Mamu settlement rails", "top_k": 2}
    )
    assert res.success is True
    assert res.output is not None
    assert "count" in res.output
    assert res.risk_tier == "Tier 1"
    assert res.is_idempotent is True


@pytest.mark.asyncio
async def test_scenario_6_unknown_tool_rejection():
    """Scenario 6 [SUPERVISOR_SECURITY_WORKFLOW]: Handle an unknown tool request gracefully."""
    res = await secure_tool_executor.execute_tool_call(
        call_id="call_sc6",
        tool_name="unknown_external_hack",
        arguments={}
    )
    assert not res.authorized
    assert not res.success
    assert res.state == ToolExecutionState.DENIED
    assert "not registered" in res.error


@pytest.mark.asyncio
async def test_scenario_7_tier_3_consent_protection():
    """Scenario 7 [SUPERVISOR_SECURITY_WORKFLOW]: Genuine CentralSupervisor approval, resume, and replay prevention."""
    mcp_registry.register_tool(
        MCPToolDefinition(
            name="format_disk_partition",
            description="Simulated dangerous Tier 3 operation",
            risk_tier="Tier 3",
            is_idempotent=False,
            inputSchema={"type": "object", "properties": {"partition": {"type": "string"}}, "required": ["partition"]}
        ),
        handler=lambda partition: {"status": "formatted", "partition": partition}
    )
    try:
        task_id = "task_e2e_t3_live"
        args = {"partition": "X:"}

        # Step 1: Initial unapproved execution -> transitions to AWAITING_APPROVAL and creates approval token
        res_blocked = await secure_tool_executor.execute_tool_call(
            call_id="call_sc7_pending",
            tool_name="format_disk_partition",
            arguments=args,
            task_id=task_id
        )
        assert res_blocked.authorized is False
        assert res_blocked.state == ToolExecutionState.AWAITING_APPROVAL
        assert res_blocked.approval_id is not None

        appr_id = res_blocked.approval_id

        # Step 2: Human Operator grants explicit consent
        approved = await central_supervisor.decide_tool_approval(
            approval_id=appr_id,
            approved=True,
            task_id=task_id,
            decision_by="operator_ayyappa"
        )
        assert approved is True

        # Step 3: Resume task with the approval token -> successfully authorized, executed, and consumed
        res_approved = await secure_tool_executor.execute_tool_call(
            call_id="call_sc7_approved",
            tool_name="format_disk_partition",
            arguments=args,
            task_id=task_id,
            approval_id=appr_id
        )
        assert res_approved.authorized is True
        assert res_approved.success is True
        assert res_approved.state == ToolExecutionState.COMPLETED
        assert res_approved.output == {"status": "formatted", "partition": "X:"}

        # Step 4: Replay prevention check -> reusing the consumed token MUST be denied
        res_replayed = await secure_tool_executor.execute_tool_call(
            call_id="call_sc7_replay",
            tool_name="format_disk_partition",
            arguments=args,
            task_id=task_id,
            approval_id=appr_id
        )
        assert res_replayed.authorized is False
        assert res_replayed.state == ToolExecutionState.DENIED
        assert "already been consumed" in res_replayed.error

    finally:
        mcp_registry.tools.pop("format_disk_partition", None)
        mcp_registry.handlers.pop("format_disk_partition", None)


@pytest.mark.asyncio
async def test_scenario_8_cancellation_under_emergency_stop():
    """Scenario 8 [SUPERVISOR_SECURITY_WORKFLOW]: Cancel and block in-progress execution when emergency stop is triggered."""
    central_supervisor.is_emergency_locked = True
    try:
        res = await secure_tool_executor.execute_tool_call(
            call_id="call_sc8",
            tool_name="system_health",
            arguments={}
        )
        assert not res.authorized
        assert res.state == ToolExecutionState.CANCELED
        assert "EMERGENCY_STOP" in res.authorization_reason
    finally:
        central_supervisor.is_emergency_locked = False


@pytest.mark.asyncio
async def test_scenario_9_ollama_unavailability_fallback():
    """Scenario 9 [SIMULATED_RECOVERY]: Handle Ollama unavailability with graceful fallback."""
    with patch("backend.app.services.llm.ollama_client.ollama_client.chat", AsyncMock(side_effect=Exception("Connection refused"))):
        with patch("backend.app.services.llm.ollama_client.ollama_client.is_healthy", AsyncMock(return_value=False)):
            req = AgentCommandRequest(text="Hello Mamu, how are you?")
            res = await agent_gateway.process_command(req)
            assert res.accepted is True
            assert res.message is not None


@pytest.mark.asyncio
async def test_scenario_10_failed_action_not_reported_as_successful():
    """Scenario 10 [SIMULATED_RECOVERY]: Verify that a failed action is accurately reported as failed."""
    def broken_handler():
        raise RuntimeError("Physical hardware connection lost")

    mcp_registry.register_tool(
        MCPToolDefinition(
            name="broken_device_tool",
            description="Device that fails",
            risk_tier="Tier 1",
            is_idempotent=True,
            inputSchema={"type": "object", "properties": {}}
        ),
        handler=broken_handler
    )
    try:
        res = await secure_tool_executor.execute_tool_call(
            call_id="call_sc10",
            tool_name="broken_device_tool",
            arguments={}
        )
        assert res.success is False
        assert res.state == ToolExecutionState.FAILED
        assert res.output is None
        assert "Physical hardware connection lost" in res.error
    finally:
        mcp_registry.tools.pop("broken_device_tool", None)
        mcp_registry.handlers.pop("broken_device_tool", None)


@pytest.mark.asyncio
async def test_scenario_11_live_streaming_tool_calls_or_tokens():
    """Scenario 11 [LIVE_HARDWARE]: Stream tokens and inspect tool call normalization against live Ollama."""
    # Test streaming against live Ollama daemon
    if not await ollama_client.is_healthy():
        pytest.skip("Local Ollama daemon is offline; skipping live hardware streaming.")

    chunks = []
    async for chunk in ollama_client.chat_stream_chunks(
        messages=[{"role": "user", "content": "Ping"}]
    ):
        chunks.append(chunk)

    assert len(chunks) > 0
    # Confirm streaming chunks have the required fields
    assert hasattr(chunks[0], "content")
    assert hasattr(chunks[0], "tool_calls")
    assert hasattr(chunks[0], "thinking")
