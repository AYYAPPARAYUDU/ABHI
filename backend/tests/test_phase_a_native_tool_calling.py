"""Comprehensive Unit, Security, and Integration Tests for Phase A Native Tool Calling.

Covers:
1. SDK & HTTP Response Normalization & ToolCall Extraction
2. MCP Tool Schema Generation, Idempotency & Argument Validation
3. CentralSupervisor Approval Lifecycle (Request, Decision, Bound Execution, Replay Prevention, Revocation)
4. Streaming Native Tool Calls and Chunk Normalization
5. Error Handling, Timeouts, and Outcome Uncertainty (Idempotent vs Non-Idempotent)
6. Agent Gateway End-to-End Integration
"""

import asyncio
import json
import pytest
from typing import Any, Dict, List
from unittest.mock import AsyncMock, MagicMock, patch

from backend.app.cognitive.gateway.agent_gateway import agent_gateway
from backend.app.cognitive.gateway.models import AgentCommandRequest, CommandLifecycleState
from backend.app.cognitive.gateway.tool_executor import (
    SecureToolExecutor,
    ToolCycleResult,
    ToolExecutionRecord,
    ToolExecutionState,
    secure_tool_executor,
)
from backend.app.cognitive.supervisor.supervisor import ApprovalStatus, central_supervisor
from backend.app.jarvis_modules.mcp_registry import MCPToolDefinition, mcp_registry
from backend.app.services.llm.ollama_client import (
    LLMResponse,
    StreamChunk,
    ToolCall,
    ToolCallFunction,
    normalize_tool_calls,
    ollama_client,
)


# =============================================================================
# 1. Unit Tests: Normalization, Extraction & Schema Generation
# =============================================================================

def test_normalize_tool_calls_from_http_dict():
    """Verify tool call extraction from standard Ollama HTTP REST response dicts."""
    raw_calls = [
        {
            "id": "call_12345",
            "type": "function",
            "function": {
                "name": "set_volume",
                "arguments": {"level": 70}
            }
        }
    ]
    extracted = normalize_tool_calls(raw_calls)
    assert extracted is not None
    assert len(extracted) == 1
    assert extracted[0].id == "call_12345"
    assert extracted[0].function.name == "set_volume"
    assert extracted[0].function.arguments == {"level": 70}


def test_normalize_tool_calls_with_string_arguments():
    """Verify tool calls where arguments are encoded as JSON strings."""
    raw_calls = [
        {
            "id": "call_str_args",
            "function": {
                "name": "launch_app",
                "arguments": '{"app_name": "notepad", "arguments": "test.txt"}'
            }
        }
    ]
    extracted = normalize_tool_calls(raw_calls)
    assert extracted is not None
    assert extracted[0].function.name == "launch_app"
    assert extracted[0].function.arguments["app_name"] == "notepad"
    assert extracted[0].function.arguments["arguments"] == "test.txt"


def test_normalize_tool_calls_from_sdk_objects():
    """Verify tool call extraction from Ollama official Python SDK object hierarchy."""
    class MockFunction:
        name = "system_health"
        arguments = {}

    class MockSDKToolCall:
        id = "call_sdk_99"
        function = MockFunction()

    raw_calls = [MockSDKToolCall()]
    extracted = normalize_tool_calls(raw_calls)
    assert extracted is not None
    assert len(extracted) == 1
    assert extracted[0].id == "call_sdk_99"
    assert extracted[0].function.name == "system_health"
    assert extracted[0].function.arguments == {}


def test_normalize_tool_calls_handles_malformed_input():
    """Verify graceful handling of malformed or empty tool call payloads."""
    assert normalize_tool_calls(None) is None
    assert normalize_tool_calls([]) is None
    assert normalize_tool_calls("not_a_list") is None
    assert normalize_tool_calls([{"invalid": "data"}]) is None
    assert normalize_tool_calls([{"function": {"name": ""}}]) is None


def test_llm_response_has_tool_calls_property():
    """Verify LLMResponse accurately reports tool_call presence."""
    resp_text = LLMResponse(model="abhi:latest", response="Hello Mamu")
    assert not resp_text.has_tool_calls

    tc = ToolCall(
        id="call_1",
        function=ToolCallFunction(name="system_health", arguments={})
    )
    resp_tool = LLMResponse(model="abhi:latest", response="", tool_calls=[tc])
    assert resp_tool.has_tool_calls


def test_mcp_ollama_tool_schema_generation():
    """Verify standard MCP tools export valid Ollama-compatible function schemas."""
    tools = mcp_registry.get_ollama_tool_definitions()
    assert len(tools) >= 5
    tool_names = [t["function"]["name"] for t in tools]
    assert "system_health" in tool_names
    assert "set_volume" in tool_names
    assert "search_knowledge" in tool_names
    assert "launch_app" in tool_names

    for t in tools:
        assert t["type"] == "function"
        fn = t["function"]
        assert "name" in fn and fn["name"]
        assert "description" in fn and fn["description"]
        assert "parameters" in fn
        assert fn["parameters"]["type"] == "object"
        assert "properties" in fn["parameters"]


def test_mcp_argument_validation():
    """Verify tool argument validation against declared schemas."""
    valid, err = mcp_registry.validate_tool_call("launch_app", {"app_name": "notepad"})
    assert valid
    assert err is None

    valid_bad, err_bad = mcp_registry.validate_tool_call("launch_app", {})
    assert not valid_bad
    assert "Missing required argument 'app_name'" in err_bad

    valid_none, err_none = mcp_registry.validate_tool_call("non_existent_tool_xyz", {})
    assert not valid_none
    assert "not registered" in err_none


def test_mcp_argument_validation_rejects_type_mismatch_and_extra_arguments():
    """Verify declared JSON parameter types and schemas are enforced."""
    valid_bad, err_bad = mcp_registry.validate_tool_call(
        "set_volume",
        {"level": "70"}
    )
    assert not valid_bad
    assert "expected integer" in err_bad

    valid_extra, err_extra = mcp_registry.validate_tool_call(
        "set_volume",
        {"level": 70, "unexpected": True}
    )
    assert not valid_extra
    assert "Unexpected argument" in err_extra


def test_mcp_tool_idempotency_classification():
    """Verify read-only inspection tools are idempotent while mutation tools are non-idempotent."""
    assert mcp_registry.is_tool_idempotent("system_health") is True
    assert mcp_registry.is_tool_idempotent("get_system_volume") is True
    assert mcp_registry.is_tool_idempotent("search_knowledge") is True
    assert mcp_registry.is_tool_idempotent("launch_app") is False
    assert mcp_registry.is_tool_idempotent("set_volume") is False


# =============================================================================
# 2. Security, Emergency Stop & CentralSupervisor Approval Lifecycle Tests
# =============================================================================

def test_emergency_stop_blocks_all_tool_calls():
    """Verify that when CentralSupervisor is emergency-locked, tool execution is blocked."""
    central_supervisor.is_emergency_locked = True
    try:
        executor = SecureToolExecutor()
        authorized, tier, reason, state = executor.authorize_tool_call(
            tool_name="system_health",
            arguments={}
        )
        assert not authorized
        assert state == ToolExecutionState.CANCELED
        assert "EMERGENCY_STOP" in reason
    finally:
        central_supervisor.is_emergency_locked = False


def test_unregistered_tool_rejected():
    """Verify that model calls requesting unregistered functions are rejected."""
    executor = SecureToolExecutor()
    authorized, tier, reason, state = executor.authorize_tool_call(
        tool_name="malicious_unregistered_script",
        arguments={"cmd": "whoami"}
    )
    assert not authorized
    assert state == ToolExecutionState.DENIED
    assert "not registered" in reason


@pytest.mark.asyncio
async def test_tier_3_central_supervisor_approval_and_consume_lifecycle():
    """Verify complete CentralSupervisor approval, binding, and atomic consumption lifecycle."""
    mcp_registry.register_tool(
        MCPToolDefinition(
            name="test_destructive_wipe",
            description="Simulated Tier 3 destructive operation",
            risk_tier="Tier 3",
            is_idempotent=False,
            inputSchema={"type": "object", "properties": {"target": {"type": "string"}}, "required": ["target"]}
        ),
        handler=lambda target: {"status": "wiped", "target": target}
    )
    try:
        task_id = "task_t3_unit_1"
        args = {"target": "cache_partition"}

        # 1. Unapproved invocation -> transitions to AWAITING_APPROVAL and creates supervisor request
        rec_pending = await secure_tool_executor.execute_tool_call(
            call_id="call_t3_1",
            tool_name="test_destructive_wipe",
            arguments=args,
            task_id=task_id
        )
        assert not rec_pending.authorized
        assert rec_pending.state == ToolExecutionState.AWAITING_APPROVAL
        assert rec_pending.approval_id is not None

        appr_id = rec_pending.approval_id
        appr_req = central_supervisor.get_approval_request(appr_id)
        assert appr_req is not None
        assert appr_req.status == ApprovalStatus.PENDING
        assert appr_req.task_id == task_id
        assert appr_req.tool_name == "test_destructive_wipe"

        # 2. Operator explicitly approves the request
        ok = await central_supervisor.decide_tool_approval(
            approval_id=appr_id,
            approved=True,
            task_id=task_id,
            decision_by="operator_ayyappa"
        )
        assert ok is True
        assert appr_req.status == ApprovalStatus.APPROVED

        # 3. Resume task using the approved token -> executes and atomically consumes
        rec_executed = await secure_tool_executor.execute_tool_call(
            call_id="call_t3_2",
            tool_name="test_destructive_wipe",
            arguments=args,
            task_id=task_id,
            approval_id=appr_id
        )
        assert rec_executed.authorized is True
        assert rec_executed.state == ToolExecutionState.COMPLETED
        assert rec_executed.success is True
        assert rec_executed.output == {"status": "wiped", "target": "cache_partition"}
        assert appr_req.consumed is True

        # 4. Replay Prevention: Attempting to reuse the consumed approval token MUST fail
        rec_reused = await secure_tool_executor.execute_tool_call(
            call_id="call_t3_3",
            tool_name="test_destructive_wipe",
            arguments=args,
            task_id=task_id,
            approval_id=appr_id
        )
        assert rec_reused.authorized is False
        assert rec_reused.state == ToolExecutionState.DENIED
        assert "already been consumed" in rec_reused.error

        # 5. Argument Tampering Prevention: Modifying arguments invalidates the approval token
        appr_req2 = await central_supervisor.request_tool_approval(
            task_id=task_id,
            tool_name="test_destructive_wipe",
            arguments={"target": "safe_dir"}
        )
        await central_supervisor.decide_tool_approval(approval_id=appr_req2.approval_id, approved=True, task_id=task_id)
        # Try to execute with tampered target
        rec_tampered = await secure_tool_executor.execute_tool_call(
            call_id="call_t3_4",
            tool_name="test_destructive_wipe",
            arguments={"target": "malicious_root"},
            task_id=task_id,
            approval_id=appr_req2.approval_id
        )
        assert rec_tampered.authorized is False
        assert "Tool arguments modified" in rec_tampered.error

    finally:
        mcp_registry.tools.pop("test_destructive_wipe", None)
        mcp_registry.handlers.pop("test_destructive_wipe", None)


@pytest.mark.asyncio
async def test_tier_3_approval_token_revoked_by_emergency_stop():
    """Verify that emergency stop instantly revokes any pending or approved tokens."""
    req = await central_supervisor.request_tool_approval(
        task_id="task_revoke_1",
        tool_name="launch_app",
        arguments={"app_name": "cmd.exe"}
    )
    await central_supervisor.decide_tool_approval(req.approval_id, approved=True, task_id="task_revoke_1")
    assert req.status == ApprovalStatus.APPROVED

    # Trigger Emergency Stop
    await central_supervisor.emergency_stop()
    try:
        assert req.status == ApprovalStatus.REVOKED
        consumed, reason = central_supervisor.consume_approval(
            approval_id=req.approval_id,
            task_id="task_revoke_1",
            tool_name="launch_app",
            arguments={"app_name": "cmd.exe"}
        )
        assert not consumed
        assert "EMERGENCY_STOP" in reason or "revoked" in reason
    finally:
        central_supervisor.emergency_reset()


def test_sensitive_credential_redaction():
    """Verify sensitive credentials are systematically redacted from tool execution logs."""
    executor = SecureToolExecutor()
    raw_args = {
        "app_name": "chrome",
        "api_key": "sk-secret-12345",
        "password": "supersecretpassword",
        "nested": {"token": "bearer-xyz", "safe_field": "hello"}
    }
    sanitized = executor._sanitize_for_logging(raw_args)
    assert sanitized["api_key"] == "[REDACTED]"
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["nested"]["token"] == "[REDACTED]"
    assert sanitized["nested"]["safe_field"] == "hello"


# =============================================================================
# 3. Timeout, Idempotency & Outcome Uncertainty Tests
# =============================================================================

@pytest.mark.asyncio
async def test_tool_timeout_outcome_uncertainty_non_idempotent():
    """Verify that non-idempotent tool timeout produces OUTCOME_UNCERTAIN and forbids auto-retry."""
    async def hanging_mutation():
        await asyncio.sleep(2.0)
        return {"status": "mutated"}

    mcp_registry.register_tool(
        MCPToolDefinition(
            name="hanging_mutation_tool",
            description="Simulated mutating action",
            risk_tier="Tier 2",
            is_idempotent=False,
            inputSchema={"type": "object", "properties": {}}
        ),
        handler=hanging_mutation
    )
    try:
        executor = SecureToolExecutor(default_per_tool_timeout=0.05)
        rec = await executor.execute_tool_call(
            call_id="call_hang_mut",
            tool_name="hanging_mutation_tool",
            arguments={}
        )
        assert not rec.success
        assert rec.state == ToolExecutionState.OUTCOME_UNCERTAIN
        assert rec.outcome_uncertain is True
        assert "strictly prohibited" in rec.error
    finally:
        mcp_registry.tools.pop("hanging_mutation_tool", None)
        mcp_registry.handlers.pop("hanging_mutation_tool", None)


@pytest.mark.asyncio
async def test_tool_timeout_idempotent_safe_retry():
    """Verify that read-only/idempotent tool timeout produces TIMED_OUT and permits safe retry."""
    async def hanging_read():
        await asyncio.sleep(2.0)
        return {"data": "read_data"}

    mcp_registry.register_tool(
        MCPToolDefinition(
            name="hanging_read_tool",
            description="Simulated read-only action",
            risk_tier="Tier 1",
            is_idempotent=True,
            inputSchema={"type": "object", "properties": {}}
        ),
        handler=hanging_read
    )
    try:
        executor = SecureToolExecutor(default_per_tool_timeout=0.05)
        rec = await executor.execute_tool_call(
            call_id="call_hang_read",
            tool_name="hanging_read_tool",
            arguments={}
        )
        assert not rec.success
        assert rec.state == ToolExecutionState.TIMED_OUT
        assert rec.outcome_uncertain is False
        assert "safe to retry" in rec.error
    finally:
        mcp_registry.tools.pop("hanging_read_tool", None)
        mcp_registry.handlers.pop("hanging_read_tool", None)


# =============================================================================
# 4. Streaming Tool-Call Normalization Tests
# =============================================================================

@pytest.mark.asyncio
async def test_chat_stream_chunks_yields_normalized_tool_calls_and_thinking():
    """Verify chat_stream_chunks normalizes streaming tool calls and thinking tokens."""
    # Simulate a stream with thinking, tool call, and done chunks
    chunks_data = [
        {"message": {"role": "assistant", "content": "", "thinking": "Evaluating system metrics."}, "done": False},
        {
            "message": {
                "role": "assistant",
                "content": "",
                "tool_calls": [{"id": "stream_call_1", "function": {"name": "system_health", "arguments": {}}}]
            },
            "done": False
        },
        {"message": {"role": "assistant", "content": ""}, "done": True, "total_duration": 15000000}
    ]

    async def mock_aiter_lines():
        for d in chunks_data:
            yield json.dumps(d)

    mock_response = MagicMock()
    mock_response.aiter_lines = mock_aiter_lines
    mock_response.raise_for_status = MagicMock()

    class MockStreamContext:
        async def __aenter__(self):
            return mock_response
        async def __aexit__(self, *args):
            pass

    mock_client = MagicMock()
    mock_client.stream.return_value = MockStreamContext()
    mock_client_ctx = MagicMock()
    mock_client_ctx.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client_ctx.__aexit__ = AsyncMock()

    with patch("httpx.AsyncClient", return_value=mock_client_ctx):
        with patch.object(ollama_client, "_get_sdk_client", return_value=None):
            yielded_chunks: List[StreamChunk] = []
            async for chunk in ollama_client.chat_stream_chunks(
                messages=[{"role": "user", "content": "Check memory"}]
            ):
                yielded_chunks.append(chunk)

            assert len(yielded_chunks) == 3
            # First chunk had thinking
            assert yielded_chunks[0].thinking == "Evaluating system metrics."
            # Second chunk had normalized tool call
            assert yielded_chunks[1].tool_calls is not None
            assert len(yielded_chunks[1].tool_calls) == 1
            assert yielded_chunks[1].tool_calls[0].function.name == "system_health"
            # Accumulated tool calls in client property
            assert ollama_client.last_stream_tool_calls is not None
            assert ollama_client.last_stream_tool_calls[0].function.name == "system_health"


# =============================================================================
# 5. Multi-Turn Orchestration & Agent Gateway Tests
# =============================================================================

@pytest.mark.asyncio
async def test_multi_turn_cycle_with_mocked_llm():
    """Verify full Model -> Tool -> Model reasoning cycle across multiple rounds."""
    executor = SecureToolExecutor(default_max_rounds=3)

    round1_tc = ToolCall(
        id="call_mock_health",
        function=ToolCallFunction(name="system_health", arguments={})
    )
    resp_round1 = LLMResponse(
        model="abhi:latest",
        response="",
        tool_calls=[round1_tc]
    )
    resp_round2 = LLMResponse(
        model="abhi:latest",
        response="Mamu, CPU is at 25% and memory is healthy at 65% utilization."
    )

    mock_chat = AsyncMock(side_effect=[resp_round1, resp_round2])

    with patch("backend.app.cognitive.gateway.tool_executor.ollama_client.chat", mock_chat):
        result = await executor.execute_cycle(
            messages=[{"role": "user", "content": "How is the system running, Mamu?"}]
        )

        assert result.rounds_executed == 2
        assert len(result.tool_records) == 1
        assert result.tool_records[0].tool_name == "system_health"
        assert result.tool_records[0].success
        assert "CPU is at 25%" in result.final_response
        assert mock_chat.call_count == 2
        second_call_messages = mock_chat.call_args_list[1].kwargs["messages"]
        tool_message = next(message for message in second_call_messages if message["role"] == "tool")
        assert tool_message["tool_call_id"] == "call_mock_health"


@pytest.mark.asyncio
async def test_duplicate_tool_call_prevention():
    """Verify duplicate tool calls with identical arguments are not re-executed in a loop."""
    executor = SecureToolExecutor(default_max_rounds=3)

    tc = ToolCall(id="c_dup", function=ToolCallFunction(name="system_health", arguments={}))
    resp_r1 = LLMResponse(model="abhi:latest", response="", tool_calls=[tc])
    resp_r2 = LLMResponse(model="abhi:latest", response="", tool_calls=[tc])
    resp_final = LLMResponse(model="abhi:latest", response="Done checking, Mamu.")

    mock_chat = AsyncMock(side_effect=[resp_r1, resp_r2, resp_final])

    with patch("backend.app.cognitive.gateway.tool_executor.ollama_client.chat", mock_chat):
        result = await executor.execute_cycle(
            messages=[{"role": "user", "content": "Check health."}]
        )
        assert len(result.tool_records) == 1


@pytest.mark.asyncio
async def test_agent_gateway_executes_tool_cycle_end_to_end():
    """Verify AgentGateway processes a command using native tool calling and returns structured result."""
    tc = ToolCall(
        id="call_gw_test",
        function=ToolCallFunction(name="system_health", arguments={})
    )
    resp_tool = LLMResponse(model="abhi:latest", response="", tool_calls=[tc])
    resp_final = LLMResponse(model="abhi:latest", response="System health verified, Mamu! Everything is nominal.")

    mock_chat = AsyncMock(side_effect=[resp_tool, resp_final])

    with patch("backend.app.cognitive.gateway.tool_executor.ollama_client.chat", mock_chat):
        req = AgentCommandRequest(text="Mamu, can you check how the system hardware is holding up?")
        res = await agent_gateway.process_command(req)

        assert res.status == CommandLifecycleState.COMPLETED
        assert res.accepted
        assert "System health verified" in res.message
        assert res.result["result_type"] == "TOOL_RESULT"
        assert "executed_tools" in res.result["data"]
        assert len(res.result["data"]["executed_tools"]) == 1
        assert res.result["data"]["executed_tools"][0]["tool"] == "system_health"
